import assert from 'node:assert/strict';
import test from 'node:test';
import { assistantService, evidenceIndex, questionLimit, readAssistantContext, safeSourceUrl } from '../src/pages/research/assistant/assistantBoundary.js';

const read = (query) => readAssistantContext(new URLSearchParams(query));

test('reads a single explicit draft and a format-checked catalog reference', () => {
  assert.deepEqual(read('question=%20Why%3F%20&id=TOI-123.01&mission=TESS'), {
    draft: 'Why?',
    candidate: { id: 'TOI-123.01', mission: 'TESS' },
  });
  assert.equal(read('question=' + 'x'.repeat(questionLimit)).draft.length, questionLimit);
});

test('ignores ambiguous or invalid context independently of the draft', () => {
  assert.equal(read('question=A&question=B').draft, '');
  assert.equal(read('question=' + 'x'.repeat(questionLimit + 1)).draft, '');
  for (const query of ['id=TOI-1', 'id=%2Ftest&mission=Kepler', 'id=a&id=b&mission=TESS', 'id=a&mission=TESS&mission=Kepler', 'id=a&mission=unknown']) {
    assert.deepEqual(read('question=Draft&' + query), { draft: 'Draft', candidate: null });
  }
});

test('keeps the service disabled until a verified integration exists', () => {
  assert.equal(assistantService.available, false);
  assert.match(assistantService.notice, /unavailable/);
});

test('only permits credential-free HTTPS source URLs', () => {
  assert.equal(safeSourceUrl('https://example.org/source#part'), 'https://example.org/source#part');
  for (const url of ['javascript:alert(1)', 'data:text/html,hello', 'http://example.org', '//example.org', '/local', 'https://a:b@example.org', null]) {
    assert.equal(safeSourceUrl(url), null);
  }
});

test('indexes unique evidence and excludes ambiguous or missing identifiers', () => {
  const entries = evidenceIndex([
    { id: 'duplicated' }, { id: 'unique', title: 'Source' }, { id: 'duplicated' }, { excerpt: 'No ID' }, { id: ' ' },
  ], 'evidence');
  assert.deepEqual([...entries], [['unique', { id: 'unique', title: 'Source', anchor: 'evidence-1', number: 1 }]]);
});
