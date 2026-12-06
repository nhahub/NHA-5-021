import { useState } from 'react';
import AnalyticsChart from './AnalyticsChart.jsx';
import { countSeries, measurementCohort, number, percent } from './analyticsData.js';

const scopes = { catalog: 'All cohort records', available: 'Numeric values', screened: 'Passes screening' };
const measurementNumber = new Intl.NumberFormat('en-US', { maximumSignificantDigits: 8 });

export default function ScientificCohorts({ catalogs, researcher }) {
  const [mission, setMission] = useState(catalogs[0].mission);
  const [disposition, setDisposition] = useState('all');
  const [measurementIndex, setMeasurementIndex] = useState(0);
  const [scope, setScope] = useState('catalog');
  const catalog = catalogs.find((entry) => entry.mission === mission);
  const measurement = catalog.measurements[measurementIndex];
  const { label, unit, field, edges, maximum } = measurement;
  const result = measurementCohort(catalog, measurement, disposition, scope);
  const cohort = mission + ' · ' + (disposition === 'all' ? 'All dispositions' : disposition);
  const ranges = edges.map((edge, index) => index === 0 ? '≤ ' + edge : '(' + edges[index - 1] + ', ' + edge + ']');
  ranges.push('> ' + edges.at(-1));

  return (
    <section className="analytics-section" id="population-cohorts" aria-labelledby="population-heading">
      <h2 id="population-heading">Explore catalog cohorts</h2>
      <p>See how a catalog measurement is distributed across one mission and its source dispositions. These counts describe repository records and their catalog estimates.</p>
      <div className="analytics-cohort-controls">
        <label>Mission<select value={mission} onChange={(event) => { setMission(event.target.value); setDisposition('all'); }}>
          {catalogs.map((entry) => <option key={entry.mission}>{entry.mission}</option>)}
        </select></label>
        <label>Disposition<select value={disposition} onChange={(event) => setDisposition(event.target.value)}>
          <option value="all">All dispositions</option>
          {Object.entries(catalog.labels).map(([code, definition]) =>
            <option key={code} value={code}>{code}{code.toLowerCase() !== definition.toLowerCase() ? ' · ' + definition : ''}</option>)}
        </select></label>
        <label>Measurement<select value={measurementIndex} onChange={(event) => setMeasurementIndex(Number(event.target.value))}>
          {catalog.measurements.map((item, index) => <option key={item.field} value={index}>{item.label}</option>)}
        </select></label>
        <label>Analysis cohort<select value={scope} onChange={(event) => setScope(event.target.value)}>
          {Object.entries(scopes).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
        </select></label>
      </div>
      {result ? <>
        <p className="analytics-active-cohort" role="status" aria-atomic="true">{cohort} · {label} · {number(result.selected)} selected records</p>
        <CohortResult result={result} catalog={catalog} cohort={cohort} measurement={measurement} ranges={ranges} scope={scope} />
      </> : <p role="status">This combination is unavailable in the snapshot.</p>}
      <details className="analytics-provenance" open={researcher}>
        <summary>Measurement, screening, and source</summary>
        <p>Verified source cohort · <code>{catalog.source.path}</code> · <code>{field}</code> ({unit}). {catalog.source.releaseDate ? 'Source release ' + catalog.source.releaseDate + '.' : 'Source release date unavailable.'} Full SHA-256 provenance is available in Provenance and methodology.</p>
        <p>Missing means a blank source cell. Invalid means the recorded token cannot be interpreted as a finite numeric value. No values are imputed. Screening accepts positive values{maximum === null ? '' : ' up to ' + number(maximum) + ' ' + unit + ', inclusive'}. Exclusions are provisional analysis choices.</p>
        <p>Distribution bins have fixed boundaries in the original unit. A right square bracket includes that boundary. The chart counts numeric values in the chosen cohort. Catalog estimates can reflect fitted or derived quantities.</p>
      </details>
    </section>
  );
}

function CohortResult({ result, catalog, cohort, measurement, ranges, scope }) {
  const { base, distribution, tally } = result;
  const { label, unit } = measurement;
  const classifications = [
    ['Missing', tally.missing], ['Invalid numeric value', tally.invalid],
    ['Excluded by screening: nonpositive', tally.nonpositive],
    ['Excluded by screening: above threshold', tally.aboveMaximum],
    ['Passes screening', tally.screened.count],
  ];
  const maxBin = Math.max(...distribution.bins);
  const leading = ranges.filter((_, index) => distribution.bins[index] === maxBin);
  return (
    <>
      <p>{number(catalog.records)} mission records · {number(base)} in disposition cohort · {number(base - tally.missing)} present · {number(tally.available.count)} numeric · {number(distribution.count)} eligible for this distribution.</p>
      {distribution.count ? <AnalyticsChart
        title={label + ' distribution (' + unit + ')'}
        axis="Catalog records per interval"
        series={[countSeries(cohort, ranges, distribution.bins, distribution.count, '--analytics')]}
        description={cohort + ' · ' + scopes[scope] + '. ' + number(distribution.count) + ' eligible values range from ' +
          measurementNumber.format(distribution.min) + ' to ' + measurementNumber.format(distribution.max) + ' ' + unit + '. Most populated ' +
          (leading.length === 1 ? 'interval: ' : 'intervals: ') + leading.join(', ') + ' (' + number(maxBin) +
          (leading.length === 1 ? ' records' : ' each') + '). The coverage table identifies the exclusions.'}
      /> : <p>No eligible {label.toLowerCase()} values for this cohort. A distribution is unavailable.</p>}
      <div className="analytics-table-scroll" tabIndex={0} role="region" aria-label="Cohort data quality">
        <table className="analytics-table">
          <caption>{cohort} · {label} coverage. Shares use the {number(base)} records in the disposition cohort.</caption>
          <thead><tr><th scope="col">Classification</th><th scope="col">Count</th><th scope="col">Share of disposition cohort</th></tr></thead>
          <tbody>{classifications.map(([name, count]) => <tr key={name}>
            <th scope="row">{name}</th><td>{number(count)}</td><td>{percent(count, base)}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </>
  );
}
