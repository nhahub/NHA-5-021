export function initials(name) {
  const words = name?.trim().split(/\s+/u).filter(Boolean) ?? [];
  if (!words.length) return '?';
  const parts = words.length === 1 ? words : [words[0], words.at(-1)];
  const segments = typeof Intl.Segmenter === 'function' ? new Intl.Segmenter() : null;
  return parts.map(word => {
    const first = segments ? segments.segment(word)[Symbol.iterator]().next().value.segment : Array.from(word)[0];
    return first.toUpperCase();
  }).join('');
}
