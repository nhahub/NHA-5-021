import { Link, useSearchParams } from 'react-router-dom';
import { Button, EmptyState, FormField, LoadingState } from '../../components/common/primitives.jsx';
import { candidatePath, catalogLimit, catalogParams, fetchCatalog, missions, priorities, queryLimit } from './catalogApi.js';
import { CatalogError, ScientificValue } from './ScientificValues.jsx';
import { transitFields } from './science.js';
import { useCatalogRequest } from './useCatalogRequest.js';
import { useResearcherPresentation } from './useResearcherPresentation.js';

function CatalogFilters({ filters, apply }) {
  function submit(event) {
    event.preventDefault();
    apply(catalogParams(new URLSearchParams(new FormData(event.currentTarget))));
  }

  return (
    <form className="exo-filters" aria-label="Catalog filters" onSubmit={submit}>
      <FormField id="catalog-q" label="Candidate identifier" name="q" type="search"
        placeholder="Search by identifier" maxLength={queryLimit} defaultValue={filters.get('q') ?? ''} />
      <label className="field">Mission
        <select name="mission" defaultValue={filters.get('mission') ?? ''}>
          <option value="">All missions</option>
          {missions.map((mission) => <option key={mission}>{mission}</option>)}
        </select>
      </label>
      <label className="field">Research priority
        <select name="priority" defaultValue={filters.get('priority') ?? ''}>
          <option value="">All priorities</option>
          {priorities.map((priority) => <option key={priority} value={priority}>{priority}</option>)}
        </select>
      </label>
      <div className="actions">
        <Button type="submit">Search</Button>
        <Button type="reset" variant="secondary" onClick={() => apply(new URLSearchParams())}>Reset filters</Button>
      </div>
    </form>
  );
}

function CatalogTable({ rows, query }) {
  return (
    <div className="exo-table-scroll" tabIndex={0} role="region" aria-label="Scrollable catalog results">
      <table className="exo-table">
        <caption>Catalog results</caption>
        <thead>
          <tr>
            <th scope="col">Identifier</th><th scope="col">Mission</th><th scope="col">Source disposition</th>
            {transitFields.map(({ key, label, unit }) => <th className="exo-numeric-cell" scope="col" key={key}>{label} <small>({unit})</small></th>)}
            <th scope="col">Research priority</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={`${row.mission}:${row.id}`}>
              <th scope="row"><Link to={candidatePath(row.id, row.mission)}
                state={{ catalogQuery: query }} aria-label={`${row.id}, ${row.mission}`}>{row.id}</Link></th>
              <td>{row.mission}</td><td className="exo-code">{row.disposition ?? 'Unavailable'}</td>
              {transitFields.map(({ key, digits }) => <td className="exo-numeric-cell" key={key}><ScientificValue value={row[key]} digits={digits} /></td>)}
              <td>{row.priority ?? 'Unavailable'}
                {typeof row.evidence_coverage === 'number' && row.evidence_coverage < 1 &&
                  <small className="exo-incomplete">Incomplete rubric evidence</small>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function ExoplanetCatalog() {
  const researcher = useResearcherPresentation();
  const [params, setParams] = useSearchParams();
  const filters = catalogParams(params);
  const query = filters.toString();
  const { data, error, loading, retry } = useCatalogRequest(fetchCatalog, query);

  return (
    <div className="exo-page" data-destination="exoplanets">
      <header className="exo-heading">
        <nav aria-label="Breadcrumb"><Link to="/exoplanets">Exoplanet Explorer</Link></nav>
        <h1>Exoplanet Catalog</h1>
        <p>{researcher
          ? 'Query Kepler and TESS release records by identifier, mission, and follow-up rubric category. Source dispositions are preserved verbatim.'
          : 'Search Kepler and TESS records by identifier. The source disposition records how the mission catalog classified each signal. Research priority is a separate guide for follow-up.'}</p>
      </header>
      <CatalogFilters key={query} filters={filters} apply={setParams} />
      <p className="exo-limit">The service returns at most {catalogLimit} records per request. Refine the search or filters to find a specific record.</p>
      {loading && <LoadingState message="Loading catalog results…" />}
      {error && <CatalogError error={error} retry={retry} />}
      {data && (
        <>
          <p className="exo-count" role="status">{data.length} {data.length === 1 ? 'record' : 'records'} returned</p>
          {data.length ? <CatalogTable rows={data} query={query} /> : (
            <EmptyState title="No matching records returned" description="Try a different identifier or broaden your filters." />
          )}
        </>
      )}
    </div>
  );
}
