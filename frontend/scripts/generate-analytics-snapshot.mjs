import { createHash } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { fileURLToPath, pathToFileURL } from 'node:url';
import Papa from 'papaparse';
import { parquetMetadata } from './parquet-row-count.mjs';
import { createMeasurementTally, measurements, tallyMeasurement } from './analytics-cohorts.mjs';

const repository = new URL('../../', import.meta.url);
export const snapshotUrl = new URL('../src/pages/analytics/snapshot.json', import.meta.url);
export const domainsSnapshotUrl = new URL('../src/pages/analytics/domains-snapshot.json', import.meta.url);
const catalogPath = 'data/Exoplanet_Data/catalogs/';
const imageryPath = 'data/Imagery_Data/gold/catalogs/';
const lightCurvePath = 'data/lightcurves/';

const priorities = ['high priority', 'low priority', 'insufficient evidence'];
const emptyCounts = (keys) => Object.fromEntries(keys.map((key) => [key, 0]));
const sourceUrl = (path) => new URL(path, repository);
const json = async (path) => JSON.parse(await readFile(sourceUrl(path), 'utf8'));

async function source(path, releaseDate = null, normalizeLineEndings = false) {
  const sha256 = createHash('sha256');
  if (normalizeLineEndings) {
    sha256.update((await readFile(sourceUrl(path), 'utf8')).replaceAll('\r\n', '\n'));
  } else {
    for await (const chunk of createReadStream(sourceUrl(path))) sha256.update(chunk);
  }
  return { path, sha256: sha256.digest('hex'), releaseDate,
    ...(normalizeLineEndings ? { checksumBasis: 'LF-normalized text' } : {}) };
}

export async function catalog(mission, path, idField, hostField, dispositionField, labels, fieldIndex, input = createReadStream(sourceUrl(path))) {
  const codes = Object.keys(labels);
  const measure = measurements.map(([label, unit, kepler, tess, edges, maximum]) => ({
    label, unit, field: fieldIndex === 0 ? kepler : tess, edges, maximum,
    cohorts: Object.fromEntries(['all', ...codes].map((code) => [code, createMeasurementTally(edges)])),
  }));
  const dispositions = emptyCounts(codes);
  const ids = new Set();
  const hosts = new Set();
  const dates = new Set();
  const parser = Papa.parse(Papa.NODE_STREAM_INPUT, { delimiter: ',', comments: '#', skipEmptyLines: 'greedy' });
  input.on('error', (error) => parser.destroy(error));
  input.pipe(parser);
  let header;
  for await (const row of parser) {
    if (!header) {
      header = new Map(row.map((key, index) => [key, index]));
      if (header.size !== row.length) throw new Error('Duplicate column in ' + path);
      for (const field of [idField, hostField, dispositionField, ...measure.map(({ field }) => field)]) {
        if (!header.has(field)) throw new Error('Missing column ' + field);
      }
      continue;
    }
    if (row.length !== header.size) throw new Error('Invalid row width in ' + path);
    const id = row[header.get(idField)].trim();
    const host = row[header.get(hostField)].trim();
    if (!id || !host || ids.has(id)) throw new Error('Invalid or duplicate source identifier in ' + path);
    ids.add(id);
    hosts.add(host);
    const disposition = row[header.get(dispositionField)].trim() || 'Unknown';
    if (!Object.hasOwn(dispositions, disposition)) throw new Error('Unexpected disposition in ' + path);
    dispositions[disposition]++;
    for (const { field, edges, maximum, cohorts } of measure) {
      const raw = row[header.get(field)];
      tallyMeasurement(cohorts.all, raw, edges, maximum);
      tallyMeasurement(cohorts[disposition], raw, edges, maximum);
    }
    const date = row[header.get('release_date')]?.slice(0, 10);
    if (date) dates.add(date);
  }
  if (!ids.size) throw new Error('Empty catalog ' + path);
  return { mission, records: ids.size, hosts: hosts.size, idField, hostField, dispositionField,
    releaseDate: dates.size === 1 ? [...dates][0] : null, dispositions, labels, measurements: measure };
}

