import './brand.css';

const base = import.meta.env.BASE_URL;

export default function Logo({ variant = 'compact', size = 38, monochrome = false, alt }) {
  const symbol = variant === 'symbol';
  const primary = variant === 'primary';
  const src = `${base}imagery/${primary ? 'nvip-lockup.webp' : 'nvip-wordmark.webp'}`;
  const label = alt ?? (symbol ? 'NVIP' : 'NVIP — NASA Visual Intelligence Platform');
  const height = primary ? size : Math.round(size * 0.92);

  return (
    <span className={`brand brand--${variant}${monochrome ? ' brand--monochrome' : ''}`}>
      <img
        className={`brand-image brand-image--${primary ? 'primary' : 'compact'}`}
        src={src}
        alt={label}
        width={primary ? 560 : 440}
        height={primary ? 235 : 164}
        style={{ '--brand-height': `${height}px` }}
        decoding="async"
      />
    </span>
  );
}
