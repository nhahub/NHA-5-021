import { propertyFields, transitFields } from '../science.js';

const depth = transitFields.find(({ key }) => key === 'depth_ppm');
export const fieldsByMode = {
  tabular: transitFields,
  priority: [...propertyFields.slice(0, 2), depth, propertyFields[2]],
};

export const componentLabels = {
  small_radius: 'Small radius', moderate_irradiation: 'Moderate irradiation',
  transit_depth: 'Transit depth', host_brightness: 'Host brightness',
};

export const classifierLimits = 'These models were evaluated on held-out records. A prediction does not confirm a planet or invalidate a catalog disposition. The decision margin is uncalibrated and does not measure probability.';
export const imageLimits = 'Rendering position affects predictions. In nvip-exoplanet-demo-v1, the TESS visual test set had two positives and no negatives, so it cannot show how well the model distinguishes TESS false positives.';
export const priorityLimits = 'This deterministic follow-up rubric uses available measurements. Its weights are unvalidated against follow-up outcomes. Evidence coverage measures available rubric inputs. The score does not estimate habitability, discovery probability, or evidence of life.';

export const endpoints = { tabular: '/classify/tabular', image: '/classify/image', priority: '/priority' };

export function fieldValues(mode, record) {
  return Object.fromEntries([['mission', record?.mission ?? ''],
    ...fieldsByMode[mode].map(({ key }) => [key, Number.isFinite(record?.[key]) ? String(record[key]) : ''])]);
}

export function inputOrigin(values, baseline, record) {
  if (!record) return 'manual';
  return Object.keys(baseline).every((key) => values[key] === baseline[key]) ? 'catalog-derived' : 'catalog-modified';
}

export function referenceComparison(referenceLabel, classification) {
  if (classification === 'inconclusive') return 'Insufficient evidence for a reference comparison';
  if (referenceLabel !== 'planet' && referenceLabel !== 'not_planet') return null;
  const agrees = (referenceLabel === 'planet' && classification === 'planet-like transit') ||
    (referenceLabel === 'not_planet' && classification === 'likely false positive');
  return agrees ? 'Agrees with reference label' : 'Disagrees with reference label';
}

export function analysisExport({ mode, input, origin, candidate, result, timestamp }) {
  return {
    analysis: mode, analyzed_at: timestamp, input_origin: origin, submitted_input: input,
    units: Object.fromEntries((fieldsByMode[mode] ?? []).map(({ key, unit }) => [key, unit])),
    ...(candidate && { candidate_context: candidate }),
    result, limitations: mode === 'priority' ? [priorityLimits] : [classifierLimits, ...(mode === 'image' ? [imageLimits] : [])],
  };
}
