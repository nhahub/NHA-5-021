import { scrollSection } from '../../hooks/scrollSection.js';
import { magneticCard } from '../../components/common/magneticCard.js';
import { RoleDetails } from '../../components/common/RoleDetails.jsx';
import { roleFeatures } from '../../components/common/roleFeatures.js';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ArrowDown, ArrowRight, ArrowUpRight, Asterisk, Telescope } from 'lucide-react';
import HeroSection from '../../components/common/HeroSection.jsx';
import Planet3D from '../../components/common/Planet3D.jsx';
import ImageCredits from '../../components/common/ImageCredits.jsx';
import { Button, SectionHeading } from '../../components/common/primitives.jsx';
import { roles } from '../../context/auth.js';
import AmbientSky from '../../features/ambient/AmbientSky.jsx';
import { useSceneActivity } from '../../features/ambient/useSceneActivity.js';
import LandingTransit from './LandingTransit.jsx';
import StardustHeadline from './StardustHeadline.jsx';
import VoicesEncounter from './VoicesEncounter.jsx';
import { useSectionReveal } from '../../hooks/useSectionReveal.js';
import { destinations } from '../../destinations.js';
import { useDarkTheme } from '../../features/accessibility/useDarkTheme.js';
import { useReducedMotion } from '../../features/accessibility/useReducedMotion.js';
import { useAuth } from '../../hooks/useAuth.js';
import AccessLink from '../../features/access/AccessLink.jsx';
import SolarSphere from './SolarSphere.jsx';
import { imagery } from './imagery.js';
import './landing.css';
import './cinematic.css';
const destinationCopy = {
  exoplanets: 'Investigate distant planetary systems, follow transit signals, and explore how AI can help identify candidates.',
  earth: 'Compare satellite observations to investigate how landscapes and water systems change over time.',
  research: 'Frame scientific questions, trace the literature, and explore AI-assisted investigation.',
  analytics: 'Look for patterns across observations and explore what population-level analysis can reveal.',
};

const portalImages = {
  exoplanets: imagery.rockyExoplanet,
  earth: imagery.earth,
  research: imagery.einsteinRing,
  analytics: imagery.analytics,
};

const accountPaths = [
  {
    role: 'explorer', accent: 'exoplanets', image: imagery.cosmicCliffs, identity: 'Driven by curiosity.',
    action: 'Begin exploring', Icon: Asterisk,
  },
  {
    role: 'researcher', accent: 'research', image: imagery.research, identity: 'Driven by discovery.',
    action: 'Begin investigating', Icon: Telescope,
  },
];

function DestinationPortal({ destination }) {
  const image = portalImages[destination.key];
  const isPlanet = destination.key === 'exoplanets' || destination.key === 'earth';
  const lightFrame = useRef(0);
  useEffect(() => () => cancelAnimationFrame(lightFrame.current), []);
  return (
    <article id={`destination-${destination.key}`} className="landing-portal" data-destination={destination.key} onPointerMove={(event) => {
      if (event.pointerType !== 'mouse') return;
      const el = event.currentTarget;
      const { clientX } = event;
      if (lightFrame.current) cancelAnimationFrame(lightFrame.current);
      lightFrame.current = requestAnimationFrame(() => {
        lightFrame.current = 0;
        const bounds = el.getBoundingClientRect();
        if (!bounds.width) return;
        el.style.setProperty('--portal-light', `${(clientX - bounds.left) / bounds.width * 100}%`);
      });
    }}>
      <div className="landing-portal-link" data-surface="dark-media">
        <div className="landing-portal-media">
          {isPlanet ? (
            <Planet3D
              portal
              preset={destination.key === 'earth' ? 'earth' : 'exoplanet'}
              label={destination.key === 'earth' ? 'Interactive 3D rotating Earth globe' : 'Interactive 3D rotating exoplanet globe'}
            />
          ) : (
            <img src={image.src} alt={image.alt} width={image.width} height={image.height} loading="lazy" decoding="async"
              srcSet={image.smallSrc ? `${image.smallSrc} 800w, ${image.src} ${image.width}w` : undefined}
              sizes={image.smallSrc ? '(max-width: 42rem) calc(100vw - 2rem), (max-width: 80rem) 57vw, 46rem' : undefined} />
          )}
        </div>
        <div className="landing-portal-copy">
          <p className="landing-label">{isPlanet ? 'Interactive 3D planet view' : `${image.title} · ${image.kind}`}</p>
          <h3 id={`destination-${destination.key}-title`} tabIndex={-1}><AccessLink className="card-target" to={destination.path} aria-describedby={`portal-${destination.key}-description`}>
            {destination.name}
          </AccessLink></h3>
          <p id={`portal-${destination.key}-description`}>{destinationCopy[destination.key]}</p>
          {isPlanet ? <span className="image-credit">Procedural 3D globe · NVIP WebGL Visualizer</span> : <ImageCredits className="landing-portal-credit" images={[image]} />}
        </div>
        <span className="landing-portal-arrow"><ArrowUpRight size={22} aria-hidden="true" /></span>
      </div>
    </article>
  );
}

