// SYNTHETIC TEST FIXTURE: execute the real import handler with a failing batch API.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { test } = require('node:test');

const source = fs.readFileSync(path.join(__dirname, '../src/nvip_imagery/ui/viewer.js'), 'utf8');
function section(start, end) {
  const first = source.indexOf(start);
  const last = source.indexOf(end, first + start.length);
  assert.ok(first >= 0 && last > first, 'Application function boundaries exist');
  return source.slice(first, last);
}
const fixture = {
  annotation_id: 'synthetic-import-1', author_id: 'analyst-hassan', image_id: 'synthetic-image',
  target_scope: 'image', geometry_type: 'rectangle', coordinates: [10, 10, 20, 20],
  label: 'SYNTHETIC TEST FIXTURE', category: 'other', version: 1, visibility: 'local',
  created_at_utc: '2026-10-20T00:00:00Z', updated_at_utc: '2026-10-20T00:00:00Z', evidence_links: [],
};

async function runImport(response) {
  const requests = [], alerts = [];
  let finished;
  const completed = new Promise(resolve => { finished = resolve; });
  const context = vm.createContext({
    window: { location: { protocol: 'http:' } },
    state: { annotations: [], currentActorId: 'analyst-hassan' },
    dom: { importFileInput: { value: 'synthetic.json' } },
    alert: message => alerts.push(message),
    saveAnnotationsToStorage() {}, renderAnnotationsList() {}, renderSvgAnnotations() {},
    fetch: async (url, options) => { requests.push({ url, options }); return response; },
    FileReader: class {
      readAsText(file) {
        this.onload({ target: { result: file.text } }).then(finished);
      }
    },
  });
  vm.runInContext('const IMAGE_WIDTH=1200, IMAGE_HEIGHT=900;\n' +
    section('  const VALID_CATEGORIES = new Set(', '  function exportAnnotations()') +
    section('  function handleImportFile(e)', '  function resetSampleAnnotations()') +
    '\nthis.importFile=handleImportFile;', context);
  context.importFile({ target: { files: [{ text: JSON.stringify({ schema_version: 1, annotations: [
    fixture, { ...fixture, annotation_id: 'synthetic-import-2' },
  ] }) }] } });
  await completed;
  return { requests, alerts, context };
}

test('a rejected two-record import makes one batch request and preserves client state', async () => {
  const result = await runImport({ ok: false, status: 409, json: async () => ({ error: 'Conflict' }) });
  assert.equal(result.requests.length, 1);
  assert.equal(result.requests[0].url, '/api/v1/annotations/batch');
  assert.equal(JSON.parse(result.requests[0].options.body).annotations.length, 2);
  assert.equal(result.context.state.annotations.length, 0);
  assert.match(result.alerts[0], /Import failed/);
});

test('a successful import keeps the canonical server version', async () => {
  const result = await runImport({ ok: true, status: 200, json: async () => ({ annotations: [
    { ...fixture, version: 4 },
  ] }) });
  assert.equal(result.context.state.annotations[0].version, 4);
  assert.match(result.alerts[0], /Import successful/);
});
