import { useRef, useState } from 'react';
import { Link, matchPath, NavLink, useLocation } from 'react-router-dom';
import { Home, Menu, UserRound, X } from 'lucide-react';
import Logo from '../branding/Logo.jsx';
import { destinations, methodology } from '../../destinations.js';

const contextualDestinations = new Set(['exoplanets', 'earth', 'research']);

export default function WorkspaceSidebar() {
  const [open, setOpen] = useState(false);
  const toggle = useRef(null);
  const { pathname } = useLocation();
  const links = [
    { path: '/hub', name: 'Exploration Hub', Icon: Home },
    ...destinations,
    methodology,
    { path: '/account', name: 'Account and Settings', Icon: UserRound },
  ];
  const close = () => setOpen(false);

  function handleEscape(event) {
    if (event.key !== 'Escape' || !open) return;
    close();
    toggle.current?.focus();
  }

  return (
    <aside className="workspace-sidebar" onKeyDown={handleEscape}>
      <div className="sidebar-header">
        <Link to="/hub" onClick={close}><Logo /></Link>
        <button ref={toggle} className="menu-toggle" type="button" onClick={() => setOpen(!open)}
          aria-expanded={open} aria-controls="workspace-navigation"
          aria-label={open ? 'Close workspace menu' : 'Open workspace menu'}>
          {open ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
        </button>
      </div>
      <nav id="workspace-navigation" aria-label="Workspace navigation" className={open ? 'is-open' : ''}>
        {links.map(({ key, path, name, Icon, tools }) => contextualDestinations.has(key) && matchPath(path + '/*', pathname) ? (
          <div key={path} data-destination={key} className="workspace-context" role="group" aria-labelledby={'workspace-' + key}>
            <span id={'workspace-' + key} className="workspace-context-title"><Icon size={20} aria-hidden="true" /> {name}</span>
            <div className="workspace-subnav">
              <NavLink to={path} end onClick={close}>Discovery</NavLink>
              {tools.filter((tool) => !tool.path.includes(':')).map((tool) => (
                <NavLink key={tool.path} to={`${path}/${tool.path}`} end={tool.path !== 'catalog'}
                  onClick={close}>{tool.name}</NavLink>
              ))}
            </div>
          </div>
        ) : (
          <NavLink key={path} to={path} data-destination={key} onClick={close}>
            <Icon size={20} aria-hidden="true" /> {name}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}
