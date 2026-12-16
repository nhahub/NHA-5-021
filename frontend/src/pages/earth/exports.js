import { assessedCover, limitations } from './changeApi.js';

export function resultExport({ result, inputs, origin, timestamp }) {
  const { layers, transitions } = assessedCover(result);
  const { model_id, model_sha256, runtime_artifact_sha256, grid_size, valid_pixels, quality_mask_applied,
    changes, net, input_geometry, input_formats } = result;
  return {
    analysis: 'Estimated land-cover change', analyzed_at: timestamp, input_origin: origin, inputs,
    model_id, model_sha256, runtime_artifact_sha256, grid_size, comparable_cells: valid_pixels,
    excluded_cells: grid_size ** 2 - valid_pixels, quality_mask_applied, input_geometry, input_formats,
    units: { net: 'percentage points', changes: 'percent of comparable analysis cells', counts: 'analysis cells' },
    changes: Object.fromEntries(transitions.map(([key]) => [key, { pixels: changes[key].pixels, percent: changes[key].percent }])),
    net: Object.fromEntries(layers.map((key) => [key, {
      percentage_points: net[key].percentage_points, direction: net[key].direction,
    }])),
    ...(result.alignment && { alignment: result.alignment, inconclusive_reason: result.inconclusive_reason }),
    ...(result.structural_change && { visible_difference: result.structural_change }),
    ...(result.urban_vegetation && { urban_vegetation: {
      model_id: result.urban_vegetation.model_id, model_sha256: result.urban_vegetation.model_sha256,
      valid_pixels: result.urban_vegetation.valid_pixels, gain_pixels: result.urban_vegetation.gain_pixels, loss_pixels: result.urban_vegetation.loss_pixels,
    } }),
    ...(result.water_assessment && { water_assessment: result.water_assessment }),
    land_cover_status: 'experimental', limitations,
  };
}

export function resultCsv(result) {
  const { layers, transitions } = assessedCover(result);
  return [
    'metric,value,unit,denominator_cells',
    ...transitions.flatMap(([key]) => [
      `${key},${result.changes[key].percent},percent_of_comparable_cells,${result.valid_pixels}`,
      `${key}_cells,${result.changes[key].pixels},analysis_cells,${result.valid_pixels}`,
    ]),
    ...(layers.length === 1 ? ['water_assessment,inconclusive,status,'] : []),
    ...layers.map((key) => `net_${key},${result.net[key].percentage_points},percentage_points,${result.valid_pixels}`),
    `comparable_cells,${result.valid_pixels},analysis_cells,${result.grid_size ** 2}`,
    `excluded_cells,${result.grid_size ** 2 - result.valid_pixels},analysis_cells,${result.grid_size ** 2}`,
  ].join('\r\n');
}

export function download(name, content, type) {
  const url = type ? URL.createObjectURL(new Blob([content], { type })) : content;
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = name;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  if (type) setTimeout(() => URL.revokeObjectURL(url), 1000);
}
