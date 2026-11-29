export const imageWidth = 96;
export const imageHeight = 64;
export const imageBytes = 1_000_000; // Base64 JSON stays below the service's 1,500,000-byte limit.
const pngMagic = [137, 80, 78, 71, 13, 10, 26, 10];

export function validatePngHeader(bytes) {
  if (bytes.length < 33 || !pngMagic.every((value, index) => value === bytes[index])) {
    throw new Error('Select a valid PNG image.');
  }
  const header = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (header.getUint32(8) !== 13 || header.getUint32(12) !== 0x49484452) throw new Error('The PNG header is invalid.');
  if (header.getUint32(16) !== imageWidth || header.getUint32(20) !== imageHeight) {
    throw new Error('The PNG must be exactly 96 × 64 pixels.');
  }
  if (bytes[24] !== 8 || bytes[25] !== 0) throw new Error('Use an 8-bit grayscale PNG without an alpha channel.');
  for (let index = 8; index + 12 <= bytes.length;) {
    const length = header.getUint32(index);
    if (index + length + 12 > bytes.length) break;
    if (header.getUint32(index + 4) === 0x6163544c) throw new Error('Animated PNGs are unsupported.');
    index += length + 12;
  }
}

export function encodeImage(bytes) {
  const chunks = [];
  for (let index = 0; index < bytes.length; index += 16384) {
    chunks.push(String.fromCharCode(...bytes.subarray(index, index + 16384)));
  }
  return btoa(chunks.join(''));
}

export async function inspectImage(blob, name, decode = createImageBitmap) {
  if (!/\.png$/i.test(name) || (blob.type && blob.type !== 'image/png')) throw new Error('Select a PNG file.');
  if (!blob.size || blob.size > imageBytes) throw new Error('Select a nonempty PNG of at most 1,000,000 bytes.');
  const bytes = new Uint8Array(await blob.arrayBuffer());
  validatePngHeader(bytes);
  const bitmap = await decode(blob).catch(() => { throw new Error('The PNG could not be decoded.'); });
  try {
    if (bitmap.width !== imageWidth || bitmap.height !== imageHeight) throw new Error('Decoded dimensions do not match 96 × 64.');
    const canvas = document.createElement('canvas');
    canvas.width = imageWidth;
    canvas.height = imageHeight;
    const context = canvas.getContext('2d', { willReadFrequently: true });
    if (!context) throw new Error('This browser could not inspect the PNG pixels.');
    context.drawImage(bitmap, 0, 0);
    const { data } = context.getImageData(0, 0, imageWidth, imageHeight);
    for (let index = 0; index < data.length; index += 4) {
      if (data[index] !== data[index + 1] || data[index] !== data[index + 2] || data[index + 3] !== 255) {
        throw new Error('The decoded image must be opaque grayscale.');
      }
    }
  } finally {
    bitmap.close();
  }
  return { image: encodeImage(bytes), name, bytes: bytes.length, width: imageWidth, height: imageHeight, format: '8-bit opaque grayscale PNG' };
}
