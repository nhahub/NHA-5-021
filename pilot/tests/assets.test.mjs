import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { copyExamples, examples } from '../prepare-assets.mjs';

test('the gallery and classification examples use the original image bytes', async () => {
  const output = await mkdtemp(join(tmpdir(), 'nvip-assets-'));
  const source = fileURLToPath(new URL('../../AI/static/examples/', import.meta.url));
  try {
    await copyExamples(source, output);
    for (const name of examples) {
      assert.deepEqual(await readFile(join(output, 'examples', name)), await readFile(join(source, name)));
    }
  } finally {
    await rm(output, { recursive: true });
  }
});
