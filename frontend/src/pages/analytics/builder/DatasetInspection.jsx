import { percentage, typeLabels } from './schema.js';

const count = new Intl.NumberFormat('en-US');

function RawText({ value }) {
  return value.length > 180 ? <details className="dataset-raw"><summary>Show full value ({count.format(value.length)} characters)</summary>
    <span>{value}</span></details> : <span className="dataset-raw">{value}</span>;
}

export function DatasetSummary({ file, profile }) {
  const { records, cells, columns, missing, invalid, unvalidated, duplicates, review } = profile;
  const stats = [
    ['Records', count.format(records)], ['Columns', count.format(columns.length)], ['Data cells', count.format(cells)],
    ['Completeness', percentage(cells - missing, cells)], ['Missing cells', count.format(missing) + ' · ' + percentage(missing, cells)],
    ['Invalid cells', count.format(invalid) + ' · ' + percentage(invalid, cells)],
    ['Present, awaiting review', count.format(unvalidated)],
    ['Exact duplicates after first', count.format(duplicates)], ['Columns to review', count.format(review)],
  ];
  return (
    <section className="dataset-panel" aria-labelledby="dataset-overview">
      <div className="dataset-section-title">
        <h2 id="dataset-overview" tabIndex={-1}>Source dataset overview</h2>
        <p className="dataset-file"><strong>{file.name}</strong> · {count.format(file.size)} bytes</p>
      </div>
      <dl className="dataset-metrics">{stats.map(([label, value]) =>
        <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
      <p>Cell percentages use all {count.format(cells)} data cells. Completeness measures how many cells are present. Exact repeat records stay in the dataset.</p>
    </section>
  );
}

export function ColumnSchema({ columns, overrides, metadata, onType, onMetadata }) {
  return (
    <section className="dataset-panel" aria-labelledby="dataset-schema">
      <div className="dataset-section-title">
        <h2 id="dataset-schema">Column schema</h2>
        <p>Open a column to review the suggested interpretation, correct its type, or add a display label and units.</p>
      </div>
      <div className="dataset-columns">
        {columns.map((column) => {
          const { id, name, repeated, activeType, inferredType, reason, missing, invalid, unvalidated, valid, observations, distinct, review } = column;
          const presentation = metadata[id] ?? {};
          return (
            <details className="dataset-column" key={id}>
              <summary>
                <span className="dataset-column-summary">
                  <strong title={name}>{presentation.label || name}</strong>
                  <code>{id}</code>
                  <span>{typeLabels[activeType]}</span>
                  {review && <span className="dataset-review">Review</span>}
                </span>
              </summary>
              <div className="dataset-column-content">
                <div><p>Original header {repeated && <span>· repeated name</span>}</p><RawText value={name} /></div>
                <p>Inferred <strong>{typeLabels[inferredType]}</strong>. {reason}</p>
                <dl className="dataset-column-counts">
                  <div><dt>Observations</dt><dd>{count.format(observations)}</dd></div>
                  <div><dt>{activeType === 'unknown' ? 'Present, awaiting review' : 'Compatible'}</dt><dd>{count.format(activeType === 'unknown' ? unvalidated : valid)}</dd></div>
                  <div><dt>Missing</dt><dd>{count.format(missing)} · {percentage(missing, observations)}</dd></div>
                  <div><dt>Invalid</dt><dd>{count.format(invalid)} · {percentage(invalid, observations)}</dd></div>
                  <div><dt>Distinct nonmissing strings</dt><dd>{count.format(distinct)}</dd></div>
                </dl>
                <div className="dataset-schema-fields">
                  <label>Active interpretation
                    <select value={overrides[id] ?? ''} onChange={(event) => onType(id, event.target.value)}>
                      <option value="">Automatic · {typeLabels[inferredType]}</option>
                      {Object.entries(typeLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
                    </select>
                  </label>
                  <label>Display label (optional)
                    <input value={presentation.label ?? ''} onChange={(event) => onMetadata(id, 'label', event.target.value)} />
                  </label>
                  <label>Units (optional)
                    <input value={presentation.unit ?? ''} onChange={(event) => onMetadata(id, 'unit', event.target.value)} />
                  </label>
                </div>
              </div>
            </details>
          );
        })}
      </div>
    </section>
  );
}

export function DatasetPreview({ profile, metadata, selected = false }) {
  const id = selected ? 'selected-preview' : 'dataset-preview';
  return (
    <section className="dataset-panel" aria-labelledby={id}>
      <h2 id={id}>{selected ? 'Selected records preview' : 'Original data preview'}</h2>
      <p id={id + '-caption'}>Showing the first {count.format(profile.preview.length)} of {count.format(profile.records)} records, up to 100. Profiling uses every record in this cohort.</p>
      <div className="dataset-table-scroll" role="region" aria-labelledby={id} tabIndex={0}>
        <table className="analytics-table dataset-table" aria-describedby={id + '-caption'}>
          <thead><tr><th scope="col">Row</th>{profile.columns.map(({ id, name, repeated }) =>
            <th scope="col" key={id}><RawText value={name} />{repeated && <small>{id}</small>}
              {(metadata[id]?.label || metadata[id]?.unit) && <small>{[metadata[id].label, metadata[id].unit].filter(Boolean).join(' · ')}</small>}
            </th>)}</tr></thead>
          <tbody>{profile.preview.map(({ values, statuses, row }, index) => <tr key={index}>
            <th scope="row">{row ?? index + 1}</th>
            {values.map((value, column) => <td key={profile.columns[column].id} data-cell-status={statuses[column]}>
              {statuses[column] !== 'valid' && <span className="dataset-cell-label">{{ missing: 'Missing', invalid: 'Invalid', unvalidated: 'Needs review' }[statuses[column]]}</span>}
              <RawText value={value} />
            </td>)}
          </tr>)}</tbody>
        </table>
      </div>
    </section>
  );
}
