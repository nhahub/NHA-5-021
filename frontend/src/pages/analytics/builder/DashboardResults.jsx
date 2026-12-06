import { useState } from 'react';
import GeneratedChart from './GeneratedChart.jsx';
import DataTable from '../../../components/common/DataTable.jsx';
import { displayNumber } from './chartPresentation.js';

const counts = ['observations', 'valid', 'missing', 'invalid'];
const stats = [
  ['min', 'Min'], ['max', 'Max'], ['mean', 'Mean'], ['median', 'Median'],
  ['q1', 'Q1'], ['q3', 'Q3'], ['iqr', 'IQR'], ['sampleSD', 'Sample SD'], ['sampleVariance', 'Sample variance'],
];

function CategorySummary({ categories, names }) {
  const [id, setId] = useState(categories[0].id);
  const column = categories.find((entry) => entry.id === id) ?? categories[0];
  return (
    <section className="dataset-panel" aria-labelledby="dashboard-categories">
      <h3 id="dashboard-categories">Category and Boolean frequencies</h3>
      <label className="dashboard-column-picker">Inspect a column
        <select value={column.id} onChange={(event) => setId(event.target.value)}>
          {categories.map(({ id }) => <option key={id} value={id}>{names.get(id)} · {id}</option>)}
        </select>
      </label>
      <p>{column.valid} valid · {column.missing} missing · {column.invalid} invalid · {column.distinct} distinct interpreted values</p>
      {column.valid ? <>
        <p>{column.tieCount === 1 ? 'Most frequent: ' + column.entries[0].label : column.tieCount + ' categories tie for most frequent'} ({column.modalCount} observations each). Shares use the {column.valid} valid values.</p>
        {column.omitted > 0 && <p>The remainder combines {column.omitted} categories outside the display cap.</p>}
        <DataTable key={column.id} caption={names.get(column.id) + ' frequencies'}
          headers={['Category', 'Kind', 'Count', 'Share of valid']}
          rows={column.entries.map(({ id, label, count, share }) =>
            [label, id === 'remainder' ? 'Remainder' : count === column.modalCount ? 'Most frequent' : 'Source category', count, (share * 100).toFixed(2) + '%'])} />
      </> : <p>No valid observations for frequency analysis.</p>}
    </section>
  );
}

export default function DashboardResults({ result, profile, names, configs, researcher }) {
  const { numeric, categories, charts, correlations } = result;
  const byId = new Map(charts.map((spec, i) => [spec.id ?? 'recommended-' + (i + 1), spec]));
  const percent = (count) => profile.cells ? (100 * count / profile.cells).toFixed(2) + '% of selected cells' : 'Unavailable';

  return (
    <div className="dataset-results">
      <section className="dataset-panel" aria-labelledby="dashboard-overview">
        <h3 id="dashboard-overview">Dashboard overview</h3>
        <p>{profile.records.toLocaleString()} selected records · {numeric.length} numeric columns · {categories.length} categorical or Boolean columns · {configs.length} charts</p>
        <p>Selected quality: {profile.missing} missing ({percent(profile.missing)}) · {profile.invalid} invalid ({percent(profile.invalid)}) · {profile.unvalidated} unvalidated ({percent(profile.unvalidated)})</p>
        <p>Calculations use all compatible observations for each result. Missing and invalid values are excluded where relevant. Duplicate records remain included.</p>
        {researcher && <p>Quartiles interpolate at (n−1)p. Variance and standard deviation use n−1. Temporal plots retain source timestamps and show zoned timestamps on a UTC axis.</p>}
      </section>
      {profile.records === 0 && <p className="analytics-builder-note" role="status">No records match the applied filters. Edit or reset the filters to select records.</p>}
      {profile.records > 0 && <>
      <section className="dataset-panel" aria-labelledby="dashboard-statistics">
        <h3 id="dashboard-statistics">Descriptive statistics</h3>
        {numeric.length ? <DataTable caption="Numeric summaries by active column" pageSize={10}
          headers={['Column', 'Total', 'Valid', 'Missing', 'Invalid', ...stats.map(([, title]) => title)]}
          rows={numeric.map((row) => [names.get(row.id), ...counts.map((key) => row[key]), ...stats.map(([key]) => displayNumber(row[key]))])}
        /> : <p>No columns have a numeric interpretation. Identifiers and columns requiring review are excluded.</p>}
      </section>
      {categories.length > 0 && <CategorySummary categories={categories} names={names} />}
      </>}
      <section className="dashboard-charts" aria-labelledby="dashboard-charts">
        <h3 id="dashboard-charts">Dashboard charts</h3>
        {configs.length ? <div className="dashboard-chart-grid">
          {configs.map((config, index) => {
            const spec = byId.get(config.id);
            return spec?.unavailable ? <article className="analytics-chart" key={config.id}>
              <h4>{config.title || 'Chart ' + (index + 1)}</h4><p>{spec.unavailable}</p>
            </article> : spec && <GeneratedChart key={config.id} spec={spec} config={config} names={names} />;
          })}
        </div> : <p className="analytics-builder-note">The active schema and available observations do not support a meaningful automatic chart.</p>}
      </section>
      {profile.records > 0 && correlations.keys.length > 0 && <section className="dataset-panel" aria-labelledby="dashboard-correlation">
        <h3 id="dashboard-correlation">Pearson correlation</h3>
        <p>Each pair uses rows with both numeric values present and valid. Correlation requires at least three pairs and variation in both columns. Correlation does not imply causation.</p>
        <p>Symmetric pairs appear once. Diagonals use the same eligibility rules.</p>
        <DataTable caption="Pairwise Pearson correlations" headers={['First column', 'Second column', 'Paired rows', 'Pearson r']}
          rows={correlations.pairs.map(([i, j, n, r]) =>
            [names.get(correlations.keys[i]), names.get(correlations.keys[j]), n, displayNumber(r)])} />
      </section>}
    </div>
  );
}
