import { useRef, useState } from 'react';
import AccessLink from '../../features/access/AccessLink.jsx';
import { ArrowRight, ArrowUpRight, Database, Layers3, ScanLine } from 'lucide-react';
import { Button, SectionHeading } from '../../components/common/primitives.jsx';
import { roles } from '../../context/auth.js';
import { destinations } from '../../destinations.js';
import { useAuth } from '../../hooks/useAuth.js';
import { useSectionReveal } from '../../hooks/useSectionReveal.js';
import { useAudio } from '../../features/audio/context.js';
import AmbientSky from '../../features/ambient/AmbientSky.jsx';
import ImageCredits from '../../components/common/ImageCredits.jsx';
import { imagery } from '../public/imagery.js';
import { hubContent, hubDestinationCopy } from './hubContent.js';
import './hub.css';

const horizon = {
  title: 'Earth’s limb and the Large Magellanic Cloud',
  kind: 'ISS073-E-1198989',
  credit: 'Image courtesy of the Earth Science and Remote Sensing Unit, NASA Johnson Space Center',
  source: 'https://science.nasa.gov/earth/earth-observatory/the-galaxy-next-door/',
};

const destinationArt = {
  exoplanets: {
    file: 'hub-rocky-world',
  },
  earth: {
    file: 'hub-blue-marble',
    title: 'Blue Marble',
    source: 'https://science.nasa.gov/svs/npp-blue-marble-2/',
    credit: 'Norman Kuring (NASA/GSFC), Suomi NPP/VIIRS',
  },
  research: {
    file: 'hub-lunar-mosaic',
    title: 'LRO Moon Mosaic',
    source: 'https://svs.gsfc.nasa.gov/5001/',
    credit: 'NASA’s Scientific Visualization Studio',
  },
};

function OrbitalNavigation() {
  const [key, setKey] = useState(destinations[0].key);
  const { onNavigationClick } = useAudio();
  const current = destinations.find((destination) => destination.key === key);

  return (
    <>
      <div className="hub-orbital" data-destination={key}>
        <div className="hub-orbital-path" aria-hidden="true" />
        <nav aria-label="Orbital workspace navigation">
          <ul>{destinations.map(({ key: destinationKey, path, defaultPath, name }) => {
            const art = destinationArt[destinationKey];
            return <li key={destinationKey} data-destination={destinationKey}>
              <AccessLink to={defaultPath ?? path} aria-description={hubDestinationCopy[destinationKey]}
                data-preview={destinationKey === key} onClick={onNavigationClick}
                onFocus={() => setKey(destinationKey)} onPointerEnter={(event) => {
                  if (event.pointerType === 'mouse') setKey(destinationKey);
                }}>
                {(lock) => <>
                  <span className="hub-node-orb" aria-hidden="true">
                    <span className="hub-node-surface">
                      {art && <img src={`${import.meta.env.BASE_URL}imagery/${art.file}.webp`}
                        alt="" width={360} height={360} loading="lazy" decoding="async" />}
                    </span>
                  </span>
                  <span className="hub-node-label">{name}{lock ?? <ArrowUpRight size="1em" aria-hidden="true" />}</span>
                </>}
              </AccessLink>
            </li>;
          })}</ul>
        </nav>
        <div className="hub-orbital-preview" aria-hidden="true">
          <current.Icon size={22} />
          <div>
            <strong>{current.name}</strong>
            <p>{hubDestinationCopy[key]}</p>
          </div>
        </div>
      </div>
      <div className="hub-orbital-credits reference-note">
        <ImageCredits images={[imagery.rockyExoplanet, destinationArt.earth, destinationArt.research]} label="orbital destinations">
          <li>Analytics &amp; Insights · NVIP illustration</li>
        </ImageCredits>
      </div>
    </>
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
          </div>
        </div>
        <div className="hub-hero-credit">
          <ImageCredits images={[horizon]} />
        </div>
      </section>

      <section className="hub-section" aria-labelledby="hub-destinations" data-reveal>
        <SectionHeading id="hub-destinations" tabIndex={-1} title="Scientific destinations"
          description="Open a workspace to explore its observations, models, and analytical tools." />
        <OrbitalNavigation />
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
                <AccessLink to={path}><Icon size={19} aria-hidden="true" /><span>{label}</span><ArrowRight size={17} aria-hidden="true" /></AccessLink>
              </li>
            );
          })}
        </ul>
      </section>

      <section className="hub-section hub-methodology" data-destination="methodology" aria-labelledby="hub-methods-title">
        <div className="hub-methods-intro">
          <p className="hub-label">Engineering &amp; Verification</p>
          <SectionHeading id="hub-methods-title" title="Behind every discovery."
            description="See how NVIP connects scientific datasets, Medallion data engineering, AI methods, and the transparent interpretation of evidence." />
          <Button to="/methodology" variant="secondary">Explore Behind the Science <ArrowRight size={17} aria-hidden="true" /></Button>
        </div>
        <div className="hub-methods-flow" aria-label="Scientific pipeline pillars: Data to Methods to Evidence">
          <article className="hub-method-card">
            <span className="hub-method-icon" aria-hidden="true"><Database size={26} /></span>
            <h3>Data</h3>
            <p>Kepler &amp; TESS catalogs, light-curve Parquets, Earth pairs, NeoWs, DONKI &amp; curated references.</p>
          </article>
          <span className="hub-method-arrow" aria-hidden="true"><ArrowRight size={20} /></span>
          <article className="hub-method-card">
            <span className="hub-method-icon" aria-hidden="true"><Layers3 size={26} /></span>
            <h3>Methods</h3>
            <p>Medallion pipelines, browser CSV &amp; Parquet workers, RBF SVMs, ONNX models &amp; grounded RAG.</p>
          </article>
          <span className="hub-method-arrow" aria-hidden="true"><ArrowRight size={20} /></span>
          <article className="hub-method-card">
            <span className="hub-method-icon" aria-hidden="true"><ScanLine size={26} /></span>
            <h3>Evidence</h3>
            <p>Deterministic cohorts, SHA-256 provenance, exact-value tables &amp; explicit scientific limits.</p>
          </article>
        </div>
      </section>
    </div>
  );
}
