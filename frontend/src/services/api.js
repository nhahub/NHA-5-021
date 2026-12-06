import { permissionEvent } from '../features/access/context.js';

const baseUrl = (import.meta.env?.VITE_API_BASE_URL || '/api').replace(/\/+$/, '');

export class ApiError extends Error {
  constructor(message, { status, payload = null, cause } = {}) {
    super(message, { cause });
    this.name = 'ApiError';
    this.status = status;
    this.payload = payload;
  }
}

// Paths are relative to the configured API base, such as '/catalog'.
export async function apiFetch(path, { headers, credentials = 'include', ...options } = {}) {
  const requestHeaders = new Headers(headers);
  if (!requestHeaders.has('Accept')) requestHeaders.set('Accept', 'application/json');

  let response;
  try {
    response = await fetch(`${baseUrl}/${path.replace(/^\/+/, '')}`, {
      ...options,
      credentials,
      headers: requestHeaders,
    });
  } catch (cause) {
    if (options.signal?.aborted || cause.name === 'AbortError') throw cause;
    throw new ApiError('Could not reach the API.', { cause });
  }

  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    if (response.status === 403 && globalThis.window && path.startsWith('/') && typeof payload?.required_permission === 'string') {
      window.dispatchEvent(new CustomEvent(permissionEvent, { detail: payload.required_permission }));
    }
    throw new ApiError(`API request failed with HTTP ${response.status}.`, {
      status: response.status,
      payload,
    });
  }
  if (response.status === 204 || response.status === 205 || options.method?.toUpperCase() === 'HEAD') {
    return null;
  }

  try {
    return await response.json();
  } catch (cause) {
    if (options.signal?.aborted || cause.name === 'AbortError') throw cause;
    throw new ApiError('Could not read a valid JSON response from the API.', {
      status: response.status,
      cause,
    });
  }
}
