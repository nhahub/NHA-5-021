import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '../../../components/common/primitives.jsx';
import { apiFetch } from '../../../services/api.js';
import { candidatePath } from '../catalogApi.js';
import { useCatalogRequest } from '../useCatalogRequest.js';

const pageSize = 8;
const loadSignals = (query, signal) => apiFetch('/science/signals?' + query, { signal });

export default function SignalMetadata({ mission, candidate }) {
  const [offset, setOffset] = useState(0);
  const query = new URLSearchParams({ limit: pageSize, offset });
  if (mission && candidate) { query.set('mission', mission); query.set('candidate_id', candidate); }
  const { data, loading, error, retry } = useCatalogRequest(loadSignals, query.toString());
  return <section aria-label="Signal metadata">
    <h3>Light curve signals</h3>
    {loading && <p role="status">Loading signal metadata…</p>}
    {error && <p role="status">Signal metadata is unavailable. <Button onClick={retry}>Retry</Button></p>}
    {data && <>
      {data.results.length ? <div className="exo-table-scroll" role="region" aria-label="Signal metadata" tabIndex={0}><table className="exo-table">
        <thead><tr>{['Signal', 'Host', 'Candidate', 'Period (days)', 'Clean points'].map(label => <th key={label} scope="col">{label}</th>)}</tr></thead>
        <tbody>{data.results.map(row => <tr key={row.signal_id}>
          <th scope="row">{row.signal_id}</th><td>{row.mission === 'Kepler' ? 'KIC' : 'TIC'} {row.star_id}</td>
          <td>{row.candidate_id || 'No verified link'}</td>
          <td>{row.period_days ?? '—'}</td><td>{row.n_points_clean ?? '—'}</td>
        </tr>)}</tbody></table></div> : <p>No verified signal metadata for this selection.</p>}
      <div className="actions">
        {offset > 0 && <Button onClick={() => setOffset(offset - pageSize)}>Previous signals</Button>}
        {data.next_offset != null && <Button onClick={() => setOffset(data.next_offset)}>Next signals</Button>}
        {candidate && <Link to={candidatePath(candidate, mission)}>Candidate details</Link>}
      </div>
    </>}
  </section>;
}
