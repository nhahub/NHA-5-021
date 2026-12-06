import { maxRows, parseCsv } from './csv.js';
import { parseParquet } from '../../../utils/parquetReader.js';

self.onmessage = async ({ data }) => {
  try {
    if (data && typeof data === 'object' && data.format === 'parquet') {
      const { headers, rows } = await parseParquet(data.buffer, { maxRows, minColumns: 2 });
      self.postMessage({ result: { columns: headers, rows, format: 'parquet' } });
    } else {
      const text = typeof data === 'string' ? data : data?.text;
      self.postMessage({ result: { ...parseCsv(text), format: 'csv' } });
    }
  } catch (error) {
    self.postMessage({ error: error instanceof Error ? error.message : 'Light curve file could not be parsed.' });
  }
};
