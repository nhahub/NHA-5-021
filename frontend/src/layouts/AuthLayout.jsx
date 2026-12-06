import ThemeToggle from '../features/accessibility/ThemeToggle.jsx';
import { Link, Outlet, useBlocker } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import Logo from '../components/branding/Logo.jsx';
import AmbientSky from '../features/ambient/AmbientSky.jsx';
import AmbientMotionControl from '../features/ambient/AmbientMotionControl.jsx';
import { useSceneActivity } from '../features/ambient/useSceneActivity.js';
import SoundToggle from '../features/audio/SoundToggle.jsx';
import { useAudio } from '../features/audio/context.js';
import { useCallback, useEffect, useRef } from 'react';
import { accretionExit } from '../pages/account/accretionExit.js';
import '../pages/account/auth.css';

function tiltHorizon(event) {
  if (event.pointerType !== 'mouse') return;
  const stage = event.currentTarget;
  const box = stage.getBoundingClientRect();
  stage.style.setProperty('--tilt-x', (0.5 - (event.clientY - box.top) / box.height) * 9 + 'deg');
  stage.style.setProperty('--tilt-y', ((event.clientX - box.left) / box.width - 0.5) * 9 + 'deg');
}

export default function AuthLayout() {
  const { onNavigationClick } = useAudio();
  const disk = useRef(null);
  const layout = useRef(null);
  const sync = useCallback((active) => {
    const video = disk.current;
    const image = video?.closest('.auth-image');
    if (image) image.dataset.active = String(active);
    if (active) void video?.play().catch(() => {});
    else video?.pause();
  }, []);
  useSceneActivity(disk, sync);
  const blocker = useBlocker(({ currentLocation, nextLocation }) => currentLocation.pathname !== nextLocation.pathname);
  useEffect(() => {
    if (blocker.state === 'blocked') return accretionExit(layout.current, disk.current, blocker.proceed);
  }, [blocker]);
  return (
    <div className="auth-layout" ref={layout} inert={blocker.state === 'blocked'} data-departing={blocker.state !== 'unblocked'}>
      <a className="skip-link" href="#main-content">Skip to account form</a>
      <header className="auth-header">
        <Link to="/" className="auth-brand" onClick={onNavigationClick}><Logo variant="primary" size={46} /><span className="sr-only"> Home</span></Link>
        <div className="sound-nav-actions">
          <Link to="/" className="auth-back" onClick={onNavigationClick}><ArrowLeft size={16} aria-hidden="true" /> Back to NVIP</Link>
          <ThemeToggle /><SoundToggle />
          <Link to="/accessibility" className="auth-back" onClick={onNavigationClick}>Accessibility</Link>
        </div>
      </header>
      <main id="main-content" className="auth-main" tabIndex={-1}>
        <Outlet />
      </main>
      <figure className="auth-image" aria-labelledby="auth-image-credit">
        <AmbientSky scene="saturn" />
        <div className="auth-orbits" aria-hidden="true" />
        <div className="auth-horizon" onPointerMove={tiltHorizon} onPointerLeave={event => {
          event.currentTarget.style.removeProperty('--tilt-x');
          event.currentTarget.style.removeProperty('--tilt-y');
        }}><video className="auth-disk" ref={disk} muted loop playsInline preload="none"
          poster={`${import.meta.env.BASE_URL}imagery/accretion-disk.webp`}
          src={`${import.meta.env.BASE_URL}imagery/accretion-disk.webm`}
          aria-label="Glowing gas orbiting a black hole in a NASA simulation" /></div>
        <div className="auth-editorial motion-enter">
          <p className="auth-editorial-title">The universe is waiting.</p>
          <p>A world of discovery begins with curiosity.</p>
        </div>
        <figcaption id="auth-image-credit">
          <span>Black hole accretion disk · Simulation</span>
          <a href="https://svs.gsfc.nasa.gov/13326/" target="_blank" rel="noreferrer"
            aria-label="NASA Goddard / Jeremy Schnittman (opens in a new tab)">NASA Goddard / Jeremy Schnittman</a>
          <AmbientMotionControl />
        </figcaption>
      </figure>
    </div>
  );
}
