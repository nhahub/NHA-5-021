import { ErrorState } from '../../components/common/primitives.jsx';
import { formatMeasurement } from './science.js';

export function ScientificValue({ value, digits, unit }) {
  const formatted = formatMeasurement(value, digits);
  if (formatted === null) return <span className="exo-missing" role="img" aria-label="Unavailable" title="Unavailable">—</span>;
  return <span className="exo-number">{formatted}{unit && <small> {unit}</small>}</span>;
}

export function CatalogError({ error, retry }) {
  const unavailable = error.status >= 500 || error.message === 'Could not reach the API.';
  return <ErrorState onRetry={retry} message={unavailable
    ? 'The scientific catalog service is unavailable. Check that it is running and try again.'
    : 'The scientific catalog request failed. Try again.'} />;
}
