import { apiFetch } from '../../../services/api.js';
import { lookupCandidate } from '../catalogApi.js';
import { endpoints } from './contracts.js';
import { validateResult } from './validation.js';

const deadline = (signal) => AbortSignal.any([signal, AbortSignal.timeout(15000)]);
export const loadCandidate = (query, signal) => lookupCandidate(query, deadline(signal));
export const loadMetrics = (_, signal) => apiFetch('/metrics', { signal: deadline(signal) });
export const loadHealth = (_, signal) => apiFetch('/health', { signal: deadline(signal) });

export async function submitAnalysis(mode, input, signal) {
  const result = await apiFetch(endpoints[mode], {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input), signal: deadline(signal),
  });
  return validateResult(mode, result);
}

export function analyzeError(error) {
  if (error.name === 'TimeoutError') return 'The request timed out. Please try again.';
  if (error.status === 400 || error.status === 413) return 'The service rejected the submitted input. Review the values or image format before trying again.';
  if (error.status >= 500 || error.message === 'Could not reach the API.') return 'The scientific service is unavailable. Confirm that the service and model artifacts are loaded, then retry.';
  return 'The scientific request failed or returned data in an unexpected format. Please try again.';
}
