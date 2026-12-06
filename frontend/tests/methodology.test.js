import { readFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
import test from 'node:test';
import { flows, nodes, otherNodes, pipelines, statuses } from '../src/pages/exploration/methodology/systems.js';

test('verified data flows have defined nodes and keep CSV data in the browser boundary', () => {
  const placed = [...flows.flatMap(({ steps }) => steps), ...otherNodes];
  assert.equal(placed.length, new Set(placed).size);
  assert.deepEqual([...placed].sort(), Object.keys(nodes).sort());
  for (const [, status] of Object.values(nodes)) assert.ok(Object.hasOwn(statuses, status));
  assert.deepEqual(flows.find(({ name }) => name === 'Browser-only analytics').steps, ['csv', 'worker', 'builder']);
  assert.ok(otherNodes.includes('knowledge') && otherNodes.includes('research'));
  assert.equal(nodes.azure[1], 'configured');
  assert.equal(nodes.storage[1], 'planned');
});

test('Gold evidence distinguishes light curves from curated imagery and no unsupported serving path appears', async () => {
  const goldStatus = (domain) => pipelines.find(({ name }) => name === domain).stages.find(([stage]) => stage === 'Gold')[1];
  assert.equal(goldStatus('Light curves'), 'planned');
  assert.equal(goldStatus('Earth Observation imagery'), 'repository');
  assert.equal(nodes.research[1], 'conditional');
  const corpus = await readFile(new URL('../../data/AI_Data/processed/knowledge.jsonl', import.meta.url), 'utf8');
  assert.equal(corpus.trim().split(/\r?\n/).length, 711);
});
