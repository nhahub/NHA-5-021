import { apiFetch } from '../../services/api.js';

export const maxSide = 4096;
export const maxFiles = 16 * 1024 * 1024 - 8192;
export const roles = { before: 'Earlier observation', after: 'Later observation', valid_mask: 'Joint quality mask' };
export const classes = {
  vegetation_gain: { label: 'Vegetation gain', color: '#3bd46d', bit: 1 },
  vegetation_loss: { label: 'Vegetation loss', color: '#ef9c42', bit: 2 },
  water_gain: { label: 'Water gain', color: '#28b8ff', bit: 4 },
  water_loss: { label: 'Water loss', color: '#cc66ff', bit: 8 },
};
// Legacy responses carry water placeholders even when the service withholds water.
export function assessedCover(result) {
  const water = result.water_assessment !== 'inconclusive';
  return {
    layers: water ? ['vegetation', 'water'] : ['vegetation'],
    transitions: Object.entries(classes).filter(([key]) => water || key.startsWith('vegetation_')),
  };
}

export const limitations = 'The model estimates changes within the jointly comparable grid. Clouds, shadow, season, sensor differences and misregistration can produce apparent change. Counts are analysis cells; geographic area requires georeferencing.';
const positiveInt = (value) => Number.isSafeInteger(value) && value > 0;
const dimensions = (value) => Array.isArray(value) && value.length === 2 && value.every((side) => positiveInt(side) && side <= maxSide);
const within = (v, min, max) => Number.isFinite(v) && v >= min && v <= max;
const dataImage = (kind, value) => typeof value === 'string' && value.startsWith(`data:image/${kind};base64,`) &&
  value.length > 30 && /^[A-Za-z0-9+/]+={0,2}$/.test(value.slice(value.indexOf(',') + 1));
const hash = (value) => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value);

const withheldReasons = new Set(['global_color_transform', 'grid_translation', 'spatial_lighting',
  'local_warp_and_lighting', 'insufficient_alignment_evidence', 'unreliable_alignment', 'smooth_exposure', 'translation_below_confidence']);
function validRegistration(result) {
  if (result.model_id === 'change-registered-v3-1') {
    const modes = result.inconclusive_reason ? ['abstained'] : ['registered_predicted', 'predicted_unregistered'];
    if (!modes.includes(result.mode_used)) return false;
  }
  const a = result.alignment;
  if (!a || a.grid_size !== 256 || typeof a.method !== 'string') return false;
  const shift = a.shift_px === null || (Array.isArray(a.shift_px) && a.shift_px.length === 2 && a.shift_px.every(Number.isFinite));
  const residual = a.residual_px === null || (Number.isFinite(a.residual_px) && a.residual_px >= 0);
  return shift && residual && (result.inconclusive_reason === null
    ? positiveInt(result.valid_pixels) && a.shift_px !== null && a.residual_px !== null
    : result.valid_pixels === 0 && withheldReasons.has(result.inconclusive_reason));
}

export function validateChange(result) {
  const geometry = result?.input_geometry;
  if (typeof result?.model_id !== 'string' || !result.model_id || !hash(result.model_sha256) || !hash(result.runtime_artifact_sha256) ||
      !positiveInt(result.grid_size) || (["change-registered-v3", "change-registered-v3-1"].includes(result.model_id) ? !validRegistration(result) : !positiveInt(result.valid_pixels)) || result.valid_pixels > result.grid_size ** 2 ||
      !dimensions(result.source_dimensions) || !dimensions(geometry?.before_dimensions) ||
      !dimensions(geometry?.after_dimensions) || !dimensions(geometry?.comparison_dimensions) ||
      typeof geometry.earlier_resized !== 'boolean' || typeof geometry.aspect_ratio_adjusted !== 'boolean' ||
      typeof result.quality_mask_applied !== 'boolean' ||
      !Object.keys(classes).every((key) => Number.isSafeInteger(result.changes?.[key]?.pixels) &&
        within(result.changes[key].pixels, 0, result.valid_pixels) && within(result.changes[key].percent, 0, 100)) ||
      !['vegetation', 'water'].every((key) => within(result.net?.[key]?.percentage_points, -100, 100) &&
        (['gain', 'loss', 'stable'].includes(result.net[key].direction) || (result.inconclusive_reason && result.net[key].direction === 'inconclusive'))) ||
      ((result.structural_change !== undefined || result.structural_overlay_png !== undefined) &&
        (!Number.isSafeInteger(result.structural_change?.pixels) || !within(result.structural_change.pixels, 0, result.valid_pixels) ||
         !within(result.structural_change.percent, 0, 100) || !dataImage('png', result.structural_overlay_png))) ||
      !dataImage('png', result.overlay_png) || !dataImage('png', result.mask_png) ||
      !['before', 'after'].every((key) => dataImage('jpeg', result.previews?.[key]))) {
    throw new Error('The scientific service returned an incomplete or invalid comparison.');
  }
  const urban = result.urban_vegetation;
  if (urban !== undefined && (!['urban-vegetation-v1', 'urban-vegetation-v2', 'urban-vegetation-v3'].includes(urban?.model_id) || !hash(urban.model_sha256) ||
    ![urban.valid_pixels, urban.gain_pixels, urban.loss_pixels].every((n) => Number.isSafeInteger(n) && within(n, 0, 256 ** 2)) ||
    (urban.model_id === 'urban-vegetation-v3' && !['evaluated', 'global_color_transform', 'grid_translation', 'insufficient_coverage'].includes(urban.assessment)) ||
    urban.gain_pixels + urban.loss_pixels > urban.valid_pixels || !dataImage('png', urban.overlay_png))) {
    throw new Error('The urban vegetation result is incomplete.');
  }
  return result;
}

export function comparisonError(error) {
  if (error.name === 'TimeoutError' || error.status === 408) return 'The comparison timed out. Try again or select smaller files.';
  if (error.status === 503) return 'Satellite comparison is disabled or the model is unavailable on this service.';
  if (error.status === 429) return 'The service is processing another comparison. Try again shortly.';
  if (error.status === 413) return 'The multipart upload exceeds the 16 MiB service limit.';
  if (error.status === 400 || error.status === 415) return 'The service rejected the pair or mask. Check formats, dimensions and jointly usable coverage.';
  if (error.status >= 500 || error.message === 'Could not reach the API.') return 'The scientific service is unavailable or inference failed. Try again.';
  return 'The comparison could not be completed. The response may be invalid.';
}

export function createBody(inputs) {
  const body = new FormData();
  for (const role of Object.keys(roles)) {
    if (inputs[role]) body.append(role, inputs[role].blob, `${role}.${inputs[role].format}`);
  }
  return body;
}

export async function runChange(inputs, signal, modelId = '', urban = false) {
  const query = new URLSearchParams({ previews: '1' });
  if (urban) query.set('urban_vegetation', '1');
  if (modelId) query.set('model', modelId);
  const result = validateChange(await apiFetch(`/v1/images/predict-change?${query}`, {
    method: 'POST', body: createBody(inputs), signal: AbortSignal.any([signal, AbortSignal.timeout(90000)]),
  }));
  if (urban && !result.urban_vegetation) throw new Error('Missing urban vegetation result.');
  if (modelId && result.model_id !== modelId) throw new Error('The response used a different satellite model.');
  return result;
}

export const getHealth = (_, signal) => apiFetch('/health', { signal: AbortSignal.any([signal, AbortSignal.timeout(10000)]) });
