import { useCallback, useRef, useState } from 'react';
import ImageCredits from './ImageCredits.jsx';
import { useReducedMotion } from '../../features/accessibility/useReducedMotion.js';
import { useSceneActivity } from '../../features/ambient/useSceneActivity.js';
import './workspaceBanner.css';

export default function WorkspaceBanner({
  eyebrow,
  title,
  description,
  image,
  motif = 'orbital',
  actions,
  children,
}) {
  const banner = useRef(null);
  const [active, setActive] = useState(true);
  const reduced = useReducedMotion();
  const sync = useCallback((running) => setActive(running), []);
  useSceneActivity(banner, sync);

  return (
    <header
      ref={banner}
      className={`workspace-banner workspace-banner--${motif}${active && !reduced ? ' is-animated' : ''}`}
      data-surface="dark-media"
    >
      {image?.src && (
        <img
          className="workspace-banner-media"
          src={image.src}
          alt=""
          width={image.width}
          height={image.height}
          fetchPriority="high"
          decoding="async"
        />
      )}
      <div className="workspace-banner-motif" aria-hidden="true" />
      <div className="workspace-banner-content">
        {eyebrow && <p className="banner-eyebrow">{eyebrow}</p>}
        <h1>{title}</h1>
        {description && <p className="banner-description">{description}</p>}
        {actions && <div className="workspace-banner-actions">{actions}</div>}
        {children}
      </div>
      {image?.credit && (
        <div className="banner-credit"><ImageCredits images={[image]} /></div>
      )}
    </header>
  );
}
