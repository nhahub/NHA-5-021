import { missions, priorities } from '../catalogApi.js';
import { componentLabels, fieldsByMode } from './contracts.js';

const decimal = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i;
const limits = { period_days: 200000, duration_hr: 10000, depth_ppm: 1000000 };

export function validateFields(mode, values) {
  const payload = { mission: values.mission };
  const errors = {};
  if (!missions.includes(payload.mission)) errors.mission = 'Select Kepler or TESS.';
  for (const { key } of fieldsByMode[mode]) {
    const raw = String(values[key] ?? '').trim();
    if (!raw) {
      if (mode === 'tabular') errors[key] = 'Enter a measurement.';
      else payload[key] = null;
      continue;
    }
    const value = Number(raw);
    if (!decimal.test(raw) || !Number.isFinite(value)) {
      errors[key] = 'Enter a finite number.';
    } else if (key !== 'magnitude' && value <= 0) {
      errors[key] = 'Enter a value greater than zero.';
    } else if (key === 'depth_ppm' && value > limits.depth_ppm) {
      errors[key] = 'A brightness decrease cannot exceed 1,000,000 ppm.';
    } else if (mode === 'tabular' && value > limits[key]) {
      errors[key] = `The service accepts at most ${limits[key].toLocaleString('en-US')}.`;
    } else {
      payload[key] = value;
    }
  }
  if (payload.duration_hr >= payload.period_days * 24) {
    errors.duration_hr = 'Transit duration must be shorter than the orbital period.';
  }
  return { payload, errors };
}

const range = (value, limit) => Number.isFinite(value) && value >= 0 && value <= limit;
const text = (value) => typeof value === 'string' && value.trim().length > 0;

export function validateResult(mode, output) {
  if (mode === 'priority') {
    if (text(output?.method) && text(output.interpretation) && priorities.includes(output.priority) &&
        range(output.score, 100) && range(output.evidence_coverage, 1) &&
        Object.keys(componentLabels).every((key) => output.components?.[key] === null || range(output.components?.[key], 100))) {
      const { method, score, priority, evidence_coverage, components, interpretation } = output;
      return { method, score, priority, evidence_coverage, interpretation,
        components: Object.fromEntries(Object.keys(componentLabels).map((key) => [key, components[key]])) };
    }
  } else if ((['planet-like transit', 'likely false positive'].includes(output?.classification) ||
    (mode === 'image' && output?.classification === 'inconclusive' && text(output.review_reason))) &&
      Number.isFinite(output.decision_score) && output.score_type === 'uncalibrated decision margin' && text(output.model)) {
    const { classification, decision_score, score_type, model } = output;
    return { classification, decision_score, score_type, model, ...(classification === 'inconclusive' && { review_reason: output.review_reason }) };
  }
  throw new Error('The scientific service returned an unexpected result. Please try again.');
}

export function evaluationRow(value) {
  if (!Number.isSafeInteger(value?.n) || value.n <= 0) return null;
  const matrix = value.confusion_matrix;
  const validMatrix = Array.isArray(matrix) && matrix.length === 2 && matrix.every((row) =>
    Array.isArray(row) && row.length === 2 && row.every((count) => Number.isSafeInteger(count) && count >= 0)) &&
    matrix.flat().reduce((sum, count) => sum + count, 0) === value.n;
  const [[tn, fp], [fn, tp]] = validMatrix ? matrix : [[0, 0], [0, 0]];
  const metric = (key) => range(value[key], 1) ? value[key] : null;
  const precision = metric('precision');
  const recall = metric('recall');
  return { n: value.n, accuracy: metric('accuracy'), balanced: metric('balanced_accuracy'), precision, recall,
    f1: precision !== null && recall !== null ? (precision + recall ? 2 * precision * recall / (precision + recall) : 0) : null,
    fpr: tn + fp ? fp / (tn + fp) : null, fnr: fn + tp ? fn / (fn + tp) : null,
    matrix: validMatrix ? matrix : null };
}