function HeroEnvironment({ dark }) {
  const media = useRef(null);
  const rotation = useRef(null);
  const [active, setActive] = useState(false);
  const [loadRotation, setLoadRotation] = useState(false);
  const reduced = useReducedMotion();
  const visibleBody = dark ? 'saturn' : 'sun';
  const [seen, setSeen] = useState(() => ({ [visibleBody]: true }));
  if (!seen[visibleBody]) setSeen({ ...seen, [visibleBody]: true });
  const sync = useCallback((running) => {
    setActive(running);
  }, []);
  useSceneActivity(media, sync);
  useEffect(() => {
    const saturn = rotation.current;
    if (!saturn) return;
    if (dark && active && !reduced) {
      saturn.playbackRate = .45;
      void saturn.play().catch(() => {});
    } else saturn.pause();
  }, [active, dark, loadRotation, reduced]);

  return (
    <div className="landing-hero-media" data-theme-scene={visibleBody} data-active={active} ref={media}>
      <div className="orbit-slide orbit-slide--saturn" aria-hidden={!dark}>
        <div className="saturn-scene">
          {seen.saturn && <div className="saturn-plate">
            <picture>
              <source media="(max-width: 42rem)" srcSet={imagery.saturnJewel.mobileSrc} />
              <img className="hero-saturn" src={imagery.saturnJewel.src} alt={imagery.saturnJewel.alt}
                width={imagery.saturnJewel.width} height={imagery.saturnJewel.height} fetchPriority={dark ? 'high' : 'low'}
                onLoad={() => setLoadRotation(true)} />
            </picture>
            {loadRotation && <video className="saturn-clouds" ref={rotation} muted loop playsInline preload="none"
              aria-hidden="true" src={`${import.meta.env.BASE_URL}imagery/cassini-saturn-rotation.mp4`}
              onPlaying={(event) => { event.currentTarget.dataset.ready = 'true'; }} />}
          </div>}
        </div>
      </div>
      <div className="orbit-slide orbit-slide--sun" aria-hidden={dark}>
        {seen.sun && <div className="sun-plate" style={{ '--solar-observation': `url("${imagery.activeSun.src}")` }}>
          <img className="hero-sun" src={imagery.activeSun.src} alt={imagery.activeSun.alt}
            width={imagery.activeSun.width} height={imagery.activeSun.height} fetchPriority={dark ? 'low' : 'high'} />
          <SolarSphere src={imagery.activeSun.src} active={!dark && active && !reduced} />
        </div>}
      </div>
      <div className="landing-starfield"><AmbientSky scene="landing" /></div>
      <div className="saturn-atmosphere" aria-hidden="true" />
    </div>
  );
}

function AccountPath({ path }) {
  const { role, accent, image, identity, action, Icon } = path;
  return (
    <article onPointerMove={magneticCard} className="landing-account" data-destination={accent}>
      <figure className="landing-account-media">
        <div className="landing-account-image">
          <img src={image.src} alt="" width={image.width} height={image.height} loading="lazy" decoding="async" />
        </div>
        <figcaption><ImageCredits images={[image]} /></figcaption>
      </figure>
      <div className="landing-account-copy">
        <Icon aria-hidden="true" size={25} />
        <h3>{roles[role].label}</h3>
        <p className="landing-account-identity">{identity}</p>
        <ul>{roleFeatures[role].map((feature) => <li key={feature}>{feature}</li>)}</ul>
        <RoleDetails role={role} description={identity} to={`/register?role=${role}`} action={action} />
      </div>
    </article>
  );
}

export default function Landing() {
  const dark = useDarkTheme();
  const scene = dark ? imagery.saturnJewel : imagery.activeSun;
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
      <HeroSection
        eyebrow="NASA Visual Intelligence Platform"
        title={<span className="static-headline">Beyond observation.<br /><span>Into discovery.</span></span>}
        decoration={<StardustHeadline />}
        description="NVIP is a space website for students and researchers. Explore exoplanets, compare satellite images and discover scientific papers."
        media={<HeroEnvironment dark={dark} />}
        footer={
          <div className="frame landing-hero-footer">
            <div className="landing-hero-tools">
              <Link to="/#overview" className="landing-scroll">
                <ArrowDown size={17} aria-hidden="true" /> Scroll to explore
              </Link>
            </div>
            <div className="landing-hero-credit">
              <ImageCredits images={dark ? [scene, imagery.saturnRotation] : [scene]} />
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
      </section>

      {session ? <section id="accounts" className="frame landing-section landing-accounts" aria-labelledby="accounts-title" data-reveal>
        <SectionHeading id="accounts-title" title="Continue exploring"
          description="Return to the Hub to choose a workspace or revisit a scientific tool." tabIndex={-1} />
        <Button to="/hub">Return to Exploration Hub</Button>
      </section> : <section id="accounts" className="frame landing-section landing-accounts" aria-labelledby="accounts-title" data-reveal>
        <SectionHeading id="accounts-title" title="Find your place in the universe."
          description="Two paths. One universe of discovery." tabIndex={-1} />
        <p className="landing-account-note">Choose Student for guided discovery or Researcher for detailed investigations and private collaboration.</p>
        <div className="landing-account-grid">
          {accountPaths.map((path) => <AccountPath key={path.role} path={path} />)}
        </div>
        <p className="landing-existing"><Link to="/catalog">Browse the public Kepler and TESS catalog</Link></p>
        <p className="landing-existing">Already have an account? <Link to="/login">Sign in</Link></p>
      </section>}
    </div>
  );
}
