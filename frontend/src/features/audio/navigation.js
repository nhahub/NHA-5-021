const routePath = (pathname) => pathname.replace(/\/+$/, '') || '/';

export function createNavigationHandler(playNavigation) {
  const handled = new WeakSet();

  return function onNavigationClick(event) {
    if (event.defaultPrevented || (event.button !== 0 && event.button !== -1 && event.button !== undefined) ||
      event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

    const link = event.currentTarget;
    if (link?.tagName !== 'A' || !link.hasAttribute('href') || link.hasAttribute('download') ||
      link.hasAttribute('disabled') || link.getAttribute('aria-disabled') === 'true' ||
      (link.target && link.target.toLowerCase() !== '_self')) return;

    const location = link.ownerDocument.defaultView?.location;
    if (!location || link.origin !== location.origin || routePath(link.pathname) === routePath(location.pathname)) return;

    const identity = event.nativeEvent ?? event;
    if (handled.has(identity)) return;
    handled.add(identity);
    void playNavigation();
  };
}
