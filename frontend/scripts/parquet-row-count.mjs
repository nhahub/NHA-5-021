import { open } from 'node:fs/promises';

// Read just the schema names and num_rows from the compact Thrift footer.
export async function parquetMetadata(path) {
  const file = await open(path);
  try {
    const { size } = await file.stat();
    if (size < 12) throw new Error('Missing Parquet footer');
    const tail = Buffer.alloc(8);
    await file.read(tail, 0, 8, size - 8);
    const length = tail.readUInt32LE();
    if (tail.toString('ascii', 4) !== 'PAR1' || !length || length > Math.min(size - 12, 8 * 1024 * 1024)) {
      throw new Error('Invalid or oversized Parquet footer');
    }
    const footer = Buffer.alloc(length);
    const { bytesRead } = await file.read(footer, 0, length, size - 8 - length);
    if (bytesRead !== length) throw new Error('Incomplete Parquet footer');
    let offset = 0;

    function byte() { return footer.readUInt8(offset++); }
    function integer() {
      let result = 0n;
      for (let shift = 0n; shift < 70n; shift += 7n) {
        const next = byte();
        result |= BigInt(next & 127) << shift;
        if (next < 128) return result;
      }
      throw new Error('Invalid compact integer');
    }
    function signed() {
      const value = integer();
      return Number((value >> 1n) ^ -(value & 1n));
    }
    function list() {
      const header = byte();
      const count = header >> 4 === 15 ? Number(integer()) : header >> 4;
      if (count > footer.length) throw new Error('Invalid compact list');
      return { count, type: header & 15 };
    }
    function skip(type) {
      if (type === 1 || type === 2) return; // Boolean encoded in field header.
      if (type === 3) offset++;
      else if (type >= 4 && type <= 6) integer();
      else if (type === 8) { const length = Number(integer()); offset += length; }
      else if (type === 9) {
        const { count, type } = list();
        for (let index = 0; index < count; index++) skip(type);
      } else if (type === 12) fields();
      else throw new Error('Unexpected Parquet schema field type ' + type);
    }
    function fields(consume = () => false) {
      let id = 0;
      for (let header = byte(); header; header = byte()) {
        id = (header >> 4) ? id + (header >> 4) : signed();
        const type = header & 15;
        if (!consume(id, type)) skip(type);
      }
    }

    let count = null;
    const fieldsInSchema = [];
    let id = 0;
    for (let header = byte(); header && count === null; header = byte()) {
      id = (header >> 4) ? id + (header >> 4) : signed();
      const type = header & 15;
      if (id === 2 && type === 9) {
        const schema = list();
        if (schema.type !== 12) throw new Error('Invalid Parquet schema');
        for (let index = 0; index < schema.count; index++) {
          let name;
          fields((field, kind) => {
            if (field !== 4 || kind !== 8) return false;
            const length = Number(integer());
            if (length > footer.length - offset) throw new Error('Incomplete Parquet schema name');
            name = footer.toString('utf8', offset, offset + length);
            offset += length;
            return true;
          });
          if (index && name) fieldsInSchema.push(name);
        }
      } else if (id === 3 && type === 6) {
        count = signed();
        break;
      } else skip(type);
    }
    if (!Number.isSafeInteger(count) || count < 0 || !fieldsInSchema.length) throw new Error('Invalid Parquet schema or row count');
    return { count, fields: fieldsInSchema };
  } finally {
    await file.close();
  }
}
