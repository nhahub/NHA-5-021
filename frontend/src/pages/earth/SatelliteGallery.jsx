import { Link } from 'react-router-dom';
import { ComparisonWorkbench } from './ChangeDetectionLab.jsx';
import { ObservationImage } from './ImageComparison.jsx';
import { imagery } from '../public/imagery.js';

import './earth.css';

const educationalImage = imagery.earth;

export default function SatelliteGallery() {
  return (
    <div className="earth-page" data-destination="earth">
      <header className="earth-heading">
        <p className="earth-label">Observation archive</p><h1>Satellite Gallery</h1>
        <p>Inspect the two dates, then run a trained model here to map estimated vegetation and water changes.</p>
      </header>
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
          <p><a href={educationalImage.source}>{educationalImage.credit}</a></p>
        </div>
      </section>
    </div>
  );
}
