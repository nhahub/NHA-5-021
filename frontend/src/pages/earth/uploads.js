import { maxFiles, maxSide } from './changeApi.js';

export const sameSize = (a, b) => Boolean(a?.width && b?.width && a.width === b.width && a.height === b.height);
export const swapInputs = (input) => ({ ...input, before: input.after, after: input.before });

export function fileFormat(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (bytes.length >= 33 && view.getUint32(0) === 0x89504e47 && view.getUint32(4) === 0x0d0a1a0a &&
      view.getUint32(8) === 13 && view.getUint32(12) === 0x49484452) {
    for (let offset = 8; offset + 12 <= bytes.length;) {
      const length = view.getUint32(offset);
      if (offset + length + 12 > bytes.length) break;
      if (view.getUint32(offset + 4) === 0x6163544c) throw new Error('Animated PNG files are unsupported.');
      offset += 12 + length;
    }
    if (view.getUint32(16) > maxSide || view.getUint32(20) > maxSide) throw new Error('Images may be at most 4,096 pixels per side.');
    return 'png';
  }
  if (bytes[0] === 255 && bytes[1] === 216 && bytes[2] === 255) return 'jpg';
  if (bytes.length >= 20 && view.getUint32(0) === 0x52494646 && view.getUint32(8) === 0x57454250) {
    if (bytes.length > 20 && view.getUint32(12) === 0x56503858 && (bytes[20] & 2)) throw new Error('Animated WebP files are unsupported.');
    return 'webp';
  }
  throw new Error('Choose a supported JPEG, PNG or WebP file.');
}

export async function inspectFile(blob, role, name = blob.name) {
  if (!blob.size || blob.size > maxFiles) throw new Error('The file is empty or exceeds the upload budget.');
  const bytes = new Uint8Array(await blob.arrayBuffer());
  let format;
  try {
    format = fileFormat(bytes);
  } catch (error) {
    const extension = name?.split('.').pop()?.toLowerCase();
    // The service sniffs and validates these raster formats. Keep their original bytes.
    const serviceFormats = ['tif','tiff','gif','bmp','avif','heic','heif','jp2','j2k','ico','ppm','pgm','pbm','tga','pcx'];
    if (role === 'valid_mask' || !serviceFormats.includes(extension) ||
        error.message !== 'Choose a supported JPEG, PNG or WebP file.') throw error;
    return { blob, format: extension, name, size: blob.size, date: '', serverPreview: true };
  }
  const mask = role === 'valid_mask';
  if (mask && (format !== 'png' || bytes[25] !== 0 || bytes[24] > 8)) throw new Error('The joint quality mask must be a grayscale black-and-white PNG.');
  const image = await createImageBitmap(blob).catch(() => { throw new Error('This image could not be decoded.'); });
  try {
    const { width, height } = image;
    if (!width || !height || Math.max(width, height) > maxSide) throw new Error('Images may be at most 4,096 pixels per side.');
    if (mask) {
      const canvas = document.createElement('canvas');
      canvas.width = width;
      canvas.height = height;
      const context = canvas.getContext('2d', { willReadFrequently: true });
      if (!context) throw new Error('This browser could not inspect the mask pixels.');
      context.drawImage(image, 0, 0);
      const { data } = context.getImageData(0, 0, width, height);
      for (let index = 0; index < data.length; index += 4) {
        if (data[index + 3] !== 255 || (data[index] !== 0 && data[index] !== 255) ||
            data[index] !== data[index + 1] || data[index] !== data[index + 2]) {
          throw new Error('The mask must use opaque black and white pixels only.');
        }
      }
    }
    return { blob, width, height, size: blob.size, format, name, date: '' };
  } finally { image.close(); }
}

export function inputError(input, aligned, example) {
  if (!input.before || !input.after) return 'Select both observations before analyzing.';
  if (!example && !aligned) return 'Confirm that the uploaded observations share the same footprint, orientation and alignment.';
  if ((input.before.date && !/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(input.before.date)) ||
      (input.after.date && !/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(input.after.date))) return 'Enter valid dates.';
  if (input.before.date && input.after.date && input.before.date > input.after.date) return 'The earlier observation date must precede the later date. Correct the order or edit the dates.';
  if (input.valid_mask && !input.before.serverPreview && !input.after.serverPreview && !sameSize(input.valid_mask, input.before) && !sameSize(input.valid_mask, input.after)) {
    return 'The mask dimensions must match either original image.';
  }
  if (Object.values(input).reduce((size, file) => size + (file?.size ?? 0), 0) > maxFiles) {
    return 'The files exceed the combined upload budget of 16 MiB minus 8 KiB for multipart framing.';
  }
  return '';
}

export const revealClip = (position) => `inset(0 ${100 - Math.max(0, Math.min(100, position))}% 0 0)`;
