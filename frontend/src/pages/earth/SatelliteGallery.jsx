import { Link } from 'react-router-dom';
import { Button, ScientificNotice } from '../../components/common/primitives.jsx';
import ImageComparison, { ObservationImage } from './ImageComparison.jsx';
import { referencePair } from './observations.js';
import { imagery } from '../public/imagery.js';

import './earth.css';

const educationalImage = imagery.earth;

export default function SatelliteGallery() {
  return (
    <div className="earth-page" data-destination="earth">
      <header className="earth-heading"><nav aria-label="Breadcrumb"><Link to="/earth">Earth Observation</Link></nav>
        <p className="earth-label">Observation archive</p><h1>Satellite Gallery</h1>
        <p>One verified project comparison pair, with an additional Landsat observation for scientific context.</p>
      </header>
      <section className="earth-panel">
        <p className="earth-label">Verified project example</p>
        <h2>{referencePair.title}</h2>
        <ImageComparison before={referencePair.before} after={referencePair.after} />
        <dl className="earth-metadata">
          <div><dt>Image representation</dt><dd>Compressed RGB · JPEG · 1,024 × 1,024 pixels</dd></div>
          <div><dt>Source</dt><dd><a href={referencePair.sourceUrl}>{referencePair.source}</a> · {referencePair.license}</dd></div>
          <div><dt>Quality mask</dt><dd>None supplied</dd></div>
          <div><dt>Location, sensor and product identifier</dt><dd>Unavailable for the demo files</dd></div>
        </dl>
        <ScientificNotice>These are the original comparison files from the project demo. They are a documented model example and do not establish ground-truth change for this location.</ScientificNotice>
        <Button to={`/earth/change-detection?pair=${referencePair.id}`}>Open pair in Change Detection Lab</Button>
      </section>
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
