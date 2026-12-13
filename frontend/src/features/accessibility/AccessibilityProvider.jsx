import { useCallback, useLayoutEffect, useMemo, useState } from 'react';
import { AccessibilityContext } from './context.js';
import { defaultPreferences, preferenceKey, readPreferences, validatePreferences } from './preferences.js';

function savePreferences(next) {
  try {
    window.localStorage.setItem(preferenceKey, JSON.stringify(next));
  } catch {
    // The preferences still apply when browser storage is unavailable.
  }
}

export default function AccessibilityProvider({ children }) {
  const [preferences, setPreferences] = useState(() => readPreferences(() => window.localStorage));
  const { high_contrast, reduced_motion, text_scale, chart_palette } = preferences;

  useLayoutEffect(() => {
    const root = document.documentElement;
    root.dataset.highContrast = String(high_contrast);
    root.dataset.reducedMotion = String(reduced_motion);
    root.dataset.textScale = String(text_scale);
    root.dataset.chartPalette = chart_palette;
  }, [high_contrast, reduced_motion, text_scale, chart_palette]);

  const update = useCallback((patch) => {
    setPreferences((current) => {
      const next = validatePreferences({ ...current, ...patch });
      savePreferences(next);
      return next;
    });
  }, []);

  const restoreDefaults = useCallback(() => {
    savePreferences(defaultPreferences);
    setPreferences(defaultPreferences);
  }, []);

  const value = useMemo(
    () => ({ preferences, update, restoreDefaults }),
    [preferences, update, restoreDefaults],
  );

  return (
    <AccessibilityContext.Provider value={value}>
      {children}
    </AccessibilityContext.Provider>
  );
}
