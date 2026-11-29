export default function Logo({ iconOnly = false, fullName = false, size = 40 }) {
  return (
    <span className="brand">
      <img src={`${import.meta.env.BASE_URL}favicon.svg`} width={size} height={size}
        alt={iconOnly ? 'NVIP' : ''} />
      {!iconOnly && (
        <span className="brand-text">
          <strong>NVIP</strong>
          {fullName && <small>NASA Visual Intelligence Platform</small>}
        </span>
      )}
    </span>
  );
}
