import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { domainsSnapshotUrl, generateDomainsSnapshot } from '../scripts/generate-analytics-snapshot.mjs';

const domains = JSON.parse(await readFile(domainsSnapshotUrl, 'utf8'));

test('expanded domains snapshot reproduces deterministically from repository datasets', async () => {
  assert.deepEqual(await generateDomainsSnapshot(domains.generatedOn), domains);
  assert.equal(domains.schemaVersion, 1);
  assert.ok(Buffer.byteLength(JSON.stringify(domains)) < 35_000);
});

test('DONKI space-weather cleaned sample reconciles exact flare counts and provenance', () => {
  const { donki } = domains;
  assert.equal(donki.sampleType, 'historical_cleaned_sample');
  assert.equal(donki.records, 10);
  assert.equal(donki.events.length, 10);
  const classSum = Object.values(donki.classCounts).reduce((a, b) => a + b, 0);
  assert.equal(classSum, donki.records);
  assert.ok(donki.cmeLinkedCount <= donki.records);
  assert.match(donki.source.sha256, /^[a-f0-9]{64}$/);
});

test('NeoWs close-approach cleaned sample keeps approach rows separate from distinct NEO IDs', () => {
  const { neows } = domains;
  assert.equal(neows.sampleType, 'historical_close_approach_sample');
  assert.equal(neows.approachRecords, 34);
  assert.equal(neows.approaches.length, 34);
  assert.ok(neows.distinctNeoIds > 0 && neows.distinctNeoIds <= neows.approachRecords);
  const dateSum = Object.values(neows.approachesByDate).reduce((a, b) => a + b, 0);
  assert.equal(dateSum, neows.approachRecords);
  assert.match(neows.source.sha256, /^[a-f0-9]{64}$/);
});

test('Planets cleaned dataset and research corpus keep distinct counts and SHA-256 checksums', () => {
  const { planets, researchCorpus } = domains;
  assert.equal(planets.records, 6425);
  assert.ok(planets.distinctHosts > 0 && planets.distinctHosts <= planets.records);
  const methodSum = Object.values(planets.discoveryMethods).reduce((a, b) => a + b, 0);
  assert.equal(methodSum, planets.records);
  const localeSum = Object.values(planets.discoveryLocales).reduce((a, b) => a + b, 0);
  assert.equal(localeSum, planets.records);
  assert.equal(researchCorpus.downloadedSources, 23);
  assert.equal(researchCorpus.totalKnowledgeRecords, 711);
  assert.equal(researchCorpus.retrievalEligiblePassages, 567);
  assert.equal(researchCorpus.indexedSearchWindows, 1640);
  for (const src of researchCorpus.sources) assert.match(src.sha256, /^[a-f0-9]{64}$/);
});

