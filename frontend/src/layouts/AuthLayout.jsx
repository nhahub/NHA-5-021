import ThemeToggle from '../features/accessibility/ThemeToggle.jsx';
import { Link, Outlet } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import Logo from '../components/branding/Logo.jsx';
import ImageCredits from '../components/common/ImageCredits.jsx';
import AmbientSky from '../features/ambient/AmbientSky.jsx';
import { useSceneActivity } from '../features/ambient/useSceneActivity.js';
import SoundToggle from '../features/audio/SoundToggle.jsx';
import { useAudio } from '../features/audio/context.js';
import { AuthPortalContext } from '../context/authPortal.js';
import { markHomeShowcaseTransition, pulseBlackHole, playDisk } from '../pages/account/accretionExit.js';
import { useCallback, useRef } from 'react';
import '../pages/account/auth.css';

const accretion = {
  title: 'Black hole accretion disk',
  kind: 'Simulation',
  credit: 'NASA Goddard / Jeremy Schnittman',
  source: 'https://svs.gsfc.nasa.gov/13326/',
  target: '_blank',
};
const editorialTitle = 'The universe is waiting.';

let tiltFrame = 0;
function tiltHorizon(event) {
  if (event.pointerType !== 'mouse') return;
  const stage = event.currentTarget;
  const { clientX, clientY } = event;
  if (tiltFrame) cancelAnimationFrame(tiltFrame);
  tiltFrame = requestAnimationFrame(() => {
    tiltFrame = 0;
    const box = stage.getBoundingClientRect();
    if (!box.width || !box.height) return;
    stage.style.setProperty('--tilt-x', (0.5 - (clientY - box.top) / box.height) * 9 + 'deg');
    stage.style.setProperty('--tilt-y', ((clientX - box.left) / box.width - 0.5) * 9 + 'deg');
  });
}

export default function AuthLayout() {
  const { onNavigationClick } = useAudio();
  const layout = useRef(null);
  const disk = useRef(null);
  const sync = useCallback((active) => {
    const video = disk.current;
    const image = video?.closest('.auth-image');
    if (image) {
      image.dataset.active = String(active);
      if (active) image.dataset.editorialReady = '';
    }
    if (active) playDisk(video);
    else video?.pause();
  }, []);
  useSceneActivity(disk, sync);
  return (
    <div
      className="auth-layout"
      ref={layout}
      data-departing="false"
      onClick={(event) => {
        if (event.target?.closest?.('button, a[href], label.auth-role')) {
          pulseBlackHole(disk.current);
        }
      }}
    >
      <a className="skip-link" href="#main-content">Skip to account form</a>
      <header className="auth-header">
        <Link to="/" className="auth-brand" data-own-audio="" onClick={(event) => { onNavigationClick(event); markHomeShowcaseTransition(); }}><Logo variant="primary" size={46} alt="NVIP — NASA Visual Intelligence Platform home" /></Link>
        <div className="sound-nav-actions">
          <Link to="/" className="auth-back" data-own-audio="" onClick={(event) => { onNavigationClick(event); markHomeShowcaseTransition(); }}><ArrowLeft size={16} aria-hidden="true" /> Back to NVIP</Link>
          <ThemeToggle /><SoundToggle />
          <Link to="/accessibility" className="auth-back" data-own-audio="" onClick={onNavigationClick}>Accessibility</Link>
        </div>
      </header>
      <main id="main-content" className="auth-main" tabIndex={-1}>
        <AuthPortalContext.Provider value={{ layoutRef: layout, diskRef: disk }}>
          <Outlet />
        </AuthPortalContext.Provider>
      </main>
      <figure className="auth-image" data-surface="dark-media" aria-label={accretion.title}>
        <AmbientSky scene="saturn" />
        <div className="auth-orbits" aria-hidden="true" />
        <div className="auth-horizon" onPointerMove={tiltHorizon} onPointerLeave={event => {
          event.currentTarget.style.removeProperty('--tilt-x');
          event.currentTarget.style.removeProperty('--tilt-y');
        }}><video onError={event => event.currentTarget.parentElement?.setAttribute('data-fallback','')} className="auth-disk" ref={disk} muted loop playsInline preload="metadata"
          poster={`${import.meta.env.BASE_URL}imagery/accretion-disk.webp`}
          src={`${import.meta.env.BASE_URL}imagery/accretion-disk.webm`}
          aria-label="Glowing gas orbiting a black hole in a NASA simulation" /></div>
        <div className="auth-editorial">
          <p className="auth-editorial-title">{editorialTitle}<span className="auth-editorial-lens" data-title={editorialTitle} aria-hidden="true" /></p>
          <p>A world of discovery begins with curiosity.</p>
        </div>
        <figcaption><ImageCredits images={[accretion]} /></figcaption>
      </figure>
    </div>
  );
}