async function sourceCatalog(mission, file, id, host, disposition, labels, fieldIndex) {
  const path = catalogPath + file;
  const { releaseDate, ...summary } = await catalog(mission, path, id, host, disposition, labels, fieldIndex);
  return { ...summary, source: await source(path, releaseDate) };
}

async function imageryIndex(name, key, expected, report) {
  const path = imageryPath + name;
  const ids = new Set();
  const splits = {};
  const locations = new Map();
  const lines = createInterface({ input: createReadStream(sourceUrl(path)), crlfDelay: Infinity });
  for await (const line of lines) {
    if (!line.trim()) continue;
    const row = JSON.parse(line);
    if (!row[key] || typeof row.split !== 'string' || ids.has(row[key])) throw new Error('Invalid index row in ' + path);
    ids.add(row[key]);
    splits[row.split] = (splits[row.split] ?? 0) + 1;
    const group = row.aoi ?? row.spatial_group;
    if (group) {
      if (locations.has(group) && locations.get(group) !== row.split) throw new Error('Location crosses splits in ' + path);
      locations.set(group, row.split);
    }
  }
  if (ids.size !== expected || (report && (Object.keys(splits).length !== Object.keys(report).length ||
      Object.entries(report).some(([split, count]) => splits[split] !== count)))) throw new Error('Index and inventory differ in ' + path);
  const groupCounts = emptyCounts(Object.keys(splits));
  for (const split of locations.values()) groupCounts[split]++;
  return { source: await source(path), groupCounts };
}

const rate = (value) => Number.isFinite(value) && value >= 0 && value <= 1;
const positiveCount = (value) => Number.isSafeInteger(value) && value > 0;

export function satelliteEvaluation(entry) {
  const test = entry.benchmark;
  if (!test) return null;
  if (!test.dataset || !positiveCount(test.test_pairs) || !positiveCount(test.test_locations) ||
      !positiveCount(entry.input_size) || !positiveCount(entry.output_size) || !rate(entry.water_threshold) ||
      ![test.change_miou, test.water_precision, test.water_recall, test.dry_land_false_alarm_rate].every(rate)) {
    throw new Error('Malformed satellite evaluation for ' + entry.model_id);
  }
  return { dataset: test.dataset, pairs: test.test_pairs, locations: test.test_locations, meanIou: test.change_miou,
    waterPrecision: test.water_precision, waterRecall: test.water_recall, dryFalseAlarm: test.dry_land_false_alarm_rate,
    input: entry.input_size, grid: entry.output_size, waterThreshold: entry.water_threshold };
}

async function currentModels() {
  const path = 'models/rgb-change-v2/catalog.json';
  const evidencePath = 'docs/research/hassan-gebril/results/water-change-benchmark.json';
  const [catalog, evidence] = await Promise.all([json(path), json(evidencePath)]);
  const ids = catalog.models.map(({ id }) => id);
  if (!ids.includes(catalog.default) || new Set(ids).size !== ids.length) throw new Error('Invalid satellite release catalog');
  const releases = await Promise.all(catalog.models.map(async ({ id, label }) => {
    if (!/^change-[a-z0-9-]+$/.test(id)) throw new Error('Unsupported satellite release identifier');
    const manifestPath = 'models/rgb-change-v2/' + id + '/manifest.json';
    const runtimePath = 'models/rgb-change-v2/' + id + '/onnx-manifest.json';
    const [manifest, runtime] = await Promise.all([json(manifestPath), json(runtimePath)]);
    if (manifest.model_id !== id) throw new Error('Satellite manifest records a different release: ' + id);
    if (runtime.source_sha256 !== manifest.sha256) throw new Error('Satellite runtime has a different parent artifact: ' + id);
    const evaluation = satelliteEvaluation(manifest);
    const key = /^change-(sentinel|imagenet|yolo)-v2$/.exec(id)?.[1];
    const test = key && evidence.test[key];
    if (evaluation && key && (!test || evaluation.dataset !== evidence.dataset || evaluation.pairs !== test.pairs ||
        evaluation.locations !== evidence.test_locations || evaluation.meanIou !== test.macro_iou ||
        evaluation.waterPrecision !== test.water_precision || evaluation.waterRecall !== test.water_recall ||
        evaluation.dryFalseAlarm !== test.dry_fpr || evaluation.waterThreshold !== evidence.thresholds[key] ||
        evaluation.input !== evidence.sizes[key])) throw new Error('Satellite evaluation conflicts with report: ' + id);
    return { id, label, evaluation, source: await source(manifestPath, null, true), runtime: await source(runtimePath, null, true) };
  }));
  return { default: catalog.default, releases, source: await source(path, null, true),
    evidence: await source(evidencePath, null, true),
    report: await source('docs/research/hassan-gebril/water-change-benchmark.md', '2026-11-28', true) };
}

