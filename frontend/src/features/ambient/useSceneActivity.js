import { useEffect } from 'react';
import { useReducedMotion } from '../accessibility/useReducedMotion.js';

export function useSceneActivity(ref, onActivity) {
  const reduced = useReducedMotion();
  useEffect(() => {
    let nearby = false;
    function sync() { onActivity(!reduced && nearby && !document.hidden); }
    const observer = globalThis.IntersectionObserver ? new IntersectionObserver(([entry]) => {
      nearby = entry.isIntersecting;
      sync();
    }) : null;
    if (ref.current) observer?.observe(ref.current);
    document.addEventListener('visibilitychange', sync);
    sync();
    return () => {
      observer?.disconnect();
      document.removeEventListener('visibilitychange', sync);
      onActivity(false);
    };
  }, [ref, onActivity, reduced]);
}
