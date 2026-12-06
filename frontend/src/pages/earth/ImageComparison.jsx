import { useState } from 'react';
import { Button } from '../../components/common/primitives.jsx';
import { revealClip, sameSize } from './uploads.js';

export function ObservationImage({ image, label, className }) {
  const [failed, setFailed] = useState(null);
  if (image?.serverPreview) return <div className="earth-no-image">{image.name} · Preview available under Service previews after analysis.</div>;
  if (!image || failed === image.src) return <div className="earth-no-image">{image ? 'Image unavailable' : 'No image selected'}</div>;
  return <img className={className} src={image.src} alt={label} onError={() => setFailed(image.src)} />;
}

export default function ImageComparison({ before, after, title = 'Original observations' }) {
  const [view, setView] = useState('side');
  const [position, setPosition] = useState(50);
  const canSwipe = sameSize(before, after);
  const swipe = view === 'swipe' && canSwipe;
  const earlier = `Earlier observation${before?.date ? ` · ${before.date}` : ''}`;
  const later = `Later observation${after?.date ? ` · ${after.date}` : ''}`;
  return (
    <section className="earth-stack earth-comparison" aria-label={title}>
      <div className="earth-toolbar">
        <h3>{title}</h3>
        <div className="actions" aria-label="Comparison layout" role="group">
          <Button variant="secondary" aria-pressed={!swipe} onClick={() => setView('side')}>Side by side</Button>
          <Button variant="secondary" aria-pressed={swipe} disabled={!canSwipe} onClick={() => setView('swipe')}>Swipe reveal</Button>
        </div>
      </div>
      {!canSwipe && before && after && <p>These rasters have different dimensions. Side-by-side view preserves both extents. Swipe is available for equal-sized rasters.</p>}
      {swipe ? (
        <figure className="earth-reveal">
          <div className="earth-image-stage" style={{ aspectRatio: before.width / before.height }}>
            <ObservationImage image={after} label={later} />
            <div className="earth-reveal-layer" style={{ clipPath: revealClip(position) }}>
              <ObservationImage image={before} label={earlier} />
            </div>
            <span className="earth-reveal-line" style={{ left: `${position}%` }} aria-hidden="true" />
            <input type="range" className="earth-swipe-input" min="0" max="100" value={position}
              aria-label="Reveal earlier observation" aria-valuetext={`${position}% earlier image revealed`}
              onChange={(event) => setPosition(Number(event.target.value))} />
          </div>
          <figcaption className="earth-toolbar">
            <span>{earlier}</span><Button variant="secondary" onClick={() => setPosition(50)}>Reset reveal</Button><span>{later}</span>
          </figcaption>
        </figure>
      ) : (
        <div className="earth-pair">
          {[[before, earlier], [after, later]].map(([image, label]) => (
            <figure key={label}>
              <div className="earth-image-stage earth-pair-stage"><ObservationImage image={image} label={label} /></div>
              <figcaption>{label}</figcaption>
            </figure>
          ))}
        </div>
      )}
      <p className="earth-note">Equal raster dimensions alone do not establish geographic alignment.</p>
    </section>
  );
}
