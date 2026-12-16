import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { useLocation } from 'react-router-dom';
import { AudioState } from './context.js';
import { createAudioEngine } from './engine.js';
import { createNavigationHandler } from './navigation.js';
import { defaultPreferences, readPreferences, validatePreferences, writePreferences } from './preferences.js';
import { soundscapeScope } from './soundscape.js';
import { audioEvents } from './tones.js';
import './audio.css';

function AudioRoute({ engine }) {
  const { pathname } = useLocation();
  useEffect(() => { engine.setScope(soundscapeScope(pathname)); }, [engine, pathname]);
  return null;
}

const actionableControl = 'button, a[href], summary, [role="button"], select, input[type="radio"], input[type="checkbox"], input[type="submit"]';
function interfaceControl(target) {
  const control = target?.closest?.(actionableControl);
  return control && !control.closest(':disabled, [aria-disabled="true"], [inert]') ? control : null;
}

export default function AudioProvider({ children }) {
  const [preferences, setPreferences] = useState(readPreferences);
  const preferencesRef = useRef(preferences);
  const [engine] = useState(() => {
    const instance = createAudioEngine();
    instance.setPreferences(preferences);
    return instance;
  });
  const status = useSyncExternalStore(engine.subscribe, engine.getStatus);
  const playbackState = useSyncExternalStore(engine.subscribePlayback, engine.getPlaybackState);
  const onNavigationClick = useMemo(
    () => createNavigationHandler(() => engine.press(audioEvents.navigation)),
    [engine],
  );

  useEffect(() => {
    const updateVisibility = () => engine.setVisible(!document.hidden);
    const isPrimaryButton = (button) => button === 0 || button === -1 || button === undefined;
    function unlockFromGesture(event) {
      if (!event.isTrusted || event.ctrlKey || event.metaKey || event.altKey) return;
      if (event.type === 'keydown' && event.key !== 'Enter' && event.key !== ' ') return;
      if (event.type === 'pointerdown' && !isPrimaryButton(event.button)) return;
      // On touch screens the initial press can precede browser activation.
      // A release or trusted click gets another chance even on a quick tap.
      if (event.type === 'pointerdown' && event.pointerType !== 'mouse') return;
      if (engine.getStatus() === 'ready' && engine.getPlaybackState() !== 'retry') return;
      if (event.type === 'click' || event.type === 'touchend') void engine.confirmGesture();
      else void engine.activate();
    }
    function soundForPress(event) {
      if (!event.isTrusted || !isPrimaryButton(event.button) || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
      const control = interfaceControl(event.target);
      if (!control || control.closest('[data-own-audio]')) return;
      const cue = control.matches('a[href]') ? 'navigation'
        : control.matches('summary, select, [aria-expanded="false"], [aria-haspopup]') ? 'menu' : 'selection';
      void engine.press(cue);
    }
    function soundForHover(event) {
      if (!event.isTrusted || event.pointerType !== 'mouse' || event.buttons) return;
      const control = interfaceControl(event.target);
      if (control && !control.contains(event.relatedTarget)) engine.hover();
    }
    updateVisibility();
    document.addEventListener('pointerdown', unlockFromGesture, { capture: true, passive: true });
    document.addEventListener('touchend', unlockFromGesture, { capture: true, passive: true });
    document.addEventListener('keydown', unlockFromGesture, true);
    document.addEventListener('click', unlockFromGesture, true);
    document.addEventListener('click', soundForPress, true);
    document.addEventListener('pointerover', soundForHover, { passive: true });
    document.addEventListener('visibilitychange', updateVisibility);
    return () => {
      document.removeEventListener('pointerdown', unlockFromGesture, true);
      document.removeEventListener('touchend', unlockFromGesture, true);
      document.removeEventListener('keydown', unlockFromGesture, true);
      document.removeEventListener('click', unlockFromGesture, true);
      document.removeEventListener('click', soundForPress, true);
      document.removeEventListener('pointerover', soundForHover);
      document.removeEventListener('visibilitychange', updateVisibility);
      engine.dispose();
    };
  }, [engine]);

  const update = useCallback((changes) => {
    const next = validatePreferences({ ...preferencesRef.current, ...changes });
    preferencesRef.current = next;
    engine.setPreferences(next);
    setPreferences(next);
    writePreferences(next);
    if (next.enabled && (
      changes.enabled === true
      || changes.effects === true
      || changes.ambient === true
      || (changes.ambientVolume > 0 && next.ambient)
      || (changes.effectsVolume > 0 && next.effects)
    )) {
      void engine.activate();
    }
  }, [engine]);

  const restoreDefaults = useCallback(() => update(defaultPreferences), [update]);

  const value = useMemo(() => ({
    preferences,
    status,
    playbackState,
    update,
    restoreDefaults,
    preview: engine.preview,
    play: engine.play,
    press: engine.press,
    infall: engine.infall,
    onNavigationClick,
    select: engine.select,
    activate: engine.activate,
    startSonification: engine.startSonification,
    stopSonification: engine.stopSonification,
    startNarration: engine.startNarration,
    stopNarration: engine.stopNarration,
  }), [engine, onNavigationClick, playbackState, preferences, restoreDefaults, status, update]);

  return <AudioState.Provider value={value}><AudioRoute engine={engine} />{children}</AudioState.Provider>;
}
