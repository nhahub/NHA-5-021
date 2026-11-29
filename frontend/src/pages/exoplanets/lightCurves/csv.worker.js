import { parseCsv } from './csv.js';

self.onmessage = ({ data }) => {
  try {
    self.postMessage({ result: parseCsv(data) });
  } catch (error) {
    self.postMessage({ error: error.message });
  }
};