async function classifiers() {
  const path = 'AI/models/manifest.json';
  const data = await json(path);
  return { version: data.version, source: await source(path, null, true),
    models: ['tabular', 'visual'].map((id) => {
      const model = data.models[id];
      const test = model?.test;
      if (!test) return { id, evaluation: null };
      if (!model.method || !positiveCount(test.n) || test.n !== model.partitions?.test?.signals ||
          !rate(test.accuracy) || !rate(test.balanced_accuracy)) throw new Error('Malformed classifier test for ' + id);
      return { id, method: model.method, checksum: model.sha256,
        evaluation: { n: test.n, stars: model.partitions.test.stars, accuracy: test.accuracy, balancedAccuracy: test.balanced_accuracy } };
    }) };
}

async function prioritySummary() {
  const path = 'AI/models/priority_catalog.json';
  const policyPath = 'AI/models/priority_policy.json';
  const entries = await json(path);
  const policy = await json(policyPath);
  const allowed = { Kepler: ['CONFIRMED', 'CANDIDATE'], TESS: ['KP', 'CP', 'PC', 'APC'] };
  const missions = Object.entries(allowed).map(([mission, eligibleDispositions]) => ({
    mission, eligibleDispositions, records: 0, categories: emptyCounts(priorities), coverage: {},
  }));
  const ids = new Set();
  for (const entry of entries) {
    const cohort = missions.find(({ mission }) => mission === entry.mission);
    const key = entry.mission + ':' + entry.id;
    const coverage = entry.evidence_coverage;
    if (!cohort || !entry.id || ids.has(key) || entry.method !== policy.version ||
      !cohort.eligibleDispositions.includes(entry.disposition) || !priorities.includes(entry.priority) ||
      !Number.isFinite(coverage) || coverage < 0 || coverage > 1) throw new Error('Invalid priority artifact entry');
    ids.add(key);
    cohort.records++;
    cohort.categories[entry.priority]++;
    cohort.coverage[coverage] = (cohort.coverage[coverage] ?? 0) + 1;
  }
  return {
    records: entries.length, method: policy.version, weights: policy.weights,
    minimumCoverage: policy.minimum_evidence_coverage, highThreshold: policy.high_priority_threshold,
    source: await source(path), policySource: await source(policyPath), missions,
  };
}

