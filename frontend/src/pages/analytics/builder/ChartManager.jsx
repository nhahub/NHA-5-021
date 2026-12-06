import { useState } from 'react';
import { Button } from '../../../components/common/primitives.jsx';
import { availableFamilies, chartError, chartFamilies, compatibleColumns, defaultChart } from './chartConfig.js';

function ChartEditor({ config, columns, names, busy, onSave }) {
  const [draft, setDraft] = useState(config);
  const error = chartError(draft, columns);
  const family = chartFamilies[draft.kind];
  const families = availableFamilies(columns);
  const edit = (changes) => setDraft((current) => ({ ...current, ...changes }));
  return (
    <form className="dataset-schema-fields" onSubmit={(event) => { event.preventDefault(); if (!error) onSave(draft); }}>
      <label>Chart family<select value={draft.kind} onChange={(event) => edit({ ...defaultChart(event.target.value, columns), title: draft.title })}>
        {!families.includes(draft.kind) && <option value={draft.kind}>{family.label} · unavailable</option>}
        {families.map((kind) => <option key={kind} value={kind}>{chartFamilies[kind].label}</option>)}
      </select></label>
      <label>Chart title<input maxLength={100} value={draft.title} onChange={(event) => edit({ title: event.target.value })} /></label>
      {family.roles.map(([label], index) => {
        const options = compatibleColumns(columns, draft.kind, index);
        return <label key={label}>{label}<select value={draft.columns[index] ?? ''} onChange={(event) => {
          const selected = [...draft.columns];
          selected[index] = event.target.value;
          edit({ columns: selected });
        }}>
          {!options.some(({ id }) => id === draft.columns[index]) && <option value={draft.columns[index] ?? ''}>Choose a compatible column</option>}
          {options.map(({ id }) => <option key={id} value={id}>{names.get(id)} · {id}</option>)}
        </select></label>;
      })}
      {draft.kind === 'quality' && <label>Quality column<select value={draft.columns[0] ?? ''} onChange={(event) => edit({ columns: event.target.value ? [event.target.value] : [] })}>
        <option value="">All columns (up to 20 shown)</option>
        {columns.map(({ id }) => <option key={id} value={id}>{names.get(id)} · {id}</option>)}
      </select></label>}
      {draft.kind === 'histogram' && <label>Histogram bins (1–30, blank for automatic)
        <input type="number" min="1" max="30" value={draft.bins ?? ''} onChange={(event) =>
          edit({ bins: event.target.value === '' ? null : Number(event.target.value) })} /></label>}
      {draft.kind === 'frequency' && <label>Frequency display<select value={draft.presentation} onChange={(event) => edit({ presentation: event.target.value })}>
        <option value="count">Count</option><option value="percent">Percentage of valid rows</option>
      </select></label>}
      {draft.kind === 'grouped' && <label>Group measure<select value={draft.aggregation} onChange={(event) => edit({ aggregation: event.target.value })}>
        <option value="mean">Mean</option><option value="median">Median</option><option value="count">Valid paired observations</option>
      </select></label>}
      <div className="actions"><Button type="submit" variant="secondary" disabled={busy || Boolean(error)}>Apply chart settings</Button></div>
      {error && <p role="status">{error}</p>}
    </form>
  );
}

export default function ChartManager({ configs, columns, names, busy, onAdd, onSave, onMove, onRemove, onRestore }) {
  const [addKind, setAddKind] = useState('histogram');
  const families = availableFamilies(columns);
  const kind = families.includes(addKind) ? addKind : families[0];
  return (
    <section className="dataset-panel" aria-labelledby="chart-manager">
      <h3 id="chart-manager">Manage charts</h3>
      <p>{configs.length} of 6 charts. Available families depend on active column types. A chart can become unavailable when the selected rows lack compatible values.</p>
      <div className="actions dashboard-add-chart">
        <label>Chart to add<select value={kind ?? ''} onChange={(event) => setAddKind(event.target.value)}>
          {families.map((entry) => <option key={entry} value={entry}>{chartFamilies[entry].label}</option>)}
        </select></label>
        <Button variant="secondary" disabled={busy || configs.length >= 6 || !kind} onClick={() => onAdd(defaultChart(kind, columns))}>Add chart</Button>
        <Button variant="secondary" disabled={busy} onClick={onRestore}>Restore recommendations</Button>
      </div>
      {configs.map((config, index) => <details className="dataset-column" key={config.id}>
        <summary>{index + 1}. {config.title || chartFamilies[config.kind].label}</summary>
        <div className="dataset-column-content">
          <ChartEditor key={JSON.stringify(config)} config={config} columns={columns} names={names} busy={busy} onSave={onSave} />
          <div className="actions">
            <Button variant="secondary" aria-label={'Move up chart ' + (index + 1)} disabled={busy || !index} onClick={() => onMove(index, -1)}>Move up</Button>
            <Button variant="secondary" aria-label={'Move down chart ' + (index + 1)} disabled={busy || index === configs.length - 1} onClick={() => onMove(index, 1)}>Move down</Button>
            <Button variant="secondary" aria-label={'Remove chart ' + (index + 1)} disabled={busy} onClick={() => onRemove(config.id)}>Remove chart</Button>
          </div>
        </div>
      </details>)}
    </section>
  );
}
