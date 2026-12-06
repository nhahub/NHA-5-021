import { useLayoutEffect, useState } from 'react';
import { AccessibilityContext } from './context.js';
import { defaultPreferences, preferenceKey, readPreferences, validatePreferences } from './preferences.js';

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

  useLayoutEffect(() => {
    try {
      window.localStorage.setItem(preferenceKey, JSON.stringify(preferences));
    } catch {
      // The preferences still apply when browser storage is unavailable.
    }
  }, [preferences]);


  return (
    <AccessibilityContext.Provider value={{
      preferences,
      update: (patch) => setPreferences((current) => validatePreferences({ ...current, ...patch })),
      restoreDefaults: () => { setPreferences(defaultPreferences); },
    }}>
      {children}
    </AccessibilityContext.Provider>
  );
}
