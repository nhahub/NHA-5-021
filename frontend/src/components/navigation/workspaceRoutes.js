import { matchPath } from 'react-router-dom';
import { destinations } from '../../destinations.js';

export function workspaceForPath(pathname) {
  return destinations.find(({ path }) => matchPath(path + '/*', pathname));
}

export function workspaceTrail(pathname) {
  pathname = pathname.replace(/\/+$/, '') || '/';
  const trail = [{ label: 'Home', path: '/' }, { label: 'Exploration Hub', path: '/hub' }];
  if (pathname === '/account') return [...trail, { label: 'Account and Settings' }];
  if (pathname === '/methodology') return [...trail, { label: 'Behind the Science' }];
  const workspace = workspaceForPath(pathname);
  if (!workspace) return trail;
  trail.push({ label: workspace.name, path: workspace.defaultPath ?? workspace.path });
  const tool = workspace.tools.find(({ path }) => matchPath(`${workspace.path}/${path}`, pathname));
  if (!tool) return trail;
  if (tool.path === 'catalog/:id') trail.push({ label: 'Exoplanet Catalog', path: workspace.path + '/catalog' });
  return [...trail, { label: tool.name }];
}

export function accountReturnTo(location) {
  const pathname = location?.pathname;
  if (typeof pathname !== 'string' || !pathname.startsWith('/') || pathname.startsWith('//')) return '/hub';
  const workspace = workspaceForPath(pathname);
  const validWorkspace = workspace && (matchPath(workspace.path, pathname)
    || workspace.tools.some(tool => matchPath(`${workspace.path}/${tool.path}`, pathname)));
  if (!validWorkspace && !['/', '/hub', '/methodology', '/accessibility'].includes(pathname.replace(/\/$/, '') || '/')) return '/hub';
  return { pathname, search: location.search, hash: location.hash };
}
