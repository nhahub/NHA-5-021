import { useCallback, useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import { useLocation } from 'react-router-dom';
import { AudioState } from './context.js';
import { createAudioEngine } from './engine.js';
import { createNavigationHandler } from './navigation.js';
import { defaultPreferences, readPreferences, validatePreferences, writePreferences } from './preferences.js';
import { soundscapeScope } from './soundscape.js';
import './audio.css';

function AudioRoute({ engine }) {
  const { pathname } = useLocation();
  useEffect(() => { engine.setScope(soundscapeScope(pathname)); }, [engine, pathname]);
  return null;
}

export default function AudioProvider({ children }) {
  const [preferences, setPreferences] = useState(readPreferences);
  const [engine] = useState(() => {
    const instance = createAudioEngine();
    instance.setPreferences(preferences);
    return instance;
  });
  const status = useSyncExternalStore(engine.subscribe, engine.getStatus);
  const playbackState = useSyncExternalStore(engine.subscribePlayback, engine.getPlaybackState);
  const onNavigationClick = useMemo(() => createNavigationHandler(engine.navigate), [engine]);

  useEffect(() => {
    const updateVisibility = () => engine.setVisible(!document.hidden);
    function soundForPress(event) {
      if (!event.isTrusted || event.button !== 0 || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
      const control = event.target.closest?.('button, a[href], summary, [role="button"], input[type="radio"], input[type="checkbox"], input[type="submit"]');
      if (!control || control.matches(':disabled, [aria-disabled="true"]') || control.closest('[data-own-audio]')) return;
      const cue = control.matches('a[href]') ? 'navigation' : 'selection';
      void engine.press(cue);
    }
    updateVisibility();
    document.addEventListener('click', soundForPress, true);
    document.addEventListener('visibilitychange', updateVisibility);
    return () => {
      document.removeEventListener('click', soundForPress, true);
      document.removeEventListener('visibilitychange', updateVisibility);
      engine.dispose();
    };
  }, [engine]);

  const update = useCallback((changes) => {
    const next = validatePreferences({ ...preferences, ...changes });
    engine.setPreferences(next);
    setPreferences(next);
    writePreferences(next);
    if (next.enabled && (changes.enabled === true || changes.effects === true || changes.ambient === true)) {
      void engine.activate();
    }
  }, [engine, preferences]);

  const value = useMemo(() => ({
    preferences,
    status,
    playbackState,
    update,
    restoreDefaults: () => update(defaultPreferences),
    preview: engine.preview,
    play: engine.play,
    onNavigationClick,
    select: engine.select,
    activate: engine.activate,
    startSonification: engine.startSonification,
    stopSonification: engine.stopSonification,
    startNarration: engine.startNarration,
    stopNarration: engine.stopNarration,
  }), [engine, onNavigationClick, playbackState, preferences, status, update]);

  return <AudioState.Provider value={value}><AudioRoute engine={engine} />{children}</AudioState.Provider>;
}
