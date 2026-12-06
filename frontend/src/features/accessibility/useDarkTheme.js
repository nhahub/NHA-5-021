import { useSyncExternalStore } from 'react';

const system = window.matchMedia('(prefers-color-scheme: dark)');
const root = document.documentElement;
function saved() {
  try { return localStorage.getItem('nvip.theme'); } catch { return null; }
}
function followSystem() {
  const value = saved();
  root.dataset.theme = ['light','dark'].includes(value) ? value : system.matches ? 'dark' : 'light';
}
system.addEventListener('change', followSystem);
window.addEventListener('storage', followSystem);
function subscribe(callback) {
  const observer = new MutationObserver(callback);
  observer.observe(root, { attributes: true, attributeFilter: ['data-theme'] });
  return () => observer.disconnect();
}
export function useDarkTheme() {
  return useSyncExternalStore(subscribe, () => root.dataset.theme === 'dark');
}
