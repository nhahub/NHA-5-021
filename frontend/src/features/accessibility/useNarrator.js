import { useSyncExternalStore } from 'react';

// Reuse the existing Ask NVIP setting so returning users retain their choice.
const key = 'nvip.ask.autoread';
const listeners = new Set();
let fallback = false;
function read() {
  try { return (localStorage.getItem(key) ?? String(fallback)) === 'true'; }
  catch { return fallback; }
}
function changed() { listeners.forEach((notify) => notify()); }
function storageChanged(event) {
  if (event.key === key || event.key === null) {
    fallback = false;
    changed();
  }
}
function subscribe(listener) {
  if (!listeners.size) window.addEventListener('storage', storageChanged);
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
    if (!listeners.size) window.removeEventListener('storage', storageChanged);
  };
}
function setEnabled(value) {
  fallback = value;
  try { localStorage.setItem(key, String(value)); } catch { /* Session preference. */ }
  changed();
}
export function useNarrator() {
  return [useSyncExternalStore(subscribe, read), setEnabled];
}
