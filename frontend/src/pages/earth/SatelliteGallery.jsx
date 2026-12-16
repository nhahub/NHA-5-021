import { Link } from 'react-router-dom';
import { Compass, Layers, ScanSearch } from 'lucide-react';
import ImageCredits from '../../components/common/ImageCredits.jsx';
import WorkspaceBanner from '../../components/common/WorkspaceBanner.jsx';
import { ComparisonWorkbench } from './ChangeDetectionLab.jsx';
import { ObservationImage } from './ImageComparison.jsx';
import { imagery } from '../public/imagery.js';

import './earth.css';

const educationalImage = imagery.earth;
const galleryBannerImage = {
  src: `${import.meta.env.BASE_URL}imagery/hub-blue-marble.webp`,
  width: 1024,
  height: 1024,
  title: 'Blue Marble',
  kind: 'Suomi NPP / VIIRS',
  credit: 'Norman Kuring (NASA/GSFC)',
  source: 'https://science.nasa.gov/svs/npp-blue-marble-2/',
};

export default function SatelliteGallery() {
  return (
    <div className="earth-page" data-destination="earth">
      <WorkspaceBanner
        eyebrow="Earth Observation · Observation Archive"
        title="Satellite Gallery"
        description="Compare the same place on two dates. Look for visible differences, then see where the model estimates vegetation gain or loss."
        image={galleryBannerImage}
        motif="orbital"
      />
      <section className="earth-panel" aria-labelledby="earth-workflow-title">
        <h2 id="earth-workflow-title">How orbital change observation works</h2>
        <div className="earth-steps">
          <div>
            <Compass size={20} aria-hidden="true" />
            <h3>1. Observe</h3>
            <p>Select an earlier and later co-registered RGB scene covering the same geographic footprint.</p>
          </div>
          <div>
            <Layers size={20} aria-hidden="true" />
            <h3>2. Compare</h3>
            <p>Inspect pixel-by-pixel shifts with side-by-side and interactive swipe-reveal views before inference.</p>
          </div>
          <div>
            <ScanSearch size={20} aria-hidden="true" />
            <h3>3. Detect</h3>
            <p>Green marks estimated vegetation gain and orange marks loss. Water change is inconclusive. Building changes are not classified.</p>
          </div>
        </div>
      </section>
      <ComparisonWorkbench example gallery />
      <details className="earth-panel">
        <summary>About the comparison pair</summary>
        <p>Two 1,024 × 1,024 compressed RGB observations. Location, sensor and product identifiers are unavailable for these files. The predictions are estimates.</p>
        <Link to="/earth/change-detection">Compare your own images</Link>
      </details>
      <section className="earth-panel earth-education">
        <div className="earth-image-stage"><ObservationImage image={educationalImage} label={educationalImage.alt} /></div>
        <div className="earth-stack">
          <p className="earth-label">Educational observation</p><h2>{educationalImage.title}</h2>
          <p>Landsat 7 ETM+ · September 22, 2002 · Natural-color observation. The winding channels and sediment trace the interaction between river and coast.</p>
          <p>This single scene has no compatible paired input in the gallery.</p>
          <ImageCredits images={[educationalImage]} />
        </div>
      </section>
    </div>
  );
}