export async function generateSnapshot(generatedOn) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(generatedOn) ||
    new Date(generatedOn).toISOString().slice(0, 10) !== generatedOn) throw new Error('Supply a valid YYYY-MM-DD generation date');
  const catalogs = await Promise.all([
    sourceCatalog('Kepler', 'Kepler.csv', 'kepoi_name', 'kepid', 'koi_disposition',
      { CONFIRMED: 'Confirmed', CANDIDATE: 'Candidate', 'FALSE POSITIVE': 'False positive' }, 0),
    sourceCatalog('TESS', 'Tess.csv', 'toi', 'tid', 'tfopwg_disp',
      { PC: 'Planetary candidate', FP: 'False positive', CP: 'Confirmed planet', KP: 'Known planet',
        APC: 'Ambiguous planetary candidate', FA: 'False alarm', Unknown: 'Missing source disposition' }, 1),
  ]);
  const lightCurves = await Promise.all([
    ['Bronze target signals', 'bronze/targets.parquet', 'Catalog signal identifier after target selection', '2026-11-26'],
    ['Planned stars', 'bronze/download_plan.parquet', 'Mission and stellar target selected for download'],
    ['Light-curve manifest rows', 'bronze/lc_manifest.parquet', 'Acquired star entry, which can cover multiple observations'],
    ['Silver signal metadata rows', 'silver/silver_signals.parquet', 'Processed signal metadata entry'],
    ['Historical failure records', 'bronze/download_failures.parquet', 'Recorded failed download outcome, including later recoveries'],
  ].map(async ([label, name, entity, artifactDate]) => {
    const path = lightCurvePath + name;
    return { label, entity, artifactDate: artifactDate ?? null, ...await parquetMetadata(sourceUrl(path)), source: await source(path) };
  }));
  const dynamicPath = imageryPath + 'dynamic-earthnet-quality-v1.json';
  const landsatPath = imageryPath + 'landsat-scd-quality-v2.json';
  const benchmarkPath = 'docs/research/hassan-gebril/results/paired-model-benchmark.json';
  const historicalPath = 'models/paired-land-cover-v1/manifest.json';
  const [dynamic, landsat, benchmark, historical] = await Promise.all([json(dynamicPath), json(landsatPath), json(benchmarkPath), json(historicalPath)]);
  const [observations, pairs, landsatPairs, modelReleases, exoplanetModels] = await Promise.all([
    imageryIndex('dynamic-earthnet-observations-v1.jsonl', 'observation_id', dynamic.monthly_observations),
    imageryIndex('dynamic-earthnet-pairs-v1.jsonl', 'pair_id', dynamic.annual_pairs, dynamic.pair_counts),
    imageryIndex('landsat-scd-pairs-v2.jsonl', 'pair_id', landsat.prepared_pairs, landsat.split_pairs),
    currentModels(), classifiers(),
  ]);
  if (Object.entries(dynamic.location_counts).some(([split, count]) =>
    pairs.groupCounts[split] !== count || observations.groupCounts[split] !== count)) throw new Error('DynamicEarthNet location inventory differs');
  if (Object.entries(landsat.split_groups).some(([split, groups]) => landsatPairs.groupCounts[split] !== groups.length)) {
    throw new Error('Landsat-SCD group inventory differs');
  }
  if (historical.model_id !== benchmark.model_id || historical.sha256 !== benchmark.artifact_sha256) {
    throw new Error('Historical benchmark has a different release artifact');
  }
  const { test } = benchmark.candidates[benchmark.winner];
  return {
    schemaVersion: 2, generatedOn,
    conventions: {
      catalog: 'Count one source row per unique mission-qualified signal ID. Hosts are distinct source host identifiers within each mission.',
      completeness: 'Missing, invalid, passes screening and screening exclusions partition the disposition cohort. Present includes invalid values. Available values are finite numeric values.',
      flags: 'Provisional field-level screening excludes nonpositive values, periods above 1,000 days and radii above 25 Earth radii. Threshold exclusions describe analytical coverage only.',
      limitations: 'These selected catalogs differ in observations and vetting. Their distributions describe these snapshots. Underlying measurements may include fitted or estimated catalog values.',
    },
    catalogs,
    priority: await prioritySummary(),
    lightCurves,
    lightCurveNotes: await source(lightCurvePath + 'bronze/download_notes.txt', null, true),
    exoplanetModels,
    earth: {
      dynamicEarthNet: { pairs: dynamic.annual_pairs, observations: dynamic.monthly_observations,
        splits: dynamic.pair_counts, locations: dynamic.location_counts, version: dynamic.processing_version,
        generatedAt: dynamic.created_at_utc, indexes: [observations.source, pairs.source], source: await source(dynamicPath) },
      landsat: { pairs: landsat.prepared_pairs, splits: landsat.split_pairs, generatedAt: landsat.created_at_utc,
        indexes: [landsatPairs.source], source: await source(landsatPath) },
      benchmark: { model: benchmark.model_id, meanIou: test.macro_iou, pairs: test.pairs, input: benchmark.candidates[benchmark.winner].size,
        locations: Object.keys(test.location_counts).length, grid: benchmark.evaluation_grid,
        vegetationCorrect: test.net_direction.vegetation.correct, waterCorrect: test.net_direction.water.correct,
        source: await source(benchmarkPath, null, true),
        manifest: await source(historicalPath, null, true),
        report: await source('docs/research/hassan-gebril/paired-model-comparison.md', '2026-11-25', true) },
      modelReleases,
    },
    references: await Promise.all([
      source('data/catalog/column_dictionary.csv'),
      source('docs/candidate-catalog.md'),
      source('AI/README.md', null, true),
      source(lightCurvePath + 'README.md', null, true),
    ]),
  };
}

