import { useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ArrowDown, ArrowUpRight, Asterisk, ScanLine, Waves, Sparkles, Telescope } from 'lucide-react';
import HeroSection from '../../components/common/HeroSection.jsx';
import { Button, SectionHeading } from '../../components/common/primitives.jsx';
import { roles } from '../../context/auth.js';
import { destinations } from '../../destinations.js';
import { imagery } from './imagery.js';
import './landing.css';

const destinationCopy = {
  exoplanets: 'Investigate distant planetary systems, follow transit signals, and explore how AI can help identify candidates.',
  earth: 'Compare satellite observations to investigate how landscapes and water systems change over time.',
  research: 'Frame scientific questions, trace the literature, and explore AI-assisted investigation.',
  analytics: 'Look for patterns across observations and explore what population-level analysis can reveal.',
};

const progression = [
  { name: 'Observation', detail: 'Telescope and satellite observations', Icon: ScanLine },
  { name: 'Intelligence', detail: 'Data processing, analytics, and AI', Icon: Waves },
  { name: 'Discovery', detail: 'Evidence you can explore and question', Icon: Sparkles },
];

const pipeline = [
  ['Bronze', 'Keep observations and source metadata close to the original.'],
  ['Silver', 'Clean and align records for consistent comparison.'],
  ['Gold', 'Prepare curated outputs for analysis and visualization.'],
];

const accountPaths = [
  {
    role: 'explorer', accent: 'exoplanets', image: imagery.exoplanets, identity: 'Driven by curiosity.',
    features: ['Educational exploration', 'Interactive scientific tools', 'Accessible explanations', 'Limited literature retrieval'],
    action: 'Begin exploring', Icon: Asterisk,
  },
  {
    role: 'researcher', accent: 'research', image: imagery.research, identity: 'Driven by discovery.',
    features: ['Detailed investigations', 'Advanced analysis', 'Broader supported literature access', 'Technical insights'],
    action: 'Begin investigating', Icon: Telescope,
  },
];

function ImageCredit({ image }) {
  return <a className="image-credit" href={image.source}>{image.credit}</a>;
}

function DestinationPortal({ destination, index }) {
  const image = imagery[destination.key];
  return (
    <article className="landing-portal" data-destination={destination.key}>
      <Link to={destination.path} className="landing-portal-link" aria-labelledby={`portal-${destination.key}`}>
        <div className="landing-portal-media">
          <img src={image.src} alt={image.alt} width={image.width} height={image.height} loading="lazy" decoding="async" />
        </div>
        <div className="landing-portal-copy">
          <p className="landing-label">{String(index + 1).padStart(2, '0')} <span aria-hidden="true">/</span> {image.kind}</p>
          <h3 id={`portal-${destination.key}`}>{destination.name}</h3>
          <p>{destinationCopy[destination.key]}</p>
        </div>
        <span className="landing-portal-arrow"><ArrowUpRight size={22} aria-hidden="true" /></span>
      </Link>
      <ImageCredit image={image} />
    </article>
  );
}

function AccountPath({ path }) {
  const { role, accent, image, identity, features, action, Icon } = path;
  return (
    <article className="landing-account" data-destination={accent}>
      <figure className="landing-account-media">
        <img src={image.src} alt="" width={image.width} height={image.height} loading="lazy" decoding="async" />
        <figcaption>{image.title} · {image.kind} · <ImageCredit image={image} /></figcaption>
      </figure>
      <div className="landing-account-copy">
        <Icon aria-hidden="true" size={25} />
        <h3>{roles[role].label}</h3>
        <p className="landing-account-identity">{identity}</p>
        <ul>{features.map((feature) => <li key={feature}>{feature}</li>)}</ul>
        <Button to={`/register?role=${role}`} variant={role === 'explorer' ? 'primary' : 'secondary'}>{action}</Button>
      </div>
    </article>
  );
}

