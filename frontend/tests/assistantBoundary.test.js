import assert from 'node:assert/strict';
import test from 'node:test';
import {
  askResearchQuestion, evidenceIndex, normalizeAssistantReply, questionLength, questionLimit, readAssistantContext, safeSourceUrl,
} from '../src/pages/research/assistant/assistantBoundary.js';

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

const citation = {
  passage_id: 'demo:passage', document_id: 'demo', title: '<h1>Literal title</h1>',
  institution: 'Example institution', locator: 'p. 2', source_url: 'javascript:alert(1)',
  license_url: 'https://example.org/license', required_notice: 'Attribution required.',
  quote: 'This is an exact source sentence.',
};
const answer = { model: 'research-rag-v1', status: 'answered', answer: citation.quote, answer_mode: 'source_excerpt', focus: citation.quote };
const abstention = { model: 'research-rag-v1', status: 'insufficient_evidence', answer: 'Evidence unavailable.', citations: [] };

test('normalizes actual response modes, keeps text and notices, and validates links without inventing evidence', () => {
  const result = normalizeAssistantReply({ ...answer, citations: [citation, {}] });
  assert.deepEqual(result.citations, [{
    passageId: 'demo:passage', documentId: 'demo', title: citation.title, excerpt: citation.quote,
    institution: 'Example institution', locator: 'p. 2', url: null, licenseUrl: citation.license_url, notice: citation.required_notice,
  }]);
  assert.equal(result.missingEvidence, true);
  assert.equal(result.focus, citation.quote);
  assert.deepEqual(normalizeAssistantReply(abstention), abstention);
  assert.throws(() => normalizeAssistantReply({ ...answer, citations: [] }), /no usable supporting evidence/);
  assert.throws(() => normalizeAssistantReply({ ...answer, citations: null }), /invalid response/);
  assert.throws(() => normalizeAssistantReply({ ...abstention, citations: [citation] }), /invalid response/);
});

test('posts only the trimmed question and handles busy, invalid and unavailable responses', async (t) => {
  let next = Response.json(abstention);
  const fetch = t.mock.method(globalThis, 'fetch', async () => next);
  const signal = new AbortController().signal;
  assert.deepEqual(await askResearchQuestion('  A question? ', signal), abstention);
  const [path, options] = fetch.mock.calls[0].arguments;
  assert.equal(path, '/api/research/ask');
  assert.equal(options.method, 'POST');
  assert.equal(options.credentials, 'same-origin');
  assert.equal(options.headers.get('X-NVIP-Request'), '1');
  assert.deepEqual(JSON.parse(options.body), { question: 'A question?' });
  for (const [status, pattern] of [[429, /another research question/i], [400, /rejected/], [503, /unavailable/]]) {
    next = new Response('{}', { status });
    await assert.rejects(askResearchQuestion('Question?', signal), pattern);
  }
  next = new Response('not JSON', { status: 200 });
  await assert.rejects(askResearchQuestion('Question?', signal), /invalid response/);
  await assert.rejects(askResearchQuestion(' ', signal), /between 1 and 2,000/);
  assert.equal(questionLength(' 😀 '), 1);
});

test('distinguishes the client deadline from an intentional cancellation', async (t) => {
  const reason = new DOMException('Deadline reached', 'TimeoutError');
  t.mock.method(AbortSignal, 'timeout', () => AbortSignal.abort(reason));
  t.mock.method(globalThis, 'fetch', async (_, { signal }) => { throw signal.reason; });
  await assert.rejects(askResearchQuestion('A question?', new AbortController().signal), /timed out/);
  const cancelled = new DOMException('Cancelled', 'AbortError');
  await assert.rejects(askResearchQuestion('A question?', AbortSignal.abort(cancelled)), cancelled);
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
  assert.deepEqual([...entries], [['unique', { id: 'unique', title: 'Source', anchor: 'evidence-1' }]]);
});
