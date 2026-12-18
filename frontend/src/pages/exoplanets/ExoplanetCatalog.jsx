import { Link, useSearchParams } from 'react-router-dom';
import WorkspaceBanner from '../../components/common/WorkspaceBanner.jsx';
import { Button, EmptyState, FormField, LoadingState } from '../../components/common/primitives.jsx';
import { imagery } from '../public/imagery.js';
import { candidatePath, catalogLimit, catalogParams, fetchCatalog, fetchSnapshot, missions, priorities, queryLimit } from './catalogApi.js';
import { CatalogError, ScientificValue } from './ScientificValues.jsx';
import { transitFields } from './science.js';
import { useCatalogRequest } from './useCatalogRequest.js';
import { useResearcherPresentation } from './useResearcherPresentation.js';
import './exoplanets.css';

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

function CatalogTable({ rows, query, snapshot }) {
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
              <th scope="row">{snapshot ? row.id : <Link to={candidatePath(row.id, row.mission)}
                state={{ catalogQuery: query }} aria-label={`${row.id}, ${row.mission}`}>{row.id}</Link>}</th>
              <td><span className="exo-mission">{row.mission}</span></td>
              <td><span className="exo-disposition">{row.disposition ?? 'Unavailable'}</span></td>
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

export default function ExoplanetCatalog({ snapshot = false }) {
  const researcher = useResearcherPresentation();
  const [params, setParams] = useSearchParams();
  const filters = catalogParams(params);
  const query = filters.toString();
  const activeFilters = [['q', 'Identifier'], ['mission', 'Mission'], ['priority', 'Priority']]
    .filter(([key]) => filters.has(key));
  const { data, error, loading, retry } = useCatalogRequest(snapshot ? fetchSnapshot : fetchCatalog, query);

  return (
    <div className={snapshot ? 'frame exo-page exo-catalog public-catalog' : 'exo-page exo-catalog'} data-destination="exoplanets">
      <WorkspaceBanner
        eyebrow="Exoplanet Explorer · Candidate Catalog"
        title="Exoplanet Catalog"
        description={snapshot ? 'Public release snapshot · Search Kepler and TESS by identifier, mission or research priority. No sign-in required.' : researcher
          ? 'Query Kepler and TESS release records by identifier, mission, and follow-up rubric category. Source dispositions are preserved verbatim.'
          : 'Search Kepler and TESS records by identifier. Source dispositions reflect mission vetting, while research priority guides follow-up observations.'}
        image={imagery.rockyExoplanet}
        motif="orbital"
      />
      <CatalogFilters key={query} filters={filters} apply={setParams} />
      <div className="exo-query-summary">
        <p className={data ? 'exo-count' : 'sr-only'} role="status" aria-atomic="true">
          {data && `${data.length} ${data.length === 1 ? 'record' : 'records'} returned`}
        </p>
        <p className="exo-limit">Up to {catalogLimit} matches per request.</p>
        {activeFilters.length > 0 && <ul className="exo-query-filters" aria-label="Applied catalog filters">
          {activeFilters.map(([key, label]) => <li key={key}><span>{label}</span> {filters.get(key)}</li>)}
        </ul>}
      </div>
      {loading && <LoadingState message="Loading catalog results…" />}
      {error && <CatalogError error={error} retry={retry} />}
      {data && (data.length ? <CatalogTable rows={data} query={query} snapshot={snapshot} /> :
        <EmptyState title="No matching records returned" description="Try a different identifier or broaden your filters." />)}
    </div>
  );
}
