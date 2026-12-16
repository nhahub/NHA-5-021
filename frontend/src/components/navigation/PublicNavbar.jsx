import { useEffect, useId, useRef, useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { ChevronDown, House, Menu, X } from 'lucide-react';
import { destinations, methodology } from '../../destinations.js';
import { initials } from '../../context/initials.js';
import { roles } from '../../context/auth.js';
import { useAuth } from '../../hooks/useAuth.js';
import ThemeToggle from '../../features/accessibility/ThemeToggle.jsx';
import SoundToggle from '../../features/audio/SoundToggle.jsx';
import { useAudio } from '../../features/audio/context.js';
import Logo from '../branding/Logo.jsx';
import { Button } from '../common/primitives.jsx';
import { workspaceForPath } from './workspaceRoutes.js';
import AccessLink from '../../features/access/AccessLink.jsx';
import { scrollToHeader } from '../../hooks/scrollSection.js';
import { markHomeShowcaseTransition } from '../../pages/account/accretionExit.js';

function NavigationDisclosure({ label, profileName, id, active, expanded, trigger, onToggle, children }) {
  return (
    <div className="navigation-disclosure">
      <button ref={trigger} aria-label={profileName ? `Profile · ${profileName}` : undefined} className={profileName ? "navigation-trigger profile-initials" : "navigation-trigger"} type="button" aria-controls={id}
        aria-expanded={expanded} data-active={active || undefined} onClick={onToggle}>
        {label}{!profileName && <ChevronDown size={15} aria-hidden="true" />}
      </button>
      <div id={id} className="navigation-panel" hidden={!expanded}>{children}</div>
    </div>
  );
}

export default function PublicNavbar({ landing = false }) {
  const { session, signOut } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const { onNavigationClick } = useAudio();
  const [openMenu, setOpenMenu] = useState(null);
  const [openOnPath, setOpenOnPath] = useState(null);
  const [scrolled, setScrolled] = useState(false);
  const [error, setError] = useState('');
  const header = useRef(null);
  const mobileTrigger = useRef(null);
  const exploreTrigger = useRef(null);
  const profileTrigger = useRef(null);
  const exploreId = useId();
  const profileId = useId();
  const mobileOpen = openOnPath === location.pathname;
  const expanded = openMenu?.key === location.key ? openMenu.name : null;

  function close() {
    setOpenMenu(null);
    setOpenOnPath(null);
  }

  function followLink(event) {
    onNavigationClick(event);
    close();
  }

  function followBrand(event) {
    onNavigationClick(event);
    close();
    if (location.pathname === '/') {
      event.preventDefault();
      if (location.hash) {
        navigate('/', { replace: true });
      } else {
        scrollToHeader();
      }
    } else {
      markHomeShowcaseTransition();
    }
  }

  function toggleMenu(name) {
    setError('');
    setOpenMenu(expanded === name ? null : { name, key: location.key });
  }

  useEffect(() => {
    if (!landing) return;
    function updateHeader() { setScrolled(window.scrollY > 32); }
    updateHeader();
    window.addEventListener('scroll', updateHeader, { passive: true });
    return () => window.removeEventListener('scroll', updateHeader);
  }, [landing]);

  useEffect(() => {
    if (!expanded && !mobileOpen) return;
    function dismiss(event) {
      if (!header.current?.contains(event.target) && !document.querySelector('dialog[open]')) {
        setOpenMenu(null);
        setOpenOnPath(null);
      }
    }
    document.addEventListener('pointerdown', dismiss);
    return () => document.removeEventListener('pointerdown', dismiss);
  }, [expanded, mobileOpen]);

  function handleEscape(event) {
    if (event.key !== 'Escape' || event.defaultPrevented) return;
    if (expanded) {
      event.preventDefault();
      setOpenMenu(null);
      (expanded === 'profile' ? profileTrigger : exploreTrigger).current?.focus();
    } else if (mobileOpen) {
      event.preventDefault();
      setOpenOnPath(null);
      mobileTrigger.current?.focus();
    }
  }

  async function leaveAccount() {
    try {
      await signOut();
      close();
      navigate('/', { replace: true });
    } catch {
      setError('Could not sign out. Please try again.');
    }
  }

  return (
    <header ref={header} onKeyDown={handleEscape}
      onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget) && !document.querySelector('dialog[open]')) close(); }}
      className={`site-header navigation-header${landing ? ' landing-header' : ''}${scrolled ? ' is-scrolled' : ''}`}>
      <div className="frame navbar">
        <Link to="/" className="brand-link" onClick={followBrand} data-own-audio><Logo alt="NVIP home" /></Link>
        <div className="sound-nav-actions">
          <NavLink to="/" end className="navigation-home" aria-label="Home" title="Home" onClick={followBrand} data-own-audio>
            <House size={19} aria-hidden="true" />
          </NavLink>
          <ThemeToggle /><SoundToggle />
          <button ref={mobileTrigger} className="menu-toggle" type="button"
            onClick={() => setOpenOnPath(mobileOpen ? null : location.pathname)}
            aria-expanded={mobileOpen} aria-controls="site-navigation" aria-label={mobileOpen ? 'Close menu' : 'Open menu'}>
            {mobileOpen ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
          </button>
        </div>
        <nav id="site-navigation" aria-label="Main navigation" className={`primary-navigation${mobileOpen ? ' is-open' : ''}`}>
          {session && <NavLink to="/hub" end onClick={followLink} data-own-audio>Exploration Hub</NavLink>}
          <NavigationDisclosure id={exploreId} label={session ? 'Workspaces' : 'Explore'} trigger={exploreTrigger}
            active={Boolean(workspaceForPath(location.pathname)) || (session && location.pathname === '/methodology')}
            expanded={expanded === 'explore'} onToggle={() => toggleMenu('explore')}>
            <ul className="destination-menu">
              {destinations.map(({ key, path, defaultPath, name, Icon, description }) => (
                <li key={key} data-destination={key}>
                  {session ? (
                    <AccessLink as={NavLink} to={defaultPath ?? path} onClick={followLink} aria-describedby={`menu-description-${key}`} data-own-audio>
                      <Icon aria-hidden="true" size={19} />{name}
                    </AccessLink>
                  ) : (
                    <Link to={`/#destination-${key}`} onClick={close} aria-describedby={`menu-description-${key}`}>
                      <Icon aria-hidden="true" size={19} />{name}
                    </Link>
                  )}
                  <small id={`menu-description-${key}`}>{description}</small>
                </li>
              ))}
            </ul>
            {session ? (
              <div className="navigation-panel-divider">
                <ul className="destination-menu">
                  <li data-destination="methodology">
                    <NavLink to={methodology.path} end onClick={followLink} aria-describedby="menu-description-methodology" data-own-audio>
                      <methodology.Icon aria-hidden="true" size={19} />{methodology.name}
                    </NavLink>
                    <small id="menu-description-methodology">{methodology.description}</small>
                  </li>
                </ul>
              </div>
            ) : <Link className="navigation-panel-secondary" to="/#destinations" onClick={close}>Browse all destinations</Link>}
          </NavigationDisclosure>
          {!session && <NavLink to="/methodology" onClick={followLink} data-own-audio>About</NavLink>}
          <NavLink to="/accessibility" onClick={followLink} data-own-audio>Accessibility</NavLink>
          {session ? (
            <NavigationDisclosure id={profileId} profileName={session.name || "Account"} label={<bdi>{initials(session.name)}</bdi>}
              trigger={profileTrigger} active={location.pathname === '/account'} expanded={expanded === 'profile'} onToggle={() => toggleMenu('profile')}>
              <div className="profile-menu">
                <p>{session.name}<small>{roles[session.role]?.label}</small></p>
                <NavLink to="/account" state={location.pathname === '/account' ? location.state : { returnTo: location }}
                  onClick={followLink} data-own-audio>Account and Settings</NavLink>
                <NavLink to="/accessibility" onClick={followLink} data-own-audio>Accessibility and sound</NavLink>
                <button type="button" className="sign-out" onClick={leaveAccount}>Sign out</button>
                {error && <p role="alert">{error}</p>}
              </div>
            </NavigationDisclosure>
          ) : (
            <>
              <NavLink to="/login" onClick={followLink} data-own-audio>Sign in</NavLink>
              <Button to="/#accounts" onClick={close}>Get started</Button>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