export default function Landing() {
  const { hash, key } = useLocation();
  useEffect(() => {
    if (!hash) return;
    const heading = document.getElementById(`${hash.slice(1)}-title`);
    if (!heading) return;
    heading.focus({ preventScroll: true });
    heading.scrollIntoView({
      behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
    });
  }, [hash, key]);

  return (
    <div className="landing">
      <HeroSection eyebrow="NASA Visual Intelligence Platform"
        title={<>Beyond observation.<br /><span>Into discovery.</span></>}
        description="NVIP connects astronomical observations, Earth imagery, scientific research, and artificial intelligence in one place to explore."
        media={
          <div className="landing-hero-media">
            <img src={imagery.jupiter.src} alt={imagery.jupiter.alt}
              width={imagery.jupiter.width} height={imagery.jupiter.height} fetchPriority="high" />
          </div>
        }
        footer={
          <div className="frame landing-hero-footer">
            <Link to="/#overview" className="landing-scroll" aria-label="Scroll to the platform introduction">
              <ArrowDown size={17} aria-hidden="true" /> Scroll to explore
            </Link>
            <div className="landing-hero-credit">
              <p>Crescent Jupiter · JunoCam</p>
              <ImageCredit image={imagery.jupiter} />
            </div>
          </div>
        }>
        <Button to="/#accounts">Begin your journey</Button>
        <Button to="/#overview" variant="secondary">Discover NVIP</Button>
      </HeroSection>

      <section id="overview" className="frame landing-section landing-intro" aria-labelledby="overview-title">
        <div>
          <p className="landing-label">The platform</p>
          <SectionHeading id="overview-title" title="The universe is more than what we see." tabIndex={-1} />
          <p>Observations capture a moment. Data engineering makes those observations comparable, and scientific analytics and AI help surface patterns worth investigating. NVIP brings those steps together so more people can explore the evidence.</p>
        </div>
        <ol className="landing-progression" aria-label="From observation to discovery">
          {progression.map(({ name, detail, Icon }) => (
            <li key={name}>
              <span><Icon size={22} strokeWidth={1.5} aria-hidden="true" /></span>
              <div><strong>{name}</strong><p>{detail}</p></div>
            </li>
          ))}
        </ol>
      </section>

      <section id="destinations" className="frame landing-section landing-destinations" aria-labelledby="destinations-title">
        <p className="landing-label">Scientific destinations</p>
        <SectionHeading id="destinations-title" title="Four destinations. Infinite curiosity." tabIndex={-1} />
        <div className="landing-portals">
          {destinations.map((destination, index) => <DestinationPortal key={destination.key} destination={destination} index={index} />)}
        </div>
      </section>

      <section id="science" className="landing-science" data-destination="methodology" aria-labelledby="science-title">
        <div className="frame landing-section landing-science-inner">
          <div>
            <p className="landing-label">Behind the Science</p>
            <SectionHeading id="science-title" title="From raw data to discovery." tabIndex={-1} />
            <p>NVIP’s architecture starts with scientific data collection. The Bronze, Silver, and Gold stages describe how observations can be preserved, prepared, and curated for scientific analytics and AI.</p>
            <Button to="/methodology" variant="secondary">Behind the Science</Button>
          </div>
          <ol className="landing-pipeline" aria-label="Planned data processing stages">
            {pipeline.map(([stage, detail]) => (
              <li key={stage}><strong>{stage}</strong><p>{detail}</p></li>
            ))}
          </ol>
        </div>
      </section>

      <section id="accounts" className="frame landing-section landing-accounts" aria-labelledby="accounts-title">
        <SectionHeading id="accounts-title" title="Find your place in the universe."
          description="Two paths. One universe of discovery." tabIndex={-1} />
        <p className="landing-account-note">Explore the planned account experiences. Registration will open when account services are connected.</p>
        <div className="landing-account-grid">
          {accountPaths.map((path) => <AccountPath key={path.role} path={path} />)}
        </div>
        <p className="landing-existing">Already have an account? <Link to="/login">Sign in</Link></p>
      </section>
    </div>
  );
}
