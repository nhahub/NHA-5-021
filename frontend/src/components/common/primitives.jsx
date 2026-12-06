import { AlertCircle, Database, Info, LoaderCircle } from 'lucide-react';
import AccessLink from '../../features/access/AccessLink.jsx';

export function Button({ to, variant = 'primary', className = '', children, type = 'button', ...props }) {
  const classes = `button button--${variant} ${className}`;
  if (to) return <AccessLink to={to} className={classes} {...props}>{children}</AccessLink>;
  return <button type={type} className={classes} {...props}>{children}</button>;
}

export function Card({ as: Element = 'article', className = '', children, ...props }) {
  return <Element className={`card ${className}`} {...props}>{children}</Element>;
}

export function SectionHeading({ id, title, description, tabIndex }) {
  return (
    <div className="section-heading">
      <h2 id={id} tabIndex={tabIndex}>{title}</h2>
      {description && <p>{description}</p>}
    </div>
  );
}

export function StatCard({ label, value, unit }) {
  return (
    <Card as="dl" className="stat-card">
      <dt>{label}</dt>
      <dd>{value}{unit && <small> {unit}</small>}</dd>
    </Card>
  );
}

export function FormField({ id, label, hint, error, ...inputProps }) {
  const descriptions = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ');
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input {...inputProps} id={id} aria-describedby={descriptions || undefined}
        aria-invalid={error ? true : undefined} />
      {hint && <small id={`${id}-hint`}>{hint}</small>}
      {error && <small className="field-error" id={`${id}-error`}>{error}</small>}
    </div>
  );
}

export function LoadingState({ message = 'Loading…' }) {
  return (
    <div className="state" role="status">
      <LoaderCircle className="spinner" aria-hidden="true" size={24} />
      <p>{message}</p>
    </div>
  );
}

export function EmptyState({ title = 'No results yet', description, children }) {
  return (
    <div className="state">
      <Database aria-hidden="true" size={24} />
      <h2>{title}</h2>
      {description && <p>{description}</p>}
      {children}
    </div>
  );
}

export function ErrorState({ message = 'Something went wrong.', onRetry }) {
  return (
    <div className="state state--error">
      <p role="alert"><AlertCircle aria-hidden="true" size={20} /> {message}</p>
      {onRetry && <Button variant="secondary" onClick={onRetry}>Try again</Button>}
    </div>
  );
}

export function ScientificNotice({ children }) {
  return (
    <aside className="notice" aria-label="Scientific notice">
      <Info size={20} aria-hidden="true" />
      <div>{children}</div>
    </aside>
  );
}
