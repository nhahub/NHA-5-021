import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, ArrowUpRight, Database, Layers3, ScanLine } from 'lucide-react';
import { Button, SectionHeading } from '../../components/common/primitives.jsx';
import { roles } from '../../context/auth.js';
import { destinations } from '../../destinations.js';
import { useAuth } from '../../hooks/useAuth.js';
import { useSectionReveal } from '../../hooks/useSectionReveal.js';
import { useAudio } from '../../features/audio/context.js';
import AmbientSky from '../../features/ambient/AmbientSky.jsx';
import AmbientMotionControl from '../../features/ambient/AmbientMotionControl.jsx';
import { imagery } from '../public/imagery.js';
import { hubContent, hubDestinationCopy } from './hubContent.js';
import './hub.css';

const horizonSource = 'https://science.nasa.gov/earth/earth-observatory/the-galaxy-next-door/';

function AnalyticsIllustration() {
  return (
    <svg className="hub-analytics-art" viewBox="0 0 640 320" fill="none" aria-hidden="true">
      <g transform="translate(425 157) rotate(-24)" stroke="currentColor">
        <ellipse rx="58" ry="24" opacity=".5" />
        <ellipse rx="96" ry="42" opacity=".45" />
        <ellipse rx="145" ry="63" opacity=".35" />
        <ellipse rx="200" ry="86" opacity=".3" />
        <ellipse rx="260" ry="109" opacity=".22" />
        <path d="M-250 0H250 M0-125V125" strokeDasharray="2 7" opacity=".35" />
        <g fill="currentColor" stroke="none">
          <circle r="4" /><circle cx="42" cy="-17" r="3" /><circle cx="-91" cy="13" r="5" />
          <circle cx="113" cy="40" r="3" /><circle cx="151" cy="-56" r="4" />
          <circle cx="238" cy="43" r="5" /><circle cx="-171" cy="-42" r="3" />
          <circle cx="14" cy="86" r="3" /><circle cx="-33" cy="-107" r="2" />
        </g>
      </g>
    </svg>
  );
}

function HubDestination({ destination }) {
  const { onNavigationClick } = useAudio();
  const { key, path, name } = destination;
  const image = key === 'analytics' ? null : imagery[key];
  return (
    <article className="hub-destination" data-destination={key}>
      <div className="hub-destination-link">
        {image ? <img src={image.src} alt={image.alt} width={image.width} height={image.height}
          loading="lazy" decoding="async" /> : <AnalyticsIllustration />}
        <div className="hub-destination-copy">
          <p className="hub-label">{image?.kind ?? 'Illustrative visualization'}</p>
          <h3><Link className="card-target" to={path} onClick={onNavigationClick} aria-describedby={`hub-${key}-description`}>
            {name}
          </Link></h3>
          <p id={`hub-${key}-description`}>{hubDestinationCopy[key]}</p>
        </div>
        <span className="hub-destination-action"><ArrowUpRight size={21} aria-hidden="true" /></span>
      </div>
      {image && <p className="hub-image-credit"><a href={image.source}>{image.title} · {image.credit}</a></p>}
    </article>
  );
}

function OrbitalNavigation() {
  const [key, setKey] = useState(destinations[0].key);
  const { onNavigationClick } = useAudio();
  const current = destinations.find((destination) => destination.key === key);
  return (
    <div className="hub-orbital" data-destination={key}>
      <svg className="hub-orbital-path" viewBox="0 0 780 420" aria-hidden="true">
        <ellipse cx="390" cy="210" rx="320" ry="125" transform="rotate(-13 390 210)" />
        <ellipse cx="390" cy="210" rx="297" ry="104" transform="rotate(15 390 210)" />
        <ellipse cx="390" cy="210" rx="170" ry="166" />
        <path d="M50 210H730 M390 24V396" />
      </svg>
      <nav aria-label="Orbital workspace navigation">
        <ul>{destinations.map(({ key: destinationKey, path, name, Icon }) => (
          <li key={destinationKey} data-destination={destinationKey}>
            <Link to={path} aria-label={`Open ${name}`} aria-description={hubDestinationCopy[destinationKey]}
              data-preview={destinationKey === key} onClick={onNavigationClick}
              onFocus={() => setKey(destinationKey)} onPointerEnter={(event) => {
                if (event.pointerType === 'mouse') setKey(destinationKey);
              }}>
              <Icon size={19} aria-hidden="true" />{name}
            </Link>
          </li>
        ))}</ul>
      </nav>
      <div className="hub-orbital-preview" aria-hidden="true">
        <current.Icon size={25} />
        <strong>{current.name}</strong>
        <p>{hubDestinationCopy[key]}</p>
      </div>
    </div>
  );
}

