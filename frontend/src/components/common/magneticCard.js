const pending = new WeakMap();

export function magneticCard(event) {
  if (event.pointerType !== 'mouse' || event.currentTarget.matches(':has(input:checked)')) return;
  const el = event.currentTarget;
  const { clientX, clientY } = event;
  const prior = pending.get(el);
  if (prior) cancelAnimationFrame(prior);
  pending.set(el, requestAnimationFrame(() => {
    pending.delete(el);
    const rect = el.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    el.style.setProperty('--pull-x', Math.max(-5, Math.min(5, (clientX - rect.left - rect.width / 2) * .04)) + 'px');
    el.style.setProperty('--pull-y', Math.max(-5, Math.min(5, (clientY - rect.top - rect.height / 2) * .04)) + 'px');
  }));
}
