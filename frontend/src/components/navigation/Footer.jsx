import { Link } from 'react-router-dom';
import Logo from '../branding/Logo.jsx';
import { useAudio } from '../../features/audio/context.js';
import MusicCredits from '../../features/audio/MusicCredits.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import { imagery } from '../../pages/public/imagery.js';

export default function Footer({ landing = false }) {
  const { onNavigationClick } = useAudio();
  const { session } = useAuth();
  return (
    <footer className={`site-footer${landing ? ' landing-footer' : ''}`}>
      <div className="frame footer-inner">
        {landing ? (
          <>
            <div>
              <Link to="/" onClick={onNavigationClick}><Logo variant="primary" size={46} /></Link>
              <p className="footer-description">An academic platform for exploring space observations, Earth imagery, and scientific research.</p>
            </div>
            <nav aria-label="Footer navigation">
              <Link to="/#destinations" onClick={onNavigationClick}>Destinations</Link>
              <Link to="/methodology" onClick={onNavigationClick}>Behind the Science</Link>
              <Link to={session ? '/hub' : '/login'} onClick={onNavigationClick}>{session ? 'Exploration Hub' : 'Sign in'}</Link>
              <Link to="/accessibility" onClick={onNavigationClick}>Accessibility and sound</Link>
            </nav>
            <div>
              <details>
                <summary>Scientific imagery and credits</summary>
                <ul>
                  {Object.values(imagery).map((image) => (
                    <li key={image.src}><a href={image.source}>{image.title}</a> · {image.kind} · {image.credit}</li>
                  ))}
                </ul>
              </details>
              <MusicCredits />
            </div>
            <p className="footer-disclaimer">NVIP is an independent academic project with no official NASA affiliation.</p>
          </>
        ) : (
          <>
            <Link to="/" onClick={onNavigationClick}><Logo variant="primary" size={38} /></Link>
            <p>Independent academic project</p>
            <nav className="footer-links" aria-label="Footer navigation">
              <Link to="/methodology" onClick={onNavigationClick}>Behind the Science</Link>
              <Link to="/accessibility" onClick={onNavigationClick}>Accessibility and sound</Link>
            </nav>
          </>
        )}
      </div>
    </footer>
  );
}