export default function Hub() {
  const { session } = useAuth();
  const role = session?.role;
  const validRole = Object.hasOwn(hubContent, role) ? role : 'explorer';
  const content = hubContent[validRole];
  const page = useRef(null);
  useSectionReveal(page);

  return (
    <div className="hub frame" ref={page}>
      <section className="hub-hero" aria-labelledby="hub-title">
        <img className="hub-horizon" src={`${import.meta.env.BASE_URL}imagery/iss-earth-horizon.webp`}
          width={1600} height={900} fetchPriority="high"
          alt="The Large Magellanic Cloud above Earth’s blue limb and bands of atmospheric airglow, photographed from the International Space Station." />
        <AmbientSky scene="hub" />
        <div className="hub-welcome motion-enter">
          <p className="hub-label">{content.label}</p>
          <h1 id="hub-title">{content.title}</h1>
          <p>{content.description}</p>
          <div className="actions">
            <a className="button button--primary" href="#hub-destinations">Explore destinations</a>
            <AmbientMotionControl />
          </div>
        </div>
        <div className="hub-hero-credit">
          <span>Earth’s limb and the Large Magellanic Cloud · ISS073-E-1198989</span>
          <a href={horizonSource}>Image courtesy of the Earth Science and Remote Sensing Unit, NASA Johnson Space Center</a>
        </div>
      </section>

      <section className="hub-section" aria-labelledby="hub-destinations" data-reveal>
        <SectionHeading id="hub-destinations" tabIndex={-1} title="Scientific destinations"
          description="Open a workspace to explore its observations, models, and analytical tools." />
        <OrbitalNavigation />
        <details className="hub-destination-directory" open>
          <summary>Browse destination cards</summary>
          <div className="hub-destination-grid">
            {destinations.map((destination) => <HubDestination key={destination.key} destination={destination} />)}
          </div>
        </details>
      </section>

      <section className="hub-section hub-activities" aria-labelledby="hub-recommendations" data-reveal>
        <div>
          <p className="hub-label">{roles[validRole].label} recommendations</p>
          <SectionHeading id="hub-recommendations" title={content.activityTitle}
            description="Pick an activity to go directly to a workspace tool." />
        </div>
        <ul className="hub-activity-list">
          {content.activities.map(([key, path, label]) => {
            const { Icon } = destinations.find((destination) => destination.key === key);
            return (
              <li key={path} data-destination={key}>
                <Link to={path}><Icon size={19} aria-hidden="true" /><span>{label}</span><ArrowRight size={17} aria-hidden="true" /></Link>
              </li>
            );
          })}
        </ul>
      </section>

      <section className="hub-section hub-methodology" data-destination="methodology" aria-labelledby="hub-methods-title">
        <div>
          <SectionHeading id="hub-methods-title" title="Behind every discovery."
            description="See how NVIP connects scientific datasets, data engineering, AI methods, and the interpretation of evidence." />
          <Button to="/methodology" variant="secondary">Behind the Science</Button>
        </div>
        <div className="hub-methods-stages" aria-hidden="true">
          <span><Database size={22} /> Data</span>
          <span><Layers3 size={22} /> Methods</span>
          <span><ScanLine size={22} /> Evidence</span>
        </div>
      </section>
    </div>
  );
}
