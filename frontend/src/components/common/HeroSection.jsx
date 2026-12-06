export default function HeroSection({ title, eyebrow, description, media, decoration, footer, children }) {
  return (
    <section className={`hero ${media ? 'hero--landing' : ''}`}>
      {media}
      {decoration}
      <div className="hero-content">
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1>{title}</h1>
        <p className="hero-description">{description}</p>
        {children && <div className="actions">{children}</div>}
      </div>
      {footer}
    </section>
  );
}
