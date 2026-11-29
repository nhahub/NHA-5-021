import Papa from 'papaparse';

export function photometryCsv(points, metadata, settings) {
  const transformed = settings.view !== 'original';
  return Papa.unparse(points.map((point) => ({
    source_record: point.sourceRecord,
    time: point.time,
    flux: point.flux,
    flux_uncertainty: point.uncertainty,
    quality_flag: point.quality,
    time_unit: metadata.timeUnit || 'unspecified',
    time_system: metadata.timeSystem || 'unspecified',
    reference_offset_days: metadata.offset,
    original_flux_unit: metadata.fluxUnit || 'unspecified',
    provenance: 'User-provided CSV',
    representation: settings.view,
    ...(transformed && { plotted_x: point.x, plotted_flux: point.y, plotted_uncertainty: point.error,
      plotted_x_unit: settings.view === 'phase' ? 'cycles' : metadata.timeUnit || 'unspecified',
      plotted_flux_unit: settings.view === 'normalized' ? 'dimensionless' : metadata.fluxUnit || 'unspecified',
      normalization_median: settings.view === 'normalized' ? settings.median : null,
      period: settings.view === 'phase' ? settings.period : null, epoch: settings.view === 'phase' ? settings.epoch : null }),
  })), { escapeFormulae: /^[\s]*[=+\-@]|^[\t\r\n]/ });
}

export function downloadCsv(name, csv) {
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
