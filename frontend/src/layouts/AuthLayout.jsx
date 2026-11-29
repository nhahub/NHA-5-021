import { Link, Outlet } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import Logo from '../components/branding/Logo.jsx';
import '../pages/account/auth.css';

export default function AuthLayout() {
  return (
    <div className="auth-layout">
      <a className="skip-link" href="#main-content">Skip to account form</a>
      <header className="auth-header">
        <Link to="/" className="auth-brand"><Logo fullName size={36} /></Link>
        <Link to="/" className="auth-back"><ArrowLeft size={16} aria-hidden="true" /> Back to NVIP</Link>
      </header>
      <main id="main-content" className="auth-main" tabIndex={-1}>
        <Outlet />
      </main>
      <figure className="auth-image">
        <img src={`${import.meta.env.BASE_URL}imagery/cosmic-cliffs.webp`} width={1280} height={741}
          alt="Webb infrared view of young stars above a ridge of gas and dust in the Carina Nebula." />
        <div className="auth-editorial">
          <p className="auth-editorial-title">Discovery never ends.</p>
          <p>There is always more to observe, understand, and explore.</p>
        </div>
        <figcaption>
          <span>Cosmic Cliffs · Webb NIRCam</span>
          <a href="https://esawebb.org/images/weic2205a/">NASA, ESA, CSA, and STScI</a>
        </figcaption>
      </figure>
    </div>
  );
}
