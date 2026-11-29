import { Link } from 'react-router-dom';
import HeroSection from '../../components/common/HeroSection.jsx';
import { Button, Card, ScientificNotice, SectionHeading } from '../../components/common/primitives.jsx';
import { methodology } from '../../destinations.js';

export function Discovery({ destination }) {
  const tools = destination.tools?.filter(({ path }) => !path.includes(':'));
  return (
    <div className="frame discovery" data-destination={destination.key}>
      <HeroSection title={destination.name} description={destination.description}>
        <Button to="/hub" variant="secondary">All destinations</Button>
      </HeroSection>
      <section className="section" aria-labelledby="discovery-tools">
        <SectionHeading id="discovery-tools" title="Workspace tools" />
        {tools ? (
          <div className="two-column">
            {tools.map(({ path, name, description }) => (
              <Link to={`${destination.path}/${path}`} key={path} className="card tool-card">
                <h3>{name}</h3><p>{description}</p>
              </Link>
            ))}
          </div>
        ) : <ScientificNotice>Analytics workspaces will be connected when data services are available.</ScientificNotice>}
      </section>
    </div>
  );
}

export function Methodology() {
  return (
    <div className="frame discovery" data-destination={methodology.key}>
      <HeroSection title={methodology.name} description={methodology.description} />
      <section className="section" aria-labelledby="methods-title">
        <SectionHeading id="methods-title" title="Data and methods" />
        <Card><p>Dataset provenance, processing methods, and model limitations will be documented here as workspaces are integrated.</p></Card>
      </section>
    </div>
  );
}
