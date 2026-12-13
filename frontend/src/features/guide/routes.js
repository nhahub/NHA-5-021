import { destinations } from '../../destinations.js';

const toolKeys = {
  compare: ['earth', 'change-detection'], catalog: ['exoplanets', 'catalog'],
  student: ['research', 'student'], papers: ['research', 'literature'], workspace: ['research', 'workspaces'],
  priority: ['exoplanets', 'ai-lab'], assistant: ['research', 'assistant'],
  gallery: ['earth', 'gallery'], lightcurves: ['exoplanets', 'light-curves'],
  analytics: ['analytics', 'scientific'], builder: ['analytics', 'builder'],
};
export function guidePath(key) {
  if (['hub', 'account', 'accessibility', 'methodology'].includes(key)) return '/' + key;
  if (!Object.hasOwn(toolKeys, key)) return null;
  const [section, tool] = toolKeys[key];
  const destination = destinations.find(item => item.key === section);
  return destination?.tools.some(item => item.path === tool) ? destination.path + '/' + tool : null;
}
export function optionsFor(role) {
  return role === 'researcher' ? ['navigate', 'papers', 'research', 'priority'] : ['navigate', 'cards', 'mission'];
}
