import { scrollSection } from '../../hooks/scrollSection.js';
import { magneticCard } from '../../components/common/magneticCard.js';
import { RoleDetails } from '../../components/common/RoleDetails.jsx';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ArrowDown, ArrowRight, ArrowUpRight, Asterisk, Telescope } from 'lucide-react';
import HeroSection from '../../components/common/HeroSection.jsx';
import { Button, SectionHeading } from '../../components/common/primitives.jsx';
import { roles } from '../../context/auth.js';
import AmbientSky from '../../features/ambient/AmbientSky.jsx';
import AmbientMotionControl from '../../features/ambient/AmbientMotionControl.jsx';
import { useSceneActivity } from '../../features/ambient/useSceneActivity.js';
import LandingTransit from './LandingTransit.jsx';
import StardustHeadline from './StardustHeadline.jsx';
import VoicesEncounter from './VoicesEncounter.jsx';
import { useSectionReveal } from '../../hooks/useSectionReveal.js';
import { destinations } from '../../destinations.js';
import { useDarkTheme } from '../../features/accessibility/useDarkTheme.js';
import { useAuth } from '../../hooks/useAuth.js';
import { imagery } from './imagery.js';
import './landing.css';
import './cinematic.css';
const destinationCopy = {
  exoplanets: 'Investigate distant planetary systems, follow transit signals, and explore how AI can help identify candidates.',
  earth: 'Compare satellite observations to investigate how landscapes and water systems change over time.',
  research: 'Frame scientific questions, trace the literature, and explore AI-assisted investigation.',
  analytics: 'Look for patterns across observations and explore what population-level analysis can reveal.',
};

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

function DestinationPortal({ destination }) {
  const image = imagery[destination.key];
  return (
    <article id={`destination-${destination.key}`} className="landing-portal" data-destination={destination.key} onPointerMove={(event) => {
      if (event.pointerType !== 'mouse') return;
      const bounds = event.currentTarget.getBoundingClientRect();
      event.currentTarget.style.setProperty('--portal-light', `${(event.clientX - bounds.left) / bounds.width * 100}%`);
    }}>
      <div className="landing-portal-link">
        <div className="landing-portal-media">
          <img src={image.src} alt={image.alt} width={image.width} height={image.height} loading="lazy" decoding="async" />
        </div>
        <div className="landing-portal-copy">
          <p className="landing-label">{image.kind}</p>
          <h3 id={`destination-${destination.key}-title`} tabIndex={-1}><Link className="card-target" to={destination.path} aria-describedby={`portal-${destination.key}-description`}>
            {destination.name}
          </Link></h3>
          <p id={`portal-${destination.key}-description`}>{destinationCopy[destination.key]}</p>
        </div>
        <span className="landing-portal-arrow"><ArrowUpRight size={22} aria-hidden="true" /></span>
      </div>
      <ImageCredit image={image} />
    </article>
  );
}

function HeroEnvironment({ dark }) {
  const media = useRef(null);
  const visibleBody = dark ? 'saturn' : 'sun';
  const [seen, setSeen] = useState(() => ({ [visibleBody]: true }));
  if (!seen[visibleBody]) setSeen({ ...seen, [visibleBody]: true });
  const sync = useCallback((running) => {
    if (media.current) media.current.dataset.active = String(running);
  }, []);
  useSceneActivity(media, sync);

  return (
    <div className="landing-hero-media" data-theme-scene={visibleBody} ref={media}>
      <div className="orbit-slide orbit-slide--saturn" aria-hidden={!dark}>
        <div className="saturn-scene">
          {seen.saturn && <picture>
            <source media="(max-width: 42rem)" srcSet={imagery.saturnJewel.mobileSrc} />
            <img className="hero-saturn" src={imagery.saturnJewel.src} alt={imagery.saturnJewel.alt}
              width={imagery.saturnJewel.width} height={imagery.saturnJewel.height} fetchPriority={dark ? 'high' : 'low'} />
          </picture>}
        </div>
      </div>
      <div className="orbit-slide orbit-slide--sun" aria-hidden={dark}>
        {seen.sun && <img className="hero-sun" src={imagery.sun.src} alt={imagery.sun.alt}
          width={imagery.sun.width} height={imagery.sun.height} fetchPriority={dark ? 'low' : 'high'} />}
      </div>
      <div className="landing-starfield"><AmbientSky scene="landing" /></div>
      <div className="saturn-atmosphere" aria-hidden="true" />
    </div>
  );
}