async function readCsvObjects(path) {
  const rows = [];
  const parser = Papa.parse(Papa.NODE_STREAM_INPUT, { header: true, skipEmptyLines: 'greedy' });
  const input = createReadStream(sourceUrl(path));
  input.on('error', (error) => parser.destroy(error));
  input.pipe(parser);
  for await (const row of parser) rows.push(row);
  return rows;
}

const finiteNumber = (value) => {
  if (value === undefined || value === null || String(value).trim() === '') return null;
  const num = Number(value);
  return Number.isFinite(num) ? num : null;
};

const summarizeNumbers = (values) => {
  const sorted = values.filter(Number.isFinite).sort((a, b) => a - b);
  if (!sorted.length) return { count: 0, min: null, median: null, max: null };
  const mid = Math.floor(sorted.length / 2);
  const median = sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
  return { count: sorted.length, min: sorted[0], median, max: sorted.at(-1) };
};

export async function generateDomainsSnapshot(generatedOn) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(generatedOn) ||
    new Date(generatedOn).toISOString().slice(0, 10) !== generatedOn) throw new Error('Supply a valid YYYY-MM-DD generation date');

  const donkiPath = 'data/Exoplanet_Data/Cleaned/Donki/Donki_cleaned.csv';
  const neowsPath = 'data/Exoplanet_Data/Cleaned/NeoWs/NeoWs_cleaned.csv';
  const planetsPath = 'data/Exoplanet_Data/Cleaned/Planets/Planets_Cleaned.csv';
  const aiCoveragePath = 'data/AI_Data/coverage.json';
  const ragManifestPath = 'AI/models/research-rag-v1/manifest.json';

  const [donkiRows, neowsRows, planetsRows, aiCoverage, ragManifest,
    donkiSource, neowsSource, planetsSource, aiCoverageSource, ragSource] = await Promise.all([
    readCsvObjects(donkiPath), readCsvObjects(neowsPath), readCsvObjects(planetsPath),
    json(aiCoveragePath), json(ragManifestPath),
    source(donkiPath), source(neowsPath), source(planetsPath), source(aiCoveragePath, null, true), source(ragManifestPath, null, true),
  ]);

  const flareClasses = {};
  const activeRegions = new Set();
  const donkiEvents = donkiRows.map((row) => {
    const flareClass = (row.flare_class || '').trim() || 'Unknown';
    flareClasses[flareClass] = (flareClasses[flareClass] ?? 0) + 1;
    if ((row.activeRegionNum || '').trim()) activeRegions.add(row.activeRegionNum.trim());
    return {
      id: row.flrID,
      classType: row.classType,
      flareClass,
      beginTime: row.beginTime,
      peakTime: row.peakTime,
      endTime: row.endTime,
      durationMin: finiteNumber(row.duration_min),
      riseTimeMin: finiteNumber(row.rise_time_min),
      peakFluxWm2: finiteNumber(row.peak_flux_wm2),
      sourceLocation: row.sourceLocation,
      activeRegion: row.activeRegionNum || null,
      hasCme: String(row.has_cme).toLowerCase() === 'true',
      alertCount: finiteNumber(row.alert_count) ?? 0,
      instrument: row.instrument,
    };
  });
  const donkiDates = donkiEvents.map((e) => e.beginTime.slice(0, 10)).sort();
  const donki = {
    sampleType: 'historical_cleaned_sample',
    records: donkiEvents.length,
    dateRange: { start: donkiDates[0] ?? null, end: donkiDates.at(-1) ?? null },
    classCounts: flareClasses,
    cmeLinkedCount: donkiEvents.filter((e) => e.hasCme).length,
    distinctActiveRegions: activeRegions.size,
    durationMin: summarizeNumbers(donkiEvents.map((e) => e.durationMin)),
    riseTimeMin: summarizeNumbers(donkiEvents.map((e) => e.riseTimeMin)),
    events: donkiEvents,
    source: donkiSource,
  };

  const neoDistinctIds = new Set();
  const neowsByDate = {};
  const neowsApproaches = neowsRows.map((row) => {
    const id = String(row.neo_reference_id || row.id || '').trim();
    if (id) neoDistinctIds.add(id);
    const date = String(row.close_approach_date || '').trim();
    if (date) neowsByDate[date] = (neowsByDate[date] ?? 0) + 1;
    return {
      id,
      name: row.name,
      date,
      diameterMinM: finiteNumber(row.estimated_diameter_min_m),
      diameterMaxM: finiteNumber(row.estimated_diameter_max_m),
      diameterAvgM: finiteNumber(row.estimated_diameter_avg_m),
      velocityKmS: finiteNumber(row.relative_velocity_km_s),
      missLunar: finiteNumber(row.miss_distance_lunar),
      missAu: finiteNumber(row.miss_distance_astronomical),
      missKm: finiteNumber(row.miss_distance_km),
      hazardous: String(row.is_potentially_hazardous).toLowerCase() === 'true',
      sentry: String(row.is_sentry_object).toLowerCase() === 'true',
      magnitudeH: finiteNumber(row.absolute_magnitude_h),
    };
  });
  const neowsDates = Object.keys(neowsByDate).sort();
  const neows = {
    sampleType: 'historical_close_approach_sample',
    approachRecords: neowsApproaches.length,
    distinctNeoIds: neoDistinctIds.size,
    dateRange: { start: neowsDates[0] ?? null, end: neowsDates.at(-1) ?? null },
    approachesByDate: Object.fromEntries(neowsDates.map((d) => [d, neowsByDate[d]])),
    hazardousCount: neowsApproaches.filter((r) => r.hazardous).length,
    sentryCount: neowsApproaches.filter((r) => r.sentry).length,
    diameterAvgM: summarizeNumbers(neowsApproaches.map((r) => r.diameterAvgM)),
    velocityKmS: summarizeNumbers(neowsApproaches.map((r) => r.velocityKmS)),
    missLunar: summarizeNumbers(neowsApproaches.map((r) => r.missLunar)),
    approaches: neowsApproaches,
    source: neowsSource,
  };

  const planetHosts = new Set();
  const discoveryMethods = {};
  const discoveryLocales = {};
  const discoveryEras = { 'Before 2005': 0, '2005–2013': 0, '2014–2017': 0, '2018–2021': 0, '2022–Present': 0 };
  const radiusRegimes = { 'Sub-Earth (< 1.25 R⊕)': 0, 'Super-Earth (1.25–2 R⊕)': 0, 'Sub-Neptune (2–4 R⊕)': 0, 'Neptune-like (4–10 R⊕)': 0, 'Gas giant (> 10 R⊕)': 0 };
  const radiusValues = [];
  const periodValues = [];
  let eqtAvailable = 0;
  let controversialCount = 0;
  for (const row of planetsRows) {
    if ((row.hostname || '').trim()) planetHosts.add(row.hostname.trim());
    const method = (row.discoverymethod || '').trim() || 'Unknown';
    discoveryMethods[method] = (discoveryMethods[method] ?? 0) + 1;
    const locale = (row.disc_locale || '').trim() || 'Unknown';
    discoveryLocales[locale] = (discoveryLocales[locale] ?? 0) + 1;
    const year = finiteNumber(row.disc_year);
    if (year !== null) {
      if (year < 2005) discoveryEras['Before 2005']++;
      else if (year <= 2013) discoveryEras['2005–2013']++;
      else if (year <= 2017) discoveryEras['2014–2017']++;
      else if (year <= 2021) discoveryEras['2018–2021']++;
      else discoveryEras['2022–Present']++;
    }
    const rade = finiteNumber(row.pl_rade);
    if (rade !== null && rade > 0) {
      radiusValues.push(rade);
      if (rade < 1.25) radiusRegimes['Sub-Earth (< 1.25 R⊕)']++;
      else if (rade < 2) radiusRegimes['Super-Earth (1.25–2 R⊕)']++;
      else if (rade < 4) radiusRegimes['Sub-Neptune (2–4 R⊕)']++;
      else if (rade < 10) radiusRegimes['Neptune-like (4–10 R⊕)']++;
      else radiusRegimes['Gas giant (> 10 R⊕)']++;
    }
    const orbper = finiteNumber(row.pl_orbper);
    if (orbper !== null && orbper > 0) periodValues.push(orbper);
    if (finiteNumber(row.pl_eqt) !== null) eqtAvailable++;
    if (String(row.pl_controv_flag).trim() === '1') controversialCount++;
  }
  const planets = {
    sampleType: 'cleaned_confirmed_planets',
    records: planetsRows.length,
    distinctHosts: planetHosts.size,
    discoveryMethods,
    discoveryLocales,
    discoveryEras,
    radiusRegimes,
    radiusEarth: summarizeNumbers(radiusValues),
    periodDays: summarizeNumbers(periodValues),
    eqtAvailable,
    controversialCount,
    source: planetsSource,
  };

  const researchCorpus = {
    version: ragManifest.version,
    preparedAt: aiCoverage.prepared_at_utc,
    downloadedSources: aiCoverage.downloaded_sources,
    excludedSources: aiCoverage.excluded_sources,
    totalKnowledgeRecords: aiCoverage.total_knowledge_records,
    externalReferencePassages: aiCoverage.external_reference_passages,
    projectDocumentPassages: aiCoverage.project_document_passages,
    curatedPassages: aiCoverage.curated_passages,
    retrievalEligiblePassages: ragManifest.passages,
    indexedSearchWindows: ragManifest.windows,
    studentLearningCards: aiCoverage.student_learning_cards,
    navigationGuides: aiCoverage.navigation_guides,
    workedExamples: aiCoverage.worked_examples,
    qaCases: aiCoverage.qa_cases,
    sources: [aiCoverageSource, ragSource],
  };

  return { schemaVersion: 1, generatedOn, donki, neows, planets, researchCorpus };
}

if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  const generatedOn = process.argv[2] ?? new Date().toISOString().slice(0, 10);
  const [result, domains] = await Promise.all([generateSnapshot(generatedOn), generateDomainsSnapshot(generatedOn)]);
  await Promise.all([
    writeFile(snapshotUrl, JSON.stringify(result, null, 2) + '\n'),
    writeFile(domainsSnapshotUrl, JSON.stringify(domains, null, 2) + '\n'),
  ]);
  console.log('Wrote ' + fileURLToPath(snapshotUrl) + ' and ' + fileURLToPath(domainsSnapshotUrl));
}
