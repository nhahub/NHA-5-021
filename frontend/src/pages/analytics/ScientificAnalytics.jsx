import { useCallback, useRef } from 'react';
import { Activity, BookOpen, ChartNoAxesCombined, Flame, Globe, Globe2, LayoutDashboard, Orbit, Telescope } from 'lucide-react';
import { Link, useSearchParams } from 'react-router-dom';
import WorkspaceBanner from '../../components/common/WorkspaceBanner.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import AnalyticsChart from './AnalyticsChart.jsx';
import DonkiAnalytics from './DonkiAnalytics.jsx';
import NeowsAnalytics from './NeowsAnalytics.jsx';
import PlanetsAnalytics from './PlanetsAnalytics.jsx';
import ResearchCorpusAnalytics from './ResearchCorpusAnalytics.jsx';
import ScientificCohorts from './ScientificCohorts.jsx';
import { ClassifierEvidence, SatelliteReleases } from './ScientificEvaluation.jsx';
import { countSeries, number, percent } from './analyticsData.js';
import snapshot from './snapshot.json';
import domains from './domains-snapshot.json';
import './analytics.css';

const { catalogs, priority, lightCurves, earth, conventions } = snapshot;
const analyticsBannerImage = {
  src: `${import.meta.env.BASE_URL}imagery/accretion-disk.webp`,
  width: 1280,
  height: 720,
  title: 'Black hole accretion disk',
  kind: 'NASA Goddard Simulation',
  credit: 'NASA Goddard / Jeremy Schnittman',
  source: 'https://svs.gsfc.nasa.gov/13326/',
};
const colors = ['--analytics', '--celestial-blue'];
const dispositionCharts = catalogs.map(({ mission, records, dispositions }, index) => [
  countSeries(mission, Object.keys(dispositions), Object.values(dispositions), records, colors[index]),
]);
const priorityCharts = priority.missions.map(({ mission, records, categories }, index) =>
  countSeries(mission, Object.keys(categories), Object.values(categories), records, colors[index]));
const coverages = [...new Set(priority.missions.flatMap(({ coverage }) => Object.keys(coverage)))].sort((a, b) => Number(a) - Number(b));
const coverageCharts = priority.missions.map(({ mission, records, coverage }, index) =>
  countSeries(mission, coverages.map((value) => Math.round(100 * Number(value)) + '%'),
    coverages.map((value) => coverage[value] ?? 0), records, colors[index]));
const missingCharts = catalogs.map(({ mission, records, measurements }, index) =>
  countSeries(mission, measurements.map(({ label }) => label), measurements.map(({ cohorts }) => cohorts.all.missing), records, colors[index]));

const DOMAIN_TABS = [
  { id: 'exoplanets', label: 'Exoplanet Catalogs', Icon: Telescope },
  { id: 'planets', label: 'Confirmed Planets', Icon: Globe },
  { id: 'photometry', label: 'Stellar Photometry', Icon: Activity },
  { id: 'neows', label: 'Near-Earth Objects (NeoWs)', Icon: Orbit },
  { id: 'donki', label: 'Space Weather (DONKI)', Icon: Flame },
  { id: 'earth', label: 'Earth Observation', Icon: Globe2 },
  { id: 'provenance', label: 'Research & Provenance', Icon: BookOpen },
];

function SourceLine({ sources }) {
  return <p className="analytics-source">{sources.map(({ path }) => <code key={path}>{path}</code>)}</p>;
}

