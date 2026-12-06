import { useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { ChevronDown, ChevronRight } from 'lucide-react';
import { useAudio } from '../../features/audio/context.js';
import { workspaceTrail } from './workspaceRoutes.js';

export function WorkspaceBreadcrumbs() {
  const { pathname } = useLocation();
  const { onNavigationClick } = useAudio();
  const trail = workspaceTrail(pathname);
  return (
    <nav className="workspace-breadcrumbs" aria-label="Breadcrumb" data-own-audio>
      <ol>
        {trail.map(({ label, path }, index) => (
          <li key={label}>
            {index > 0 && <ChevronRight size={14} aria-hidden="true" />}
            {index === trail.length - 1 ? <span aria-current="page">{label}</span>
              : <Link to={path} onClick={onNavigationClick}>{label}</Link>}
          </li>
        ))}
      </ol>
    </nav>
  );
}

export default function WorkspaceNavigation({ workspace }) {
  const location = useLocation();
  const [expandedOn, setExpandedOn] = useState(null);
  const trigger = useRef(null);
  const { onNavigationClick } = useAudio();
  const open = expandedOn === location.key;
  const { Icon } = workspace;
  function closeOnEscape(event) {
    if (event.key !== 'Escape' || !open) return;
    event.preventDefault();
    setExpandedOn(null);
    trigger.current?.focus();
  }
  return (
    <aside className="workspace-sidebar destination-sidebar" aria-label={workspace.name} data-destination={workspace.key} onKeyDown={closeOnEscape}>
      <p className="sidebar-destination"><Icon size={20} aria-hidden="true" />{workspace.name}</p>
      <button type="button" ref={trigger} className="sidebar-tools-toggle" aria-expanded={open} aria-controls="workspace-navigation"
        onClick={() => setExpandedOn(open ? null : location.key)}>
        <Icon size={19} aria-hidden="true" /><span>{workspace.name} tools</span><ChevronDown size={16} aria-hidden="true" />
      </button>
      <nav id="workspace-navigation" aria-label="Workspace navigation" className={open ? 'is-open' : undefined} data-own-audio>
        <NavLink to={workspace.path} end onClick={onNavigationClick}>Overview</NavLink>
        {workspace.tools.filter(({ path }) => !path.includes(':')).map(({ path, name }) => (
          <NavLink key={path} to={`${workspace.path}/${path}`} end={path !== 'catalog'} onClick={onNavigationClick}
            aria-current={path === 'catalog' && location.pathname.replace(/\/$/, '') !== `${workspace.path}/${path}` ? 'location' : 'page'}>{name}</NavLink>
        ))}
      </nav>
    </aside>
  );
}
