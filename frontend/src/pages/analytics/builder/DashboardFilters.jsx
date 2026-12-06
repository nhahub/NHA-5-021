import { useState } from 'react';
import { Button } from '../../../components/common/primitives.jsx';
import { comparisonKinds, newCondition, qualityStates } from './filters.js';

const kinds = { range: 'Inclusive range', values: 'Selected values', quality: 'Cell quality' };
const statuses = { missing: 'Missing', invalid: 'Invalid', valid: 'Compatible', unvalidated: 'Unvalidated' };
const visibleValue = (value) => {
  const string = JSON.stringify(value);
  return string.length > 100 ? string.slice(0, 99) + '…' : string;
};
const columnLabel = (column, metadata) => (metadata[column.id]?.label || column.name) + ' · ' + column.id;

function ValueOptions({ filter, column, result, busy, lookup, update }) {
  const [query, setQuery] = useState('');
  const choices = column.activeType === 'boolean' ? [true, false] : result?.values ?? [];
  function toggle(value) {
    const selected = filter.values.includes(value);
    update({ values: selected ? filter.values.filter((other) => other !== value) : [...filter.values, value] });
  }
  return (
    <div className="dashboard-filter-options">
      {column.activeType === 'category' && <div className="actions">
        <label>Search actual categories<input value={query} onChange={(event) => setQuery(event.target.value)} /></label>
        <Button variant="secondary" disabled={busy} onClick={() => lookup({ id: filter.id, column: filter.column, search: query, page: 0 })}>Find categories</Button>
      </div>}
      <p>{filter.values.length} selected{filter.values.length ? ' · ' + filter.values.slice(0, 3).map(visibleValue).join(', ') +
        (filter.values.length > 3 ? ', …' : '') : ''}</p>
      {choices.map((value) => <label className="dashboard-check" key={String(value)}>
        <input type="checkbox" checked={filter.values.includes(value)} onChange={() => toggle(value)} />
        <span title={String(value)}>{visibleValue(value)}</span>
      </label>)}
      {filter.values.length > 0 && <Button variant="secondary" onClick={() => update({ values: [] })}>Clear selected values</Button>}
      {result && <div className="actions">
        <Button variant="secondary" disabled={busy || result.page === 0} onClick={() => lookup({ ...result.request, page: result.page - 1 })}>Previous categories</Button>
        <span role="status">{result.total} matches · Page {result.page + 1} of {result.pages}</span>
        <Button variant="secondary" disabled={busy || result.page + 1 >= result.pages} onClick={() => lookup({ ...result.request, page: result.page + 1 })}>Next categories</Button>
      </div>}
    </div>
  );
}

export default function DashboardFilters({ columns, metadata, drafts, applied, result, busy, onAdd, onChange, onRemove, onApply, onReset, lookup }) {
  return (
    <section className="dataset-panel" aria-labelledby="dashboard-filters">
      <h2 id="dashboard-filters" tabIndex={-1}>Filters</h2>
      <p>All conditions must match (AND). Any selected category can match within one condition (OR). Edits take effect when you apply filters.</p>
      {applied.length > 0 && <div>
        <h3>Applied conditions</h3>
        <ul>{applied.map((filter) => {
          const column = columns.find(({ id }) => id === filter.column);
          return <li key={filter.id}>{columnLabel(column, metadata)} · {filter.kind === 'range' ?
            (filter.min || 'No minimum') + ' to ' + (filter.max || 'No maximum') :
            filter.kind === 'quality' ? statuses[filter.status] : filter.values.slice(0, 3).map(visibleValue).join(' or ') +
              (filter.values.length > 3 ? ' and ' + (filter.values.length - 3) + ' more choices' : '')}</li>;
        })}</ul>
      </div>}
      {drafts.map((filter, index) => {
        const column = columns.find(({ id }) => id === filter.column);
        const compatible = comparisonKinds(column.activeType);
        const update = (changes) => onChange(filter.id, changes);
        const resultForFilter = result?.request.id === filter.id && result.request.column === filter.column ? result : null;
        return (
          <fieldset className="dashboard-fieldset" key={filter.id}>
            <legend>Condition {index + 1}</legend>
            <div className="dataset-schema-fields">
              <label>Column<select value={filter.column} onChange={(event) => onChange(filter.id,
                newCondition(filter.id, columns.find(({ id }) => id === event.target.value)))}>
                {columns.map((item) => <option key={item.id} value={item.id}>{columnLabel(item, metadata)}</option>)}
              </select></label>
              <label>Condition type<select value={filter.kind} onChange={(event) => update({ kind: event.target.value })}>
                {!compatible.includes(filter.kind) && <option value={filter.kind}>Choose a compatible condition</option>}
                {compatible.map((kind) => <option key={kind} value={kind}>{kinds[kind]}</option>)}
              </select></label>
              <div><Button variant="secondary" onClick={() => onRemove(filter.id)}>Remove condition {index + 1}</Button></div>
            </div>
            {!compatible.includes(filter.kind) ? <p>This condition needs review after the type change.</p> :
              filter.kind === 'range' ? <div className="dataset-schema-fields">
                {['min', 'max'].map((key) => <label key={key}>{key === 'min' ? 'Minimum' : 'Maximum'}
                  <input type={column.activeType === 'date' ? 'date' : 'text'} value={filter[key]}
                    placeholder={column.activeType === 'datetime' ? '2026-01-01T12:00Z' : undefined}
                    onChange={(event) => update({ [key]: event.target.value })} />
                </label>)}
              </div> : filter.kind === 'quality' ? <div className="dataset-schema-fields">
                <label>Cell status<select value={filter.status} onChange={(event) => update({ status: event.target.value })}>
                  {!qualityStates(column.activeType).includes(filter.status) && <option value={filter.status}>Choose an available status</option>}
                  {qualityStates(column.activeType).map((key) => <option key={key} value={key}>{statuses[key]}</option>)}
                </select></label>
              </div> : <ValueOptions key={filter.column} filter={filter} column={column} result={resultForFilter} busy={busy} lookup={lookup} update={update} />}
          </fieldset>
        );
      })}
      <div className="actions">
        <Button variant="secondary" onClick={onAdd}>Add condition</Button>
        <Button disabled={busy} onClick={onApply}>Apply filters</Button>
        <Button variant="secondary" disabled={busy || !(drafts.length || applied.length)} onClick={onReset}>Reset filters</Button>
      </div>
    </section>
  );
}