function MetricStrip({ items }) {
  return <dl className="analytics-metrics">
    {items.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
  </dl>;
}

function CompletenessTable({ catalog }) {
  const { mission, records, measurements } = catalog;
  return (
    <div className="analytics-table-scroll" tabIndex={0} role="region" aria-label={mission + ' measurement quality'}>
      <table className="analytics-table">
        <caption>{mission} source measurements. Each percentage uses {number(records)} records.</caption>
        <thead><tr>{['Measurement', 'Passes screening', 'Missing', 'Invalid', 'Screening exclusions'].map((label) =>
          <th key={label} scope="col">{label}</th>)}</tr></thead>
        <tbody>{measurements.map(({ label, field, unit, cohorts: { all } }) => (
          <tr key={field}>
            <th scope="row">{label}<span className="analytics-field"><code>{field}</code> · {unit}</span></th>
            {[all.screened.count, all.missing, all.invalid, all.nonpositive + all.aboveMaximum].map((count, index) => <td key={index}>
              {number(count)}<span className="analytics-field">{percent(count, records)}</span>
            </td>)}
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

function EarthOverview() {
  const { dynamicEarthNet, landsat, benchmark } = earth;
  return (
    <section className="analytics-section" id="earth-benchmarks">
      <h2><Globe2 aria-hidden="true" size={23} /> Earth Observation benchmarks</h2>
      <div className="analytics-route-grid">
        <div className="analytics-split">
          <h3>DynamicEarthNet inventory</h3>
          <p>{number(dynamicEarthNet.observations)} monthly observations and {number(dynamicEarthNet.pairs)} annual pairs. The inventory separates {dynamicEarthNet.locations.train} training, {dynamicEarthNet.locations.val} validation and {dynamicEarthNet.locations.test} test locations.</p>
          <MetricStrip items={['train', 'val', 'test'].map((key) =>
            [key === 'val' ? 'Validation pairs' : key[0].toUpperCase() + key.slice(1) + ' pairs', number(dynamicEarthNet.splits[key])])} />
          <SourceLine sources={[dynamicEarthNet.source]} />
        </div>
        <div className="analytics-split">
          <h3>Landsat-SCD v2 inventory</h3>
          <p>{number(landsat.pairs)} prepared pairs, including an overlap buffer excluded from experiments. Whole spatial groups define the partitions. Broader geographic independence is unverified.</p>
          <MetricStrip items={[
            ['Train pairs', number(landsat.splits.train)], ['Validation pairs', number(landsat.splits.validation)],
            ['Test pairs', number(landsat.splits.test)], ['Excluded pairs', number(landsat.splits.excluded_overlap_buffer)],
          ]} />
          <SourceLine sources={[landsat.source]} />
        </div>
      </div>
      <div className="analytics-release">
        <h3>Historical benchmark · <code>{benchmark.model}</code></h3>
        <p>{benchmark.pairs} held-out DynamicEarthNet compressed-RGB pairs from {benchmark.locations} locations, evaluated on a {benchmark.grid} × {benchmark.grid} grid.</p>
        <MetricStrip items={[
          ['Mean change-mask IoU', percent(benchmark.meanIou, 1)],
          ['Correct vegetation net direction', benchmark.vegetationCorrect + ' / ' + benchmark.pairs],
          ['Correct water net direction', benchmark.waterCorrect + ' / ' + benchmark.pairs],
        ]} />
        <p>Offline test documented on {benchmark.report.releaseDate}. Inputs were resized to {benchmark.input} × {benchmark.input} RGB. IoU averages spatial intersection over union across four change directions. Net direction scores the direction of change per pair. Both describe the evaluation cohort.</p>
        <SourceLine sources={[benchmark.source, benchmark.report]} />
      </div>
      <SatelliteReleases releases={earth.modelReleases} />
    </section>
  );
}

export default function ScientificAnalytics() {
  const { session } = useAuth();
  const researcher = (session?.role) === 'researcher';
  const [params, setParams] = useSearchParams();
  const rawDomain = params.get('domain');
  const activeDomain = DOMAIN_TABS.some((tab) => tab.id === rawDomain) ? rawDomain : 'exoplanets';
  const tabRefs = useRef([]);

  const selectDomain = useCallback((id) => {
    setParams(id === 'exoplanets' ? {} : { domain: id }, { replace: true });
  }, [setParams]);

  function onTabKeyDown(event, index) {
    let next = null;
    if (event.key === 'ArrowRight') next = (index + 1) % DOMAIN_TABS.length;
    else if (event.key === 'ArrowLeft') next = (index - 1 + DOMAIN_TABS.length) % DOMAIN_TABS.length;
    else if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = DOMAIN_TABS.length - 1;
    if (next === null) return;
    event.preventDefault();
    selectDomain(DOMAIN_TABS[next].id);
    tabRefs.current[next]?.focus();
  }

  return (
    <div className="analytics-workspace" data-destination="analytics">
      <WorkspaceBanner
        eyebrow="Analytics & Insights · Multi-Domain Observatory"
        title="Scientific Analytics"
        description={researcher
          ? 'Inspect versioned cohorts, confirmed planetary properties, space-weather and NEO samples, light-curve metadata, and evaluation provenance across independent datasets.'
          : 'Explore each scientific dataset by domain—from Kepler and TESS catalogs to confirmed planets, near-Earth asteroids, solar flares, and Earth observation benchmarks.'}
        image={analyticsBannerImage}
        motif="telemetry"
        actions={(
          <>
            <span className="analytics-meta"><ChartNoAxesCombined aria-hidden="true" size={16} /> Snapshot <time dateTime={snapshot.generatedOn}>{snapshot.generatedOn}</time></span>
            <Link className="button button--secondary" to="/analytics/builder"><LayoutDashboard size={16} aria-hidden="true" /> Open Dashboard Builder</Link>
          </>
        )}
      />

      <section className="analytics-intro-strip">
        <dl className="analytics-metrics analytics-overview-strip" aria-label="Independent dataset counts">
          <div><dt>Kepler &amp; TESS catalog rows</dt><dd>{number(catalogs[0].records + catalogs[1].records)}</dd></div>
          <div><dt>Confirmed planets (cleaned)</dt><dd>{number(domains.planets.records)}</dd></div>
          <div><dt>Near-Earth approaches (sample)</dt><dd>{number(domains.neows.approachRecords)}</dd></div>
          <div><dt>DONKI solar flares (sample)</dt><dd>{number(domains.donki.records)}</dd></div>
          <div><dt>Earth observation pairs</dt><dd>{number(earth.dynamicEarthNet.pairs + earth.landsat.pairs)}</dd></div>
        </dl>
        <p className="analytics-note">Each card summarizes an independently prepared scientific dataset rather than stages of a single combined funnel.</p>
      </section>

      <div className="analytics-tabs" role="tablist" aria-label="Scientific dataset domains">
        {DOMAIN_TABS.map(({ id, label, Icon }, index) => {
          const selected = activeDomain === id;
          return (
            <button
              key={id}
              ref={(node) => { tabRefs.current[index] = node; }}
              id={`analytics-tab-${id}`}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls={`analytics-panel-${id}`}
              tabIndex={selected ? 0 : -1}
              className={`analytics-tab${selected ? ' is-active' : ''}`}
              onClick={() => selectDomain(id)}
              onKeyDown={(event) => onTabKeyDown(event, index)}
            >
              <Icon size={16} aria-hidden="true" />
              <span>{label}</span>
            </button>
          );
        })}
      </div>

      <div id={`analytics-panel-${activeDomain}`} role="tabpanel" aria-labelledby={`analytics-tab-${activeDomain}`} className="analytics-tabpanel">
        {activeDomain === 'exoplanets' && (
          <>
            <section className="analytics-section analytics-catalogs" id="mission-catalogs">
              <h2><Telescope aria-hidden="true" size={23} /> Mission catalog overview</h2>
              <p>Catalog records count signals selected for study. A host can have multiple records.</p>
              <div className="analytics-route-grid">{catalogs.map(({ mission, records, hosts, idField, hostField, source }) => (
                <article className="analytics-route" key={mission}>
                  <h3>{mission}</h3>
                  <MetricStrip items={[[mission === 'Kepler' ? 'KOI records' : 'TOI records', number(records)], ['Distinct host identifiers', number(hosts)]]} />
                  {researcher && <p className="analytics-note">Unique <code>{idField}</code> records and distinct <code>{hostField}</code> values within this mission.</p>}
                  <SourceLine sources={[source]} />
                </article>
              ))}</div>
            </section>

            <ScientificCohorts catalogs={catalogs} researcher={researcher} />

            <section className="analytics-section" id="source-dispositions">
              <h2>Source disposition distributions</h2>
              <p>Bars count the original catalog labels within each mission. Labels reflect catalog vetting. The TESS Unknown bucket contains blank source dispositions.</p>
              {researcher && <p className="analytics-note">Kepler uses <code>koi_disposition</code> and TESS uses <code>tfopwg_disp</code>. Each catalog keeps its own category vocabulary and selection process.</p>}
              <div className="analytics-route-grid">{catalogs.map(({ mission, records, source }, index) => (
                <div key={mission} className="analytics-chart-group">
                  <p className="analytics-note">Source cohort of {number(records)} {mission} records</p>
                  <AnalyticsChart title={mission + ' dispositions'} series={dispositionCharts[index]} axis="Catalog records" />
                  <SourceLine sources={[source]} />
                </div>
              ))}</div>
            </section>

            <section className="analytics-section" id="research-priority">
              <h2>Research prioritization &amp; classifiers</h2>
              <p>{number(priority.records)} eligible artifact entries under <code>{priority.method}</code>. The rubric guides follow-up with available evidence. It does not measure habitability or confirmation probability.</p>
              <p className="analytics-note">{priority.missions.map(({ mission, records }) => mission + ' ' + number(records)).join(' · ')} eligible entries</p>
              <p className="analytics-note">{priority.missions.map(({ mission, eligibleDispositions }) =>
                mission + ' includes ' + eligibleDispositions.join(', ')).join('. ')}. High priority starts at {priority.highThreshold} out of 100. Missing radius or insolation, or availability below {percent(priority.minimumCoverage, 1)} of total evidence weight, yields insufficient evidence.</p>
              {researcher && <p className="analytics-note">Evidence weights are small radius {percent(priority.weights.small_radius, 1)}, moderate irradiation {percent(priority.weights.moderate_irradiation, 1)}, transit depth {percent(priority.weights.transit_depth, 1)}, and host brightness {percent(priority.weights.host_brightness, 1)}. Priority is a rubric independent of classifier inference.</p>}
              <div className="analytics-route-grid">
                <AnalyticsChart title="Priority category" series={priorityCharts} axis="Share of eligible cohort" asPercent />
                <AnalyticsChart title="Weighted evidence coverage" series={coverageCharts} axis="Share of eligible cohort" asPercent />
              </div>
              <p className="analytics-note">Coverage is the fraction of rubric weight with available inputs. The coverage chart groups entries by that fraction.</p>
              <SourceLine sources={[priority.source, priority.policySource]} />
              <ClassifierEvidence release={snapshot.exoplanetModels} />
            </section>

            <section className="analytics-section" id="data-completeness">
              <h2>Scientific data completeness</h2>
              <p>Each share uses all {number(catalogs[0].records)} Kepler or {number(catalogs[1].records)} TESS source records. Missing cells, invalid values and provisional screening exclusions are counted separately.</p>
              <AnalyticsChart title="Blank measurement cells by mission" series={missingCharts} axis="Share of source records" asPercent />
              <div className="analytics-completeness">{catalogs.map((catalog) =>
                <CompletenessTable key={catalog.mission} catalog={catalog} />)}</div>
              <details open={researcher}>
                <summary>Inclusion and quality rules</summary>
                <p>{conventions.completeness} {conventions.flags} The checks use original catalog fields and apply no imputation.</p>
              </details>
              <SourceLine sources={catalogs.map(({ source }) => source)} />
            </section>
          </>
        )}

        {activeDomain === 'planets' && <PlanetsAnalytics planets={domains.planets} researcher={researcher} />}

        {activeDomain === 'photometry' && (
          <section className="analytics-section" id="light-curve-processing">
            <h2><Activity aria-hidden="true" size={23} /> Light-curve processing overview</h2>
            <p>Each count comes from a separate metadata table. Signals, planned stars, manifest rows, and Silver metadata rows describe different entities and stages.</p>
            <MetricStrip items={lightCurves.map(({ label, count }) => [label, number(count)])} />
            <details className="analytics-provenance" open={researcher}>
              <summary>Light-curve entities and repository coverage</summary>
              <dl>{lightCurves.map(({ label, entity, artifactDate, fields }) => <div key={label}>
                <dt>{label}</dt><dd>{entity}{artifactDate ? ' · generated ' + artifactDate : ''}.
                  {researcher && <> Fields <code>{fields.join(', ')}</code>.</>}
                </dd>
              </div>)}</dl>
              <p>The download notes report 27 subsequently acquired stars among the historical failures, 940 acquired planned stars and 291 additional manifest stars. The snapshot counts metadata rows and does not join attempts to individual files.</p>
              <p>Full-resolution photometry and per-signal files are stored locally during pipeline runs. Curated metadata and historical signal samples are included here; a served Gold-tier light-curve product is not yet published.</p>
              <SourceLine sources={[snapshot.lightCurveNotes]} />
            </details>
            <SourceLine sources={lightCurves.map(({ source }) => source)} />
          </section>
        )}

        {activeDomain === 'neows' && <NeowsAnalytics neows={domains.neows} researcher={researcher} />}
        {activeDomain === 'donki' && <DonkiAnalytics donki={domains.donki} researcher={researcher} />}
        {activeDomain === 'earth' && <EarthOverview />}
        {activeDomain === 'provenance' && <ResearchCorpusAnalytics researchCorpus={domains.researchCorpus} snapshot={snapshot} domains={domains} />}
      </div>
    </div>
  );
}
