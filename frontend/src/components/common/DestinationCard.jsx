import { Link } from 'react-router-dom';

export default function DestinationCard({ destination, to = destination.path }) {
  const { key, Icon, name, description } = destination;
  return (
    <Link className="card destination-card" data-destination={key} to={to}>
      <span className="destination-art" aria-hidden="true"><Icon size={32} strokeWidth={1.3} /></span>
      <div className="destination-body"><h3>{name}</h3><p>{description}</p></div>
    </Link>
  );
}
