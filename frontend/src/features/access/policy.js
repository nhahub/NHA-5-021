export const features = Object.freeze({
  'light-curves': { name: 'Light Curve Lab', description: 'Process stellar photometry and investigate planetary transits.' },
  'image-classification': { name: 'Light Curve Image Classification', description: 'Analyze phase-folded light curve images.' },
  'research-prioritization': { name: 'Research Prioritization', description: 'Evaluate candidate measurements for scientific follow-up.' },
  'researcher-literature': { name: 'Researcher literature mode', description: 'Search published research and inspect cited sources.' },
  'research-workspaces': { name: 'Research Workspaces', description: 'Create or join private scientific workspaces and collaborate with invited colleagues.' },
  analytics: { name: 'Analytics & Insights', description: 'Explore scientific datasets, profile CSV or Parquet data, and build custom dashboards.' },
});

export function permissionForPath(path) {
  const pathname = path.split(/[?#]/, 1)[0].toLowerCase().replace(/\/+$/, '');
  if (pathname === '/analytics' || pathname.startsWith('/analytics/')) return 'analytics';
  if (pathname === '/exoplanets/light-curves') return 'light-curves';
  if (pathname === '/research/workspaces') return 'research-workspaces';
  return null;
}

export function canUse(role, permission) {
  return permission == null || (Object.hasOwn(features, permission) && role === 'researcher');
}

export const analysisPermissions = Object.freeze({
  tabular: null,
  image: 'image-classification',
  priority: 'research-prioritization',
});
