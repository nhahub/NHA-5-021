export const transitFields = [
  { key: 'period_days', label: 'Orbital period', unit: 'days', digits: 6, detail: 'Time for one orbit around the host star.' },
  { key: 'duration_hr', label: 'Transit duration', unit: 'hours', digits: 4, detail: 'How long the measured dip in starlight lasts.' },
  { key: 'depth_ppm', label: 'Transit depth', unit: 'ppm', digits: 3, detail: 'Fractional decrease in starlight, in parts per million.' },
];

export const propertyFields = [
  { key: 'planet_radius', label: 'Planetary radius', unit: 'Earth radii', digits: 4, detail: 'Estimated radius relative to the radius of Earth.' },
  { key: 'insolation', label: 'Insolation', unit: '× Earth flux', digits: 4, detail: 'Incident radiation relative to what Earth receives.' },
  { key: 'magnitude', label: 'Host magnitude', unit: 'mission-native', digits: 4, detail: 'Brightness measured in the source mission’s passband.' },
];

export function formatMeasurement(value, digits = 2) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return null;
  if (value !== 0 && Math.abs(value) < 10 ** -digits) return value.toExponential(2);
  return new Intl.NumberFormat('en-US', { maximumFractionDigits: digits }).format(value);
}
