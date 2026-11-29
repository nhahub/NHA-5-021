const form = document.querySelector('#satellite-form');
const inputs = document.querySelector('#satellite-inputs');
const statusMessage = document.querySelector('#satellite-status');
const result = document.querySelector('#satellite-result');
const overlay = document.querySelector('#satellite-overlay');
const exampleCredit = document.querySelector('#sample-credit');
const opacity = document.querySelector('#overlay-opacity');
const modelSelect = document.querySelector('#satellite-model');
const fields = form.elements;
const roles = ['before', 'after'];
const example = {
  before: { url: '/examples/satellite-2018.jpg', date: '2018-04-01' },
  after: { url: '/examples/satellite-2019.jpg', date: '2019-04-01' },
};
const legend = [
  ['vegetation_gain', 'Vegetation gain', '#3bd46d'],
  ['vegetation_loss', 'Vegetation loss', '#ef9c42'],
  ['water_gain', 'Water gain', '#28b8ff'],
  ['water_loss', 'Water loss', '#cc66ff'],
];
const objectUrls = {};
const selectedFiles = { before: null, after: null };
let sourceDimensions = {};
let sampleSelected = false;

async function loadModelChoices() {
  try {
    const response = await fetch('/api/health');
    if (!response.ok) return;
    const health = await response.json();
    if (!health.satellite_models?.length) return;
    const options = health.satellite_models.map(model => {
      const option = document.createElement('option');
      option.value = model.id;
      option.textContent = model.label + (model.id === health.satellite_default_model ? ' (recommended)' : '');
      return option;
    });
    modelSelect.replaceChildren(...options);
    modelSelect.value = health.satellite_default_model;
    document.querySelector('#satellite-model-field').hidden = false;
  } catch {
    // An older or temporarily unreachable health endpoint can still serve the default comparison.
  }
}

loadModelChoices();
modelSelect.addEventListener('change', clearResult);

function setStatus(message, isError = false) {
  statusMessage.textContent = message;
  statusMessage.toggleAttribute('data-error', isError);
}

function clearResult() {
  overlay.hidden = true;
  overlay.removeAttribute('src');
  result.hidden = true;
  document.querySelector('#satellite-benchmark').textContent =
    'Use the overlay to guide inspection. Clouds, shadows and misalignment can resemble change.';
}

function updateDates() {
  for (const role of roles) {
    const label = role === 'before' ? 'Earlier image' : 'Later image';
    const date = fields[`${role}_date`].value;
    const preview = document.querySelector(`#${role}-preview`);
    const size = sourceDimensions[role] ?? (preview.complete && preview.naturalWidth ? [preview.naturalWidth, preview.naturalHeight] : null);
    const dimensions = size ? `${size.join(' × ')} px` : '';
    document.querySelector(`#${role}-caption`).textContent = [label, date, dimensions].filter(Boolean).join(' · ');
  }
}

function updatePreviews() {
  sourceDimensions = {};
  for (const role of roles) {
    if (objectUrls[role]) URL.revokeObjectURL(objectUrls[role]);
    const file = selectedFiles[role];
    objectUrls[role] = !sampleSelected && file ? URL.createObjectURL(file) : '';
    const url = sampleSelected ? example[role].url : objectUrls[role];
    const img = document.querySelector(`#${role}-preview`);
    if (url) img.src = url;
    else img.removeAttribute('src');
    img.hidden = !url;
    const empty = document.querySelector(`#${role}-empty`);
    empty.textContent = role === 'before' ? 'Choose an earlier image' : 'Choose a later image';
    empty.hidden = Boolean(url);
    const fileName = document.querySelector(`#${role}-file-name`);
    fileName.textContent = file ? `Selected: ${file.name}` : '';
    fileName.hidden = !file;
  }
  updateDates();
}

document.querySelector('#satellite-example').addEventListener('click', () => {
  sampleSelected = true;
  for (const role of roles) {
    selectedFiles[role] = null;
    fields[role].value = '';
    fields[`${role}_date`].value = example[role].date;
  }
  fields.valid_mask.value = '';
  exampleCredit.hidden = false;
  clearResult();
  updatePreviews();
  setStatus('Example loaded. Select Compare images to run the model.');
});

function restoreFileMode() {
  if (sampleSelected) {
    for (const role of roles) fields[`${role}_date`].value = '';
    fields.valid_mask.value = '';
  }
  sampleSelected = false;
  exampleCredit.hidden = true;
}

function selectFile(role, file) {
  restoreFileMode();
  const label = role === 'before' ? 'Earlier image' : 'Later image';
  selectedFiles[role] = file;
  clearResult();
  updatePreviews();
  if (!file) setStatus(`${label} cleared. Choose an image or drop one into its box.`);
  else setStatus(`${label} selected: ${file.name}.`);
}

function isFileDrag(event) {
  return Array.from(event.dataTransfer?.types ?? []).includes('Files');
}

