import { useRef } from 'react';
import { roles } from '../../context/auth.js';
import { motionIsReduced } from '../../features/accessibility/useReducedMotion.js';

export function RoleDetails({ role, description, children, onDismiss }) {
  const dialog = useRef(null);
  const opener = useRef(null);
  function open(event) {
    opener.current = document.activeElement?.matches('input[type=radio]') ? document.activeElement : event.currentTarget;
    const card = opener.current.closest('article,.role-choice');
    const first = card.getBoundingClientRect();
    const panel = dialog.current;
    panel.showModal();
    if (motionIsReduced() || typeof panel.animate !== 'function') return;
    const last = panel.getBoundingClientRect();
    panel.animate([{transformOrigin:'0 0',transform:`translate(${first.x-last.x}px,${first.y-last.y}px) scale(${Math.min(1,first.width/last.width)})`,opacity:.3},{transform:'none',opacity:1}],{duration:280,easing:'ease-out'});
  }
  function closeOutside(event) {
    const panel = dialog.current;
    if (event.target !== panel) return;
    const {left, right, top, bottom} = panel.getBoundingClientRect();
    if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) panel.close();
  }

  function keepFocus(event) {
    if (event.key !== 'Tab') return;
    const controls = dialog.current.querySelectorAll('button:enabled, a[href]');
    const first = controls[0];
    const last = controls[controls.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  return <>
    <button type="button" className="button role-details-trigger" onClick={open} aria-haspopup="dialog">
      Explore {roles[role].label}
    </button>
    <dialog ref={dialog} className="role-dialog" aria-label={roles[role].label}
      onKeyDown={keepFocus} onClick={closeOutside} onClose={() => { opener.current?.focus(); onDismiss?.(); }}>
      <h2>{roles[role].label}</h2>
      <p>{description}</p>
      {children}
      <button type="button" className="button" onClick={() => dialog.current.close()}>Close</button>
    </dialog>
  </>;
}
