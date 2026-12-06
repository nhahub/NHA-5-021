import { useRef } from 'react';
import AccessibilitySettings from './AccessibilitySettings.jsx';

export default function WorkspaceAccessibility() {
  const disclosure = useRef(null);
  const summary = useRef(null);
  return (
    <details className="workspace-accessibility" ref={disclosure} onKeyDown={(event) => {
      if (event.key !== 'Escape' || !disclosure.current.open || event.defaultPrevented) return;
      event.stopPropagation();
      disclosure.current.open = false;
      summary.current.focus();
    }}>
      <summary ref={summary}>Accessibility settings</summary>
      <AccessibilitySettings />
    </details>
  );
}