for (const role of roles) {
  const zone = document.querySelector(`[data-drop-role="${role}"]`);
  let dragDepth = 0;
  zone.addEventListener('dragenter', event => {
    if (!isFileDrag(event)) return;
    event.preventDefault();
    if (!inputs.disabled) {
      dragDepth += 1;
      zone.classList.add('is-dragging');
    }
  });
  zone.addEventListener('dragover', event => {
    if (!isFileDrag(event)) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = inputs.disabled ? 'none' : 'copy';
  });
  zone.addEventListener('dragleave', () => {
    dragDepth = Math.max(0, dragDepth - 1);
    if (!dragDepth) zone.classList.remove('is-dragging');
  });
  zone.addEventListener('drop', event => {
    if (!isFileDrag(event)) return;
    event.preventDefault();
    dragDepth = 0;
    zone.classList.remove('is-dragging');
    if (inputs.disabled) return;
    const files = event.dataTransfer.files;
    if (files.length !== 1) {
      setStatus('Drop one image at a time into its earlier or later box.', true);
      return;
    }
    fields[role].value = '';
    selectFile(role, files[0]);
  });
  fields[role].addEventListener('change', () => selectFile(role, fields[role].files[0] ?? null));
  fields[`${role}_date`].addEventListener('input', updateDates);
  const preview = document.querySelector(`#${role}-preview`);
  preview.addEventListener('load', updateDates);
  preview.addEventListener('error', () => {
    if (preview.getAttribute('src')) {
      preview.hidden = true;
      const empty = document.querySelector(`#${role}-empty`);
      empty.textContent = 'The preview will appear after comparison.';
      empty.hidden = false;
    }
    updateDates();
  });
}

// Dropping a file outside a target should not navigate the browser away.
for (const name of ['dragover', 'drop']) {
  document.addEventListener(name, event => {
    if (isFileDrag(event)) event.preventDefault();
  });
}

fields.valid_mask.addEventListener('change', clearResult);
opacity.addEventListener('input', () => {
  overlay.style.opacity = Number(opacity.value) / 100;
});

function renderPrediction(data) {
  const geometry = data.input_geometry;
  sourceDimensions = { before: geometry.before_dimensions, after: geometry.after_dimensions };
  for (const role of roles) {
    const preview = document.querySelector(`#${role}-preview`);
    preview.src = data.previews[role];
    preview.hidden = false;
    document.querySelector(`#${role}-empty`).hidden = true;
  }
  updateDates();
  const inputNotes = [];
  if (geometry.earlier_resized) {
    inputNotes.push(`Earlier image resized from ${geometry.before_dimensions.join(' × ')} to ${geometry.comparison_dimensions.join(' × ')} px.`);
    if (geometry.aspect_ratio_adjusted) inputNotes.push('The aspect ratios differed, so the earlier image was stretched to fit.');
    inputNotes.push('Check that landmarks line up before interpreting the overlay.');
  }
  if (roles.some(role => data.input_formats[role].still_selected)) {
    inputNotes.push('For multi-frame images, the comparison uses one still image.');
  }
  if (roles.some(role => data.input_formats[role].grayscale)) {
    inputNotes.push('A grayscale image has no color information, so vegetation and water estimates are less reliable.');
  }
  const note = document.querySelector('#satellite-input-note');
  note.textContent = inputNotes.join(' ');
  note.hidden = !inputNotes.length;
  overlay.src = data.overlay_png;
  overlay.hidden = false;
  const summary = data.description.map(sentence => {
    const item = document.createElement('li');
    item.textContent = sentence;
    return item;
  });
  document.querySelector('#satellite-summary').replaceChildren(...summary);
  const categories = legend.map(([key, label, color]) => {
    const item = document.createElement('li');
    const swatch = document.createElement('span');
    swatch.className = 'swatch';
    swatch.style.backgroundColor = color;
    swatch.setAttribute('aria-hidden', 'true');
    item.append(swatch, `${label} · ${data.changes[key].percent.toFixed(2)}%`);
    return item;
  });
  document.querySelector('#satellite-legend').replaceChildren(...categories);
  const maskInfo = data.quality_mask_applied ? 'A quality mask was applied.' : 'No cloud or shadow mask was supplied.';
  document.querySelector('#satellite-coverage').textContent =
    `Percentages use ${data.valid_pixels.toLocaleString()} comparable cells. Gray marks excluded coverage. ${maskInfo}`;
  if (Number.isFinite(data.benchmark?.water_precision)) {
    const score = data.benchmark;
    document.querySelector('#satellite-benchmark').textContent =
      `On ${score.test_pairs} benchmark pairs, ${(100 * score.water_precision).toFixed(1)}% of this model's water-change flags matched a labeled change in the same direction. It found ${(100 * score.water_recall).toFixed(1)}% of labeled water changes. Clouds, shadows and misalignment can resemble change.`;
  }
  result.hidden = false;
}

async function sampleFile(role) {
  const response = await fetch(example[role].url);
  if (!response.ok) throw new Error('The example image is unavailable.');
  return response.blob();
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  clearResult();
  const earlier = fields.before_date.value;
  const later = fields.after_date.value;
  if (earlier && later && earlier >= later) {
    setStatus('Enter a later date after the earlier date.', true);
    return;
  }

  inputs.disabled = true;
  setStatus('Comparing images…');
  try {
    const [before, after] = sampleSelected
      ? await Promise.all(roles.map(sampleFile))
      : roles.map(role => selectedFiles[role]);
    if (!before || !after) throw new Error('Choose both an earlier and a later image.');
    const mask = fields.valid_mask.files[0];
    if (before.size + after.size + (mask?.size ?? 0) >= 16 * 1024 * 1024) {
      throw new Error('Use smaller files so the full upload fits within 16 MiB.');
    }
    const body = new FormData();
    body.append('before', before, before.name || 'earlier.jpg');
    body.append('after', after, after.name || 'later.jpg');
    if (mask) body.append('valid_mask', mask);
    const model = modelSelect.value;
    const suffix = model ? '&model=' + encodeURIComponent(model) : '';
    const response = await fetch('/api/v1/images/predict-change?previews=1' + suffix, { method: 'POST', body });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || `Comparison unavailable (HTTP ${response.status}).`);
    if (model && data.model_id !== model) throw new Error('The service returned a different satellite model.');
    renderPrediction(data);
    setStatus('Comparison complete. The estimated changes are overlaid on the later image.');
  } catch (error) {
    setStatus(error.message, true);
  } finally {
    inputs.disabled = false;
  }
});
