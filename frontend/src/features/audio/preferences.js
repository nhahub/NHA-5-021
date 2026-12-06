export const storageKey = 'nvip.audio.preferences.v1';
const version = 1;

export const defaultPreferences = Object.freeze({
  enabled: true, ambient: true, effects: true, hoverEffects: true, ambientVolume: 20, effectsVolume: 30, speechVolume: 100,
});

export function validatePreferences(values) {
  return Object.fromEntries(Object.entries(defaultPreferences).map(([key, fallback]) => {
    const value = values?.[key];
    const valid = typeof fallback === 'boolean' ? typeof value === 'boolean' :
      Number.isInteger(value) && value >= 0 && value <= 100;
    return [key, valid ? value : fallback];
  }));
}

export function readPreferences(getStorage = () => globalThis.localStorage) {
  try {
    const stored = JSON.parse(getStorage()?.getItem(storageKey) ?? 'null');
    return stored?.version === version ? validatePreferences(stored.preferences) : defaultPreferences;
  } catch {
    return defaultPreferences;
  }
}

export function writePreferences(values, getStorage = () => globalThis.localStorage) {
  try {
    const storage = getStorage();
    if (!storage) return false;
    storage.setItem(storageKey, JSON.stringify({ version, preferences: validatePreferences(values) }));
    return true;
  } catch {
    return false;
  }
}
