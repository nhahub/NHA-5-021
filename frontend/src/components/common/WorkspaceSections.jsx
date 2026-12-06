import { scrollSection } from '../../hooks/scrollSection.js';
import { Link, useLocation } from 'react-router-dom';

export default function WorkspaceSections({ label, sections }) {
  const { pathname, search, state } = useLocation();

  function focusSection(event, target) {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const section = document.getElementById(target);
    scrollSection(section);
  }

  return (
    <nav className="workspace-sections" aria-label={label}>
      <ul>
        {sections.map(([target, name]) => <li key={target}>
          <Link to={{ pathname, search, hash: '#' + target }} state={state} preventScrollReset
            onClick={(event) => focusSection(event, target)}>{name}</Link>
        </li>)}
      </ul>
    </nav>
  );
}
