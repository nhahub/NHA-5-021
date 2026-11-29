const sourceKinds = ['reference', 'publication'];

// A backend may explicitly designate an opaque public ID for cross-workspace navigation.
export function readSourceContext(params) {
  const kinds = params.getAll('sourceKind');
  const ids = params.getAll('sourceId');
  if (kinds.length !== 1 || ids.length !== 1 || !sourceKinds.includes(kinds[0]) ||
    !/^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/.test(ids[0])) return null;

  return { kind: kinds[0], id: ids[0] };
}

export function safeSourceUrl(value) {
  if (typeof value !== 'string') return null;
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && !url.username && !url.password ? url.href : null;
  } catch {
    return null;
  }
}
