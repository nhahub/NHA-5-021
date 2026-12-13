import { useDarkTheme } from './useDarkTheme.js';
import { useReducedMotion } from './useReducedMotion.js';
import { Moon, Sun } from 'lucide-react';
import { useAudio } from '../audio/context.js';
import { audioEvents } from '../audio/tones.js';

export default function ThemeToggle() {
  const dark = useDarkTheme();
  const reduced = useReducedMotion();
  const audio = useAudio();
  const root = document.documentElement;
  function switchTheme(event) {
    const next = dark ? 'light' : 'dark';
    void audio?.press?.(audioEvents.themeTransform, next === 'light' ? true : 'to-dark');
    const bounds = event.currentTarget.getBoundingClientRect();
    root.style.setProperty('--theme-x', bounds.x + bounds.width/2 + 'px');
    root.style.setProperty('--theme-y', bounds.y + bounds.height/2 + 'px');
    const change = () => { root.dataset.theme = next; };
    if (reduced || document.querySelector('.orbit-slide')) change();
    else if (document.startViewTransition) document.startViewTransition(change);
    else {
      change();
      document.body.animate([{opacity:.72},{opacity:1}],{duration:280});
    }
    try { localStorage.setItem('nvip.theme',next); } catch { /* Use this session. */ }
  }
  return (
    <button data-own-audio="" type="button" className="theme-toggle" aria-label="Dark theme" aria-pressed={dark} onClick={switchTheme}>
      <span className="theme-sky" aria-hidden="true">
        <span className="theme-night"><Moon size={16} /><i /><i /></span>
        <span className="theme-day"><Sun size={16} /><i /><i /></span>
      </span>
    </button>
  );
}
