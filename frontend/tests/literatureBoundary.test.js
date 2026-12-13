import assert from 'node:assert/strict';
import test from 'node:test';
import { readSourceContext } from '../src/pages/research/sourceContext.js';
import { bibliographicCitation, investigationPath, literatureModes, normalizeSource } from '../src/pages/research/literature/literatureBoundary.js';

test('both literature modes use their dedicated search endpoints', () => {
  assert.deepEqual(Object.keys(literatureModes), ['reference', 'publication']);
  assert.equal(literatureModes.reference.endpoint, '/research/knowledge');
  assert.equal(literatureModes.publication.endpoint, '/research/papers');
});

test('normalizes optional plain-text metadata without inferring access or accepting unsafe URLs', () => {
  const source = normalizeSource({
    title: ' <b>Fixture</b> ', authors: [' Person ', 3, ''], venue: {}, url: 'javascript:alert(1)',
    approvedPassage: '<img src=x>', doi: 'unverified identifier', openAccess: 'yes',
  });
  assert.equal(source.title, '<b>Fixture</b>');
  assert.deepEqual(source.authors, ['Person']);
  assert.equal(source.approvedPassage, '<img src=x>');
  assert.equal(source.venue, '');
  assert.equal(source.doi, '');
  assert.equal(source.url, null);
  assert.equal(source.openAccess, null);
  assert.equal(normalizeSource({ url: 'https://example.org/doc' }).openAccess, null);
  assert.equal(normalizeSource({ openAccess: false }).openAccess, false);
  assert.equal(normalizeSource({ url: 'https://token@example.org/doc' }).url, null);
});

test('formats a citation only from sufficient bibliographic metadata', () => {
  const metadata = { title: 'Fixture', institution: 'Example Institute', publicationDate: '2022-05-07', doi: '10.1234/fixture' };
  assert.equal(bibliographicCitation(normalizeSource(metadata)), 'Example Institute. (2022). Fixture. DOI 10.1234/fixture');
  for (const field of ['title', 'institution', 'publicationDate', 'doi']) {
    assert.equal(bibliographicCitation(normalizeSource({ ...metadata, [field]: undefined })), '');
  }
  const urlOnly = normalizeSource({ ...metadata, doi: undefined, url: 'https://example.org/source' });
  assert.match(bibliographicCitation(urlOnly), /https:\/\/example\.org\/source$/);
  assert.equal(bibliographicCitation(normalizeSource({ ...metadata, publicationDate: '', updatedDate: '2026' })), '');
});

test('handoff permits only explicitly designated public source identifiers', () => {
  const valid = normalizeSource({ kind: 'publication', id: 'internal', publicContextId: 'Pub-12.A', approvedPassage: 'fixture' });
  assert.equal(investigationPath(valid.context), '/research/assistant?sourceKind=publication&sourceId=Pub-12.A');
  assert.equal(investigationPath(normalizeSource({ kind: 'reference', id: 'internal', documentId: 'private' }).context), null);
  for (const query of [
    'sourceKind=reference', 'sourceKind=unknown&sourceId=A', 'sourceKind=reference&sourceId=%2Fbad',
    'sourceKind=reference&sourceId=A&sourceId=B', 'sourceKind=reference&sourceKind=publication&sourceId=A',
  ]) {
    assert.equal(readSourceContext(new URLSearchParams(query)), null);
  }
});

test('a Crossref notice appears only with a well-formed DOI and a notice type', () => {
  const source = normalizeSource({relation:{notices:[
    {type:'correction', doi:'10.1234/publication'},
    {type:'correction', doi:'invalid link'},
    {doi:'10.1234/missing-type'},
  ]}});
  assert.deepEqual(source.notices,[{type:'correction',doi:'10.1234/publication'}]);
});
