import { motionIsReduced } from '../features/accessibility/useReducedMotion.js';

let cancelScroll;
export function scrollSection(target) {
  cancelScroll?.();
  if (!target) return;
  target.focus({preventScroll:true});
  const header = document.querySelector('.site-header,.auth-header');
  const offset = (header?.getBoundingClientRect().height || 0) + 12;
  const start = window.scrollY;
  const delta = target.getBoundingClientRect().top - offset;
  if (motionIsReduced()) {
    window.scrollTo({ top: start + delta, behavior: 'instant' });
    return;
  }
  const begin = performance.now();
  let frame;
  function stop() {
    cancelAnimationFrame(frame);
    window.removeEventListener('wheel',stop);
    window.removeEventListener('touchstart',stop);
    cancelScroll = null;
  }
  function step(now) {
    if (motionIsReduced()) {
      window.scrollTo({ top: start + delta, behavior: 'instant' });
      stop();
      return;
    }
    const t = Math.min(1,(now-begin)/520);
    window.scrollTo({top:start+delta*(1-(1-t)**3),behavior:'instant'});
    if(t<1) frame=requestAnimationFrame(step); else stop();
  }
  cancelScroll=stop;
  window.addEventListener('wheel',stop,{passive:true});
  window.addEventListener('touchstart',stop,{passive:true});
  frame=requestAnimationFrame(step);
}
