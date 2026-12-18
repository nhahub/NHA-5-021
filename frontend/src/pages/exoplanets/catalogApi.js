import { ApiError, apiFetch } from '../../services/api.js';

export const missions = ['Kepler', 'TESS'];
export const priorities = ['high priority', 'low priority', 'insufficient evidence'];
export const catalogLimit = 40;
export const queryLimit = 100;

export function catalogParams(params) {
  const q = (params.get('q') ?? '').trim().slice(0, queryLimit);
  const mission = params.get('mission');
  const priority = params.get('priority');
  const result = new URLSearchParams();
  if (q) result.set('q', q);
  if (missions.includes(mission)) result.set('mission', mission);
  if (priorities.includes(priority)) result.set('priority', priority);
  return result;
}

export const validIdentifier = (id) => /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/.test(id ?? '');

export function candidatePath(id, mission) {
  return `/exoplanets/catalog/${encodeURIComponent(id)}?${new URLSearchParams({ mission })}`;
}

export function fetchSnapshot(query, signal) {
  return fetchCatalog(query, signal, true);
}

export async function fetchCatalog(query, signal, snapshot = false) {
  const response = await apiFetch(`/catalog${snapshot ? '/snapshot' : ''}${query ? `?${query}` : ''}`, { signal });
  if (!Array.isArray(response?.results) || response.results.some((row) =>
    !validIdentifier(row?.id) || !missions.includes(row.mission))) {
    throw new ApiError('Unexpected catalog response.');
  }
  return response.results;
}

export async function lookupCandidate(query, signal) {
  const { q: id, mission } = Object.fromEntries(new URLSearchParams(query));
  const groups = await Promise.all((mission ? [mission] : missions).map(async (source) => {
    const rows = await fetchCatalog(new URLSearchParams({ q: id, mission: source }).toString(), signal);
    return {
      mission: source,
      capped: rows.length >= catalogLimit,
      matches: rows.filter((row) => row.mission === source && row.id.toLowerCase() === id.toLowerCase()),
    };
  }));
  const matches = groups.flatMap((group) => group.matches);
  if (matches.length > 1) return { state: 'ambiguous', choices: [...new Set(matches.map((row) => row.mission))] };
  const bounded = groups.filter((group) => group.capped && !group.matches.length);
  if (matches.length === 1 && !bounded.length) return { state: 'found', row: matches[0] };
  return { state: 'unresolved', capped: bounded.length > 0, choices: matches.map((row) => row.mission) };
}