function AccountPath({ path }) {
  const { role, accent, image, identity, features, action, Icon } = path;
  return (
    <article onPointerMove={magneticCard} className="landing-account" data-destination={accent}>
      <figure className="landing-account-media">
        <div className="landing-account-image">
          <img src={image.src} alt="" width={image.width} height={image.height} loading="lazy" decoding="async" />
        </div>
        <figcaption>{image.title} · {image.kind} · <ImageCredit image={image} /></figcaption>
      </figure>
      <div className="landing-account-copy">
        <Icon aria-hidden="true" size={25} />
        <h3>{roles[role].label}</h3>
        <p className="landing-account-identity">{identity}</p>
        <ul>{features.map((feature) => <li key={feature}>{feature}</li>)}</ul>
        <RoleDetails role={role} description={identity}><ul>{features.map(feature => <li key={feature}>{feature}</li>)}</ul>
          <Button to={`/register?role=${role}`}>{action}</Button></RoleDetails>
      </div>
    </article>
  );
}

export default function Landing() {
  const dark = useDarkTheme();
  const scene = dark ? imagery.saturnJewel : imagery.sun;
  const { session } = useAuth();
  const { hash, key } = useLocation();
  const page = useRef(null);
  useSectionReveal(page);
  useEffect(() => {
    if (!hash) return;
    const heading = document.getElementById(`${hash.slice(1)}-title`);
    if (!heading) return;
    scrollSection(heading);
  }, [hash, key]);

  return (
    <div className="landing" ref={page}>
      <HeroSection eyebrow="NASA Visual Intelligence Platform"
        title={<><span className="static-headline">Beyond observation.<br /><span>Into discovery.</span></span><StardustHeadline /></>}
        description="NVIP connects astronomical observations, Earth imagery, scientific research, and artificial intelligence in one place to explore."
        media={<HeroEnvironment dark={dark} />}
        footer={
          <div className="frame landing-hero-footer">
            <div className="landing-hero-tools">
              <Link to="/#overview" className="landing-scroll">
                <ArrowDown size={17} aria-hidden="true" /> Scroll to explore
              </Link>
              <AmbientMotionControl />
            </div>
            <div className="landing-hero-credit">
              <p>{scene.title} · {scene.kind}</p>
              <ImageCredit image={scene} />
              {dark && <a className="image-credit rotation-credit" href={imagery.saturnRotation.source}>See Cassini’s Saturn rotation footage</a>}
            </div>
          </div>
        }>
        <Button to={session ? '/hub' : '/#accounts'}>{session ? 'Open Exploration Hub' : 'Begin your journey'}</Button>
        <Button to="/#overview" variant="tertiary">Discover NVIP <ArrowRight size={17} aria-hidden="true" /></Button>
      </HeroSection>

      <LandingTransit cinematic />
      <VoicesEncounter />

      <section id="destinations" className="frame landing-section landing-destinations" aria-labelledby="destinations-title" data-reveal>
        <p className="landing-label">Scientific destinations</p>
        <SectionHeading id="destinations-title" title="Four destinations. Infinite curiosity." tabIndex={-1} />
        <div className="landing-portals">
          {destinations.map((destination) => <DestinationPortal key={destination.key} destination={destination} />)}
        </div>
        <nav className="actions landing-tool-links" aria-label="Featured scientific tools">
          <Button to="/exoplanets/ai-lab" variant="secondary">AI Analysis Lab</Button>
          <Button to="/earth/change-detection" variant="secondary">Compare satellite images</Button>
          <Button to="/research/assistant" variant="secondary">Ask NVIP</Button>
        </nav>
      </section>


      {session ? <section id="accounts" className="frame landing-section landing-accounts" aria-labelledby="accounts-title" data-reveal>
        <SectionHeading id="accounts-title" title="Continue exploring"
          description="Return to the Hub to choose a workspace or revisit a scientific tool." tabIndex={-1} />
        <Button to="/hub">Return to Exploration Hub</Button>
      </section> : <section id="accounts" className="frame landing-section landing-accounts" aria-labelledby="accounts-title" data-reveal>
        <SectionHeading id="accounts-title" title="Find your place in the universe."
          description="Two paths. One universe of discovery." tabIndex={-1} />
        <p className="landing-account-note">Choose Explorer for guided discovery or Researcher for detailed investigations and private collaboration.</p>
        <div className="landing-account-grid">
          {accountPaths.map((path) => <AccountPath key={path.role} path={path} />)}
        </div>
        <p className="landing-existing">Already have an account? <Link to="/login">Sign in</Link></p>
      </section>}
    </div>
  );
}
