import { createWorkerSession } from './workerSession.js';

const run = createWorkerSession();

self.onmessage = async ({ data }) => {
  try {
    self.postMessage({ id: data.id, result: await run(data) });
  } catch (error) {
    self.postMessage({ id: data.id, error: error instanceof Error ? error.message : 'Dataset processing failed. Try the file again.' });
  }
};
