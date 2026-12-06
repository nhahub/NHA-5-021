import snapshot from '../../analytics/snapshot.json';

export { snapshot };
export const lightCurveFollowUp = {
  recovered: 27, noData: 60,
  evidence: 'data/lightcurves/bronze/download_notes.txt',
};

const catalogReferences = [
  'https://exoplanetarchive.ipac.caltech.edu/docs/API_kepcandidate_columns.html',
  'https://exoplanetarchive.ipac.caltech.edu/docs/API_TOI_columns.html',
];

const { dynamicEarthNet, landsat } = snapshot.earth;
const missionCatalogs = snapshot.catalogs.map((catalog, index) => ({
  name: catalog.mission + ' mission catalog', domain: 'Exoplanets', organization: 'NASA Exoplanet Archive',
  count: catalog.records, entity: index === 0 ? 'KOI signal record' : 'TOI signal record',
  format: 'CSV', stage: 'Preserved source snapshot', source: catalog.source, reference: catalogReferences[index],
  fields: [catalog.idField, catalog.hostField, catalog.dispositionField,
    ...catalog.measurements.map(({ field, unit }) => field + ' (' + unit + ')')].join(', '),
  limitation: 'A catalog signal can be a candidate or false positive. Host counts are mission-specific. Measurements can be catalog estimates.',
}));

export const datasets = [
  ...missionCatalogs,
  ...snapshot.lightCurves.map((item) => ({
    name: item.label, domain: 'Light curves', organization: 'NVIP · NASA Kepler and TESS via MAST',
    count: item.count, entity: item.entity, format: 'Parquet',
    stage: item.source.path.includes('/silver/') ? 'Silver metadata' : 'Bronze metadata',
    source: item.source, artifactDate: item.artifactDate, reference: 'https://archive.stsci.edu/missions-and-data/kepler',
    fields: item.fields.slice(0, 8).join(', '),
    limitation: 'Metadata counts identify recorded entities. Coverage varies by cadence and mission. File presence and photometry validation are separate checks.',
  })),
  {
    name: 'DynamicEarthNet observations', domain: 'Earth Observation', organization: 'DynamicEarthNet · SitsSCD compressed distribution',
    count: dynamicEarthNet.observations, entity: 'Monthly observation index entry', format: 'JSONL',
    stage: 'Gold imagery index', source: dynamicEarthNet.indexes[0], version: dynamicEarthNet.version,
    fields: 'observation_id, aoi, split, nominal_date, rgb_path',
    limitation: 'The index tracks nominal dates and locations. Compressed imagery has no atmospheric quality raster.',
  },
  {
    name: 'DynamicEarthNet annual pairs', domain: 'Earth Observation', organization: 'DynamicEarthNet · SitsSCD compressed distribution',
    count: dynamicEarthNet.pairs, entity: 'Annual observation pair', format: 'JSONL',
    stage: 'Gold imagery index', source: dynamicEarthNet.indexes[1], version: dynamicEarthNet.version,
    fields: 'pair_id, aoi, split, before_observation_id, after_observation_id',
    limitation: 'Pairs from the same location share geography. The test subset differs from the full inventory.',
  },
  {
    name: 'Landsat-SCD prepared pairs', domain: 'Earth Observation', organization: 'Landsat-SCD · NVIP v2 preparation',
    count: landsat.pairs, entity: 'Prepared RGB comparison pair', format: 'JSONL',
    stage: 'Gold imagery index', source: landsat.indexes[0], version: 'v2',
    fields: 'pair_id, spatial_group, split, year_before, year_after',
    limitation: 'The archive covers one study region. It includes an overlap buffer excluded from experiments and has nominal year precision.',
  },
  {
    name: 'Research priority catalog', domain: 'Exoplanets', organization: 'NVIP · Kepler and TESS',
    count: snapshot.priority.records, entity: 'Eligible mission signal with a rubric result', format: 'JSON',
    stage: 'Derived screening artifact', source: snapshot.priority.source, version: snapshot.priority.method,
    fields: 'id, mission, disposition, priority, score, evidence_coverage',
    limitation: 'Eligible dispositions define a narrower cohort than the original mission catalogs. Scores support follow-up triage.',
  },
  {
    name: 'Curated research knowledge', domain: 'Literature', organization: 'NVIP · NASA, W3C and project sources',
    count: 711, entity: 'Passage, learning card, or navigation record', format: 'JSONL',
    stage: 'Prepared repository corpus', source: { path: 'data/AI_Data/processed/knowledge.jsonl' }, artifactDate: '2026-10-25 audit',
    fields: 'document ID, title, source URL, locator, retrieval date, checksum',
    limitation: 'This earlier snapshot documents preparation. Ask NVIP uses the later Gold retrieval bundle for question answering. Scientific Literature search remains unavailable.',
  },
];

export function filterDatasets(query, domain, format) {
  const terms = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return datasets.filter((entry) => (!domain || entry.domain === domain) && (!format || entry.format === format) &&
    terms.every((term) => [entry.name, entry.organization, entry.domain, entry.fields, entry.stage, entry.source.path]
      .some((value) => value.toLowerCase().includes(term))));
}
