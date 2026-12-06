import { apiFetch } from './api.js';

export function submitWorkspace(path, body, method = 'POST') {
  return apiFetch(path, { method, headers: { 'Content-Type': 'application/json', 'X-NVIP-Request': '1' },
    body: JSON.stringify(body) });
}

export function workspaceError(error) {
  return ({
    400: 'Check the details you entered. Invitation codes must be complete, unused, and less than 24 hours old.',
    401: 'Your session has ended. Sign in again.',
    403: 'Your account does not have access to this workspace.',
    409: 'That request conflicts with an earlier change. Refresh and try again.',
    429: 'The service is busy. Try again shortly.',
  })[error.status] || 'The workspace service is unavailable. Please try again.';
}
