import { Link } from 'react-router-dom';

export default function PageShell({ title, description, destination, children }) {
  return (
    <div className="page-shell" data-destination={destination?.key}>
      <header className="page-heading">
        {destination && (
          <nav aria-label="Breadcrumb">
            <Link to={destination.path}>{destination.name}</Link>
          </nav>
        )}
        <h1>{title}</h1>
        <p>{description}</p>
      </header>
      {children}
    </div>
  );
}
