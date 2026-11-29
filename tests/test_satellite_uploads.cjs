const assert = require('node:assert/strict');
const { File } = require('node:buffer');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const pageScript = readFileSync(path.resolve(__dirname, '../AI/static/satellite.js'), 'utf8');

class Element {
  constructor() {
    this.events = new Map();
    this.classList = new Set();
    this.classList.remove = this.classList.delete;
    this.attributes = new Set();
    this.files = [];
    this.value = '';
    this.complete = true;
    this.naturalWidth = 64;
    this.naturalHeight = 32;
  }

  addEventListener(name, handler) { this.events.set(name, handler); }
  dispatch(name, event) { return this.events.get(name)(event); }
  toggleAttribute(name, enabled) { enabled ? this.attributes.add(name) : this.attributes.delete(name); }
  removeAttribute(name) { this.attributes.delete(name); }
  setAttribute(name) { this.attributes.add(name); }
  append() {}
  replaceChildren() {}
}

function loadPage(prediction = null, catalog = []) {
  const elements = new Map();
  const document = new Element();
  document.createElement = () => { const item = new Element(); item.style = {}; return item; };
  document.querySelector = selector => {
    if (!elements.has(selector)) elements.set(selector, new Element());
    return elements.get(selector);
  };
  const get = document.querySelector;
  const form = get('#satellite-form');
  form.elements = Object.fromEntries(['before', 'after', 'before_date', 'after_date', 'valid_mask']
    .map(name => [name, new Element()]));
  const requests = [];
  const fetch = async (url, request) => {
    if (url === '/api/health') return { ok: true, json: async () => ({
      satellite_models: catalog, satellite_default_model: catalog[0]?.id,
    }) };
    requests.push([url, Array.from(request.body.entries())]);
    if (prediction) return { ok: true, json: async () => prediction };
    return { ok: false, status: 400, json: async () => ({ error: 'End of form wiring check' }) };
  };
  vm.runInNewContext(pageScript, { document, fetch, URL, FormData });
  return { form, get, requests };
}

function fileDrag(...files) {
  return {
    dataTransfer: { types: ['Files'], files, dropEffect: '' },
    defaultPrevented: false,
    preventDefault() { this.defaultPrevented = true; },
  };
}

test('drop and browse populate the earlier and later multipart fields', async () => {
  const { form, get, requests } = loadPage();
  const earlier = new File(['earlier'], 'earlier.png', { type: 'image/png' });
  const later = new File(['later'], 'later.jpg', { type: 'image/jpeg' });
  const beforeZone = get('[data-drop-role="before"]');
  const drop = fileDrag(earlier);
  beforeZone.dispatch('dragenter', drop);
  beforeZone.dispatch('dragover', drop);
  assert(beforeZone.classList.has('is-dragging'));
  assert.equal(drop.dataTransfer.dropEffect, 'copy');
  beforeZone.dispatch('drop', drop);
  assert(drop.defaultPrevented);
  assert(!beforeZone.classList.has('is-dragging'));
  assert.equal(get('#before-file-name').textContent, 'Selected: earlier.png');
  form.elements.after.files = [later];
  form.elements.after.dispatch('change');
  form.elements.before_date.value = '2016-06-13';
  form.elements.after_date.value = '2025-12-18';
  await form.dispatch('submit', fileDrag());
  assert.equal(requests[0][0], '/api/v1/images/predict-change?previews=1');
  assert.deepEqual(requests[0][1].map(([key, file]) => [key, file.name]),
    [['before', 'earlier.png'], ['after', 'later.jpg']]);
});

test('static page sends the selected model with the original pair', async () => {
  const catalog = [{ id: 'first', label: 'First' }, { id: 'second', label: 'Second' }];
  const { form, get, requests } = loadPage(null, catalog);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(get('#satellite-model').value, 'first');
  get('#satellite-model').value = 'second';
  get('#satellite-model').dispatch('change');
  get('[data-drop-role="before"]').dispatch('drop', fileDrag(new File(['A'], 'a.png')));
  get('[data-drop-role="after"]').dispatch('drop', fileDrag(new File(['B'], 'b.png')));
  await form.dispatch('submit', fileDrag());
  assert.equal(requests[0][0], '/api/v1/images/predict-change?previews=1&model=second');
});

test('mixed formats and different sizes use the server previews and geometry', async () => {
  const { form, get, requests } = loadPage({
    input_geometry: { before_dimensions: [605, 680], after_dimensions: [598, 665], comparison_dimensions: [598, 665],
      earlier_resized: true, aspect_ratio_adjusted: true },
    input_formats: { before: { format: 'HEIF' }, after: { format: 'TIFF' } },
    previews: { before: 'data:image/jpeg;base64,a', after: 'data:image/jpeg;base64,b' },
    overlay_png: 'data:image/png;base64,c', description: [], valid_pixels: 500,
    changes: { vegetation_gain: { percent: 0 }, vegetation_loss: { percent: 0 }, water_gain: { percent: 0 }, water_loss: { percent: 0 } },
  });
  get('[data-drop-role="before"]').dispatch('drop', fileDrag(new File(['pixels'], 'scene.heic')));
  get('[data-drop-role="after"]').dispatch('drop', fileDrag(new File(['pixels'], 'scene.tiff')));
  await form.dispatch('submit', fileDrag());
  assert.equal(requests.length, 1);
  assert.match(get('#satellite-input-note').textContent, /605 × 680 to 598 × 665 px/);
  assert.match(get('#satellite-input-note').textContent, /aspect ratios differed/);
  assert.equal(get('#before-preview').src, 'data:image/jpeg;base64,a');
  assert.equal(get('#after-preview').src, 'data:image/jpeg;base64,b');
});
