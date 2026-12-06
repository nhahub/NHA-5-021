import { Globe2, Layers3, ScanLine } from 'lucide-react';
import { Button, SectionHeading } from '../../components/common/primitives.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import { referencePair } from './observations.js';
import { imagery } from '../public/imagery.js';
import ImageComparison from './ImageComparison.jsx';

import './earth.css';

const educationalImage = imagery.earth;

export default function EarthDiscovery() {
  const { session } = useAuth();
  const researcher = (session?.role) === 'researcher';
  return (
    <div className="earth-page" data-destination="earth">
      <section className="earth-hero observatory-intro" aria-labelledby="earth-title">
        <img src={educationalImage.src} alt={educationalImage.alt} width={educationalImage.width}
          height={educationalImage.height} fetchPriority="high" />
        <div>
          <p className="earth-label">Earth Observation</p>
          <h1 id="earth-title">One planet.<br />Always changing.</h1>
          <p>{researcher ? 'Review repeated RGB observations and assess model-estimated land-cover transitions within comparable raster cells.'
            : 'Start in the Satellite Gallery to compare a documented scene across two dates. When you have a matching pair of your own, use Compare images to estimate changes in vegetation and water.'}</p>
          <div className="actions">
            <Button to="/earth/gallery">Explore Satellite Gallery</Button>
            <Button to="/earth/change-detection" variant="secondary">Compare images</Button>
          </div>
        </div>
        <p className="earth-credit">Yukon Delta · Landsat 7 · Educational image<br /><a href={educationalImage.source}>{educationalImage.credit}</a></p>
      </section>
      <section className="earth-stack">
        <SectionHeading title="Read the same place twice"
          description="Remote sensing measures reflected or emitted energy from a distance. Comparing the same footprint at different dates can reveal shifts in vegetation and surface water." />
        <div className="earth-steps">
          <div><Globe2 aria-hidden="true" /><h3>Observe</h3><p>Satellites sample a place at different times and wavelengths.</p></div>
          <div><Layers3 aria-hidden="true" /><h3>Compare</h3><p>Match footprint, orientation and alignment before comparing pixels.</p></div>
          <div><ScanLine aria-hidden="true" /><h3>Detect and interpret</h3><p>Review estimated transitions against imagery, quality masks and independent evidence.</p></div>
        </div>
      </section>
      <section className="earth-panel">
        <h2>Revisit a documented pair</h2>
        <p>Move between two April observations from the project’s DynamicEarthNet example. Clouds, shadows and seasonal conditions can affect what you see.</p>
        <ImageComparison before={referencePair.before} after={referencePair.after} title="Repeat observation" />
        <p className="earth-note"><a href={referencePair.sourceUrl}>{referencePair.source}</a> · {referencePair.license}</p>
      </section>
    </div>
  );
}
