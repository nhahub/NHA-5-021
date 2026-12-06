import './brand.css';

export default function Logo({ variant = 'compact', size = 38, monochrome = false }) {
  const symbol = variant === 'symbol';
  return (
    <span className={`brand brand--${variant}${monochrome ? ' brand--monochrome' : ''}`}
      role={symbol ? 'img' : undefined} aria-label={symbol ? 'NVIP' : undefined}>
      <svg className="brand-mark" viewBox="0 0 160 160" width={size} height={size} aria-hidden="true" focusable="false">
        <ellipse className="brand-orbit-back" cx="80" cy="80" rx="74" ry="22" transform="rotate(-34 80 80)" />
        <path className="brand-orbit-front" d="M100 101 A74 22 0 0 1 9 85" transform="rotate(-34 80 80)" />
        <path className="brand-monogram" d="M46 118 V42 L114 118 V42" />
        <circle className="brand-body" cx="142" cy="39" r="7" />
      </svg>
      {!symbol && (
        <span className="brand-text">
          <strong>NVIP</strong>
          {variant === 'primary' && <small>NASA Visual Intelligence Platform</small>}
        </span>
      )}
    </span>
  );
}
