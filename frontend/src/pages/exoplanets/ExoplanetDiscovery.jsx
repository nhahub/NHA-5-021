import LandingTransit from '../public/LandingTransit.jsx';
import ReferenceLink from '../../components/common/ReferenceLink.jsx';
import { Button, SectionHeading } from '../../components/common/primitives.jsx';
import { useResearcherPresentation } from './useResearcherPresentation.js';
import { imagery } from '../public/imagery.js';

function TransitSchematic() {
  return (
    <figure className="exo-transit">
      <svg viewBox="0 0 460 240" role="img" aria-labelledby="exo-schematic-title exo-schematic-description">
        <title id="exo-schematic-title">How a transit reduces observed starlight</title>
        <desc id="exo-schematic-description">A planet crosses the face of a star. Directly below, a schematic brightness curve dips during the crossing and returns to its original level after the planet passes.</desc>
        <path className="exo-svg-axis" d="M82 105H423 M82 150V211H423" />
        <circle className="exo-svg-star" cx="252" cy="76" r="48" />
        <path className="exo-svg-guide" d="M125 76H379 M252 91V190" />
        <circle className="exo-svg-planet" cx="252" cy="76" r="12" />
        <path className="exo-svg-curve" d="M82 160H177 C202 160 207 190 228 190H276 C297 190 302 160 325 160H423" />
        <text className="exo-svg-text" x="12" y="156">Brightness</text>
        <text className="exo-svg-text" x="385" y="232">Time</text>
      </svg>
      <figcaption>Educational schematic. Brightness and time are illustrative.</figcaption>
    </figure>
  );
}

export default function ExoplanetDiscovery() {
  const researcher = useResearcherPresentation();
  const image = imagery.exoplanets;
  return (
    <div className="exo-page" data-destination="exoplanets">
      <section className="exo-discovery-hero observatory-intro" aria-labelledby="exo-discovery-title">
        <div>
          <p className="exo-label">Exoplanet Explorer</p>
          <h1 id="exo-discovery-title">Beyond our solar system.</h1>
          <p>{researcher
            ? 'Explore Kepler and TESS source dispositions, transit measurements, and evidence used to prioritize follow-up.'
            : 'Exoplanets orbit stars beyond our Sun. Start in the catalog to find a candidate, then use the Light Curve Lab to see how its star’s brightness changes or the AI Analysis Lab to explore model predictions.'}</p>
          <nav className="actions" aria-label="Exoplanet tools">
            <Button to="/exoplanets/catalog">Explore the catalog</Button>
            <Button to="/exoplanets/light-curves" variant="secondary">Visit Light Curve Lab</Button>
            <Button to="/exoplanets/ai-lab" variant="secondary">Visit AI Analysis Lab</Button>
          </nav>
        </div>
        <figure>
          <img src={image.src} alt={image.alt} width={image.width} height={image.height} />
          <figcaption>{image.title} · {image.kind} · <ReferenceLink href={image.source}>{image.credit}</ReferenceLink></figcaption>
        </figure>
      </section>
      <section className="exo-discovery-transit" aria-labelledby="exo-transit-title">
        <div>
          <SectionHeading id="exo-transit-title" title="Reading the light of a star" />
          <p>Kepler and TESS measured stellar brightness over time. A planet crossing in front of its star can block a small fraction of its light. Repeated dips can reveal a possible orbit.</p>
          <p>A <strong>transit-like signal</strong> is a brightness pattern. A <strong>candidate</strong> is a possible planet selected for further study. A <strong>confirmed planet</strong> has additional evidence that supports its planetary nature and rules out plausible alternatives.</p>
          <ReferenceLink className="reference-note" href="https://science.nasa.gov/mission/roman-space-telescope/transit-method/">Read about the transit method at NASA</ReferenceLink>
        </div>
        <TransitSchematic />
      </section>
      <LandingTransit />
    </div>
  );
}
