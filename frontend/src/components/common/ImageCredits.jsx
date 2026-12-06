import { useId, useLayoutEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import { Info } from 'lucide-react';
import ReferenceLink from './ReferenceLink.jsx';

export function ReferenceInfo({ label, children }) {
  const id = useId();
  const panel = useRef(null);
  const { pathname } = useLocation();
  useLayoutEffect(() => {
    panel.current?.hidePopover?.();
  }, [pathname]);
  return (
    <div className="image-information">
      <button type="button" popoverTarget={id} aria-label={label} title={label}>
        <Info size={18} aria-hidden="true" />
      </button>
      <div ref={panel} className="image-information-panel" id={id} popover="auto">
        {children}
      </div>
    </div>
  );
}

export default function ImageCredits({ images, label = images[0].title, children, className = '' }) {
  const description = `Image information and credits for ${label}`;
  return (
    <div className={`image-credit-group ${className}`.trim()}>
      {images.filter((image) => image.visibleCredit).map((image) => (
        <small key={image.source} className="image-credit">{image.credit}</small>
      ))}
      <ReferenceInfo label={description}>
        <ul>
          {images.map(({ title, kind, source, credit, target, license }) => (
            <li key={source ?? title}>
              <strong>{title}</strong>{kind && <span>{kind}</span>}
              {source ? <ReferenceLink href={source} target={target} rel={target ? 'noreferrer' : undefined}>{credit}</ReferenceLink> : <span>{credit}</span>}
              {license && <ReferenceLink href={license.url}>{license.name}</ReferenceLink>}
            </li>
          ))}
          {children}
        </ul>
      </ReferenceInfo>
    </div>
  );
}
