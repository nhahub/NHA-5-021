import { Link, useResolvedPath } from 'react-router-dom';
import { Lock } from 'lucide-react';
import { useAccess } from './context.js';
import { permissionForPath } from './policy.js';

export function LockMark() {
  return <Lock className="access-lock" size={15} aria-hidden="true" />;
}

export default function AccessLink({ as: Component = Link, to, children, onClick, ...props }) {
  const access = useAccess();
  const { pathname } = useResolvedPath(to);
  const permission = permissionForPath(pathname);
  const locked = access?.isLocked(permission);
  const lock = locked ? <LockMark /> : null;
  const description = props['aria-describedby'];

  function follow(event) {
    if (locked && !event.defaultPrevented && event.button === 0 &&
      !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey && (!props.target || props.target === '_self')) {
      event.preventDefault();
      event.currentTarget.focus({ preventScroll: true });
      access.showRestriction(permission);
      return;
    }
    onClick?.(event);
  }

  return <Component {...props} to={to} onClick={follow} data-researcher-locked={locked || undefined}
    aria-haspopup={locked ? 'dialog' : props['aria-haspopup']}
    aria-describedby={locked ? [description, 'researcher-only-hint'].filter(Boolean).join(' ') : description}>
    {typeof children === 'function' ? children(lock) : <>{children}{lock}</>}
  </Component>;
}
