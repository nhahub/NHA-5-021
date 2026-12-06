// Pull each visible group toward the same point in viewport coordinates.
export function accretionExit(layout, disk, duration) {
  const animations = [];
  const bounds = disk.getBoundingClientRect();
  let x = bounds.left + bounds.width / 2;
  let y = bounds.top + bounds.height / 2;
  let portal;
  if (y < 60 || y > innerHeight - 60) {
    // On a phone the observation sits below the form. Bring its horizon into view.
    portal = document.createElement('div');
    portal.className = 'auth-exit-portal';
    portal.setAttribute('aria-hidden', 'true');
    document.body.append(portal);
    x = innerWidth / 2;
    y = innerHeight * .42;
    animations.push(portal.animate([{ opacity: 0, scale: '.5' }, { opacity: 1, scale: '1' }],
      { duration: duration / 2, fill: 'both' }));
  }
  const selector = [
    '.auth-brand', '.sound-nav-actions > *', '.auth-heading > *', '.auth-role-group legend',
    '.role-choice', '.auth-credentials > *', '.auth-availability', '.auth-submit', '.auth-switch',
    '.auth-editorial > *', '.auth-image figcaption', '.auth-orbits', '.ambient-sky',
  ].join(',');
  const pieces = Array.from(layout.querySelectorAll(selector), element => [element, element.getBoundingClientRect()]);
  for (const [element, box] of pieces) {
    if (!box.width || !box.height || box.bottom < 0 || box.top > innerHeight) continue;
    const dx = x - box.left - box.width / 2;
    const dy = y - box.top - box.height / 2;
    animations.push(element.animate([
      { transform: 'none', opacity: 1 },
      { transform: `translate(${dx * .36 - dy * .12}px, ${dy * .36 + dx * .12}px) rotate(9deg) scale(.78)`, opacity: .95, offset: .54 },
      { transform: `translate(${dx}px, ${dy}px) rotate(39deg) scale(.012)`, opacity: 0 },
    ], { duration, easing: 'cubic-bezier(.42,0,.8,.42)', fill: 'forwards' }));
  }
  if (!portal) animations.push(disk.animate([{ scale: '1' }, { scale: '1.13' }], { duration, fill: 'both' }));
  return {
    x, y,
    cancel() {
      animations.forEach(animation => animation.cancel());
      portal?.remove();
    },
  };
}
