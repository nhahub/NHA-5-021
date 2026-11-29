import { Link } from 'react-router-dom';
import Logo from '../branding/Logo.jsx';
import { imagery } from '../../pages/public/imagery.js';

export default function Footer({ landing = false }) {
  return (
    <footer className={`site-footer${landing ? ' landing-footer' : ''}`}>
      <div className="frame footer-inner">
        {landing ? (
          <>
            <div>
              <Link to="/"><Logo fullName size={36} /></Link>
              <p className="footer-description">An academic platform for exploring space observations, Earth imagery, and scientific research.</p>
            </div>
            <nav aria-label="Footer navigation">
              <Link to="/#destinations">Destinations</Link>
              <Link to="/methodology">Behind the Science</Link>
              <Link to="/login">Sign in</Link>
            </nav>
            <details>
              <summary>Scientific imagery and credits</summary>
              <ul>
                {Object.values(imagery).map((image) => (
                  <li key={image.src}><a href={image.source}>{image.title}</a> · {image.kind} · {image.credit}</li>
                ))}
              </ul>
            </details>
            <p className="footer-disclaimer">NVIP is an independent academic project with no official NASA affiliation.</p>
          </>
        ) : (
          <>
            <Link to="/"><Logo fullName size={32} /></Link>
            <p>Independent academic project</p>
            <Link to="/methodology">Behind the Science</Link>
          </>
        )}
      </div>
    </footer>
  );
}
