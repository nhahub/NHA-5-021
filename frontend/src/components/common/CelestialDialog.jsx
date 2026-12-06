import { useId, useLayoutEffect, useRef } from 'react';
import { X } from 'lucide-react';
import { useAccessibility } from '../../features/accessibility/context.js';
import AmbientSky from '../../features/ambient/AmbientSky.jsx';
import './roleDetails.css';

export default function CelestialDialog({ open, role, title, description, Icon, eyebrow, children, onDismiss, closeLabel = 'Close role details' }) {
  const titleId = useId();
  const summaryId = useId();
  const panel = useRef(null);
  const opener = useRef(null);
  const closeButton = useRef(null);
  const { preferences } = useAccessibility();

  useLayoutEffect(() => {
    const dialog = panel.current;
    if (open && !dialog.open) {
      opener.current = document.activeElement;
      delete dialog.dataset.departing;
      dialog.showModal();
      closeButton.current?.focus({ preventScroll: true });
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  function outside(event) {
    if (event.target !== panel.current) return;
    const { left, right, top, bottom } = panel.current.getBoundingClientRect();
    if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) onDismiss();
  }

  function keepFocus(event) {
    if (event.key !== 'Tab') return;
    const controls = panel.current.querySelectorAll('button:enabled, a[href]');
    const edge = event.shiftKey ? controls[0] : controls[controls.length - 1];
    if (document.activeElement !== edge) return;
    event.preventDefault();
    (event.shiftKey ? controls[controls.length - 1] : controls[0])?.focus();
  }

  return (
    <dialog ref={panel} className="role-dialog" data-role={role} data-surface="dark-media"
      aria-labelledby={titleId} aria-describedby={summaryId} onKeyDown={keepFocus} onClick={outside}
      onCancel={(event) => { event.preventDefault(); onDismiss(); }}
      onClose={() => {
        opener.current?.focus({ preventScroll: true });
        if (open) onDismiss({ nativeClose: true });
      }}>
      <div className="role-dialog-stage">
        {open && !preferences.high_contrast && <AmbientSky scene={role === 'researcher' ? 'roleResearch' : 'roleExplorer'} />}
        <div className="role-dialog-orbit" aria-hidden="true"><i /><i /><i /></div>
        <button ref={closeButton} type="button" className="role-dialog-close" aria-label={closeLabel} onClick={onDismiss}>
          <X size={20} aria-hidden="true" />
        </button>
        <div className="role-dialog-content">
          <div className="role-dialog-icon"><Icon size={28} aria-hidden="true" /></div>
          {eyebrow && <p className="role-dialog-eyebrow">{eyebrow}</p>}
          <h2 id={titleId}>{title}</h2>
          <p id={summaryId}>{description}</p>
          {children}
        </div>
      </div>
    </dialog>
  );
}
