import { Link } from 'react-router-dom';
import Logo from '../branding/Logo.jsx';
import { useAudio } from '../../features/audio/context.js';
import MusicCredits from '../../features/audio/MusicCredits.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import { imagery } from '../../pages/public/imagery.js';
import ReferenceLink from '../common/ReferenceLink.jsx';
import { ReferenceInfo } from '../common/ImageCredits.jsx';

export default function Footer({ landing = false }) {
  const { onNavigationClick } = useAudio();
  const { session } = useAuth();
  return (
    <footer className={`site-footer${landing ? ' landing-footer' : ''}`}>
      <div className="frame footer-inner">
        {landing ? (
          <>
            <div>
              <Link to="/" className="brand-link" onClick={onNavigationClick} data-own-audio=""><Logo variant="primary" size={46} alt="NVIP — NASA Visual Intelligence Platform home" /></Link>
              <p className="footer-description">An academic platform for exploring space observations, Earth imagery, and scientific research.</p>
            </div>
            <nav aria-label="Footer navigation">
              <Link to="/#destinations">Destinations</Link>
              <Link to="/methodology" onClick={onNavigationClick} data-own-audio="">Behind the Science</Link>
              <Link to={session ? '/hub' : '/login'} onClick={onNavigationClick} data-own-audio="">{session ? 'Exploration Hub' : 'Sign in'}</Link>
              <Link to="/accessibility" onClick={onNavigationClick} data-own-audio="">Accessibility and sound</Link>
            </nav>
            <div>
              <ReferenceInfo label="Scientific imagery and credits">
                <ul className="reference-note reference-list">
                  {Object.values(imagery).map((image) => (
                    <li key={image.src}><ReferenceLink href={image.source}>{image.title}</ReferenceLink> · {image.kind} · {image.credit}</li>
                  ))}
                </ul>
              </ReferenceInfo>
              <MusicCredits />
            </div>
            <p className="footer-disclaimer">NVIP is an independent academic project with no official NASA affiliation.</p>
          </>
        ) : (
          <>
            <Link to="/" className="brand-link" onClick={onNavigationClick} data-own-audio=""><Logo variant="primary" size={38} alt="NVIP — NASA Visual Intelligence Platform home" /></Link>
            <p>Independent academic project</p>
            <nav className="footer-links" aria-label="Footer navigation">
              <Link to="/methodology" onClick={onNavigationClick} data-own-audio="">Behind the Science</Link>
              <Link to="/accessibility" onClick={onNavigationClick} data-own-audio="">Accessibility and sound</Link>
            </nav>
          </>
        )}
      </div>
    </footer>
  );
}
