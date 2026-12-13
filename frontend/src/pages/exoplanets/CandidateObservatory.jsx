import { useLocation, useParams, useSearchParams } from 'react-router-dom';
import { Button, EmptyState, LoadingState, ScientificNotice } from '../../components/common/primitives.jsx';
import WorkspaceSections from '../../components/common/WorkspaceSections.jsx';
import AccessLink from '../../features/access/AccessLink.jsx';
import { useResearcherPresentation } from './useResearcherPresentation.js';
import { candidatePath, catalogParams, lookupCandidate, missions, validIdentifier } from './catalogApi.js';
import { CatalogError, ScientificValue } from './ScientificValues.jsx';
import { propertyFields, transitFields } from './science.js';
import { useCatalogRequest } from './useCatalogRequest.js';
import './exoplanets.css';

const rubricComponents = [
  ['small_radius', 'Small radius'],
  ['moderate_irradiation', 'Moderate irradiation'],
  ['transit_depth', 'Transit depth'],
  ['host_brightness', 'Host brightness'],
];

function Measurements({ id, title, fields, record, guide }) {
  return (
    <section className="exo-block" id={id} tabIndex={-1} aria-labelledby={id + '-title'}>
      <h2 id={id + '-title'}>{title}</h2>
      <dl className="exo-measurements">
        {fields.map(({ key, label, unit, digits, detail }) => (
          <div key={key}>
            <dt>{label}</dt>
            <dd><ScientificValue value={record[key]} unit={unit} digits={digits} />{guide && <small>{detail}</small>}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function Priority({ record }) {
  const coverage = record.evidence_coverage;
  const percent = Number.isFinite(coverage) && coverage >= 0 && coverage <= 1 ? coverage * 100 : null;
  return (
    <section className="exo-block" id="candidate-priority" tabIndex={-1} aria-labelledby="candidate-priority-title">
      <h2 id="candidate-priority-title">Research priority</h2>
      <p>The research priority score is a provisional follow-up rubric based on available scientific measurements. It does not estimate the probability of habitability, planetary confirmation, or scientific discovery.</p>
      <dl className="exo-measurements">
        <div><dt>Returned category</dt><dd>{record.priority ?? 'Unavailable'}</dd></div>
        <div><dt>Rubric score</dt><dd><ScientificValue value={record.score} unit="/ 100" /></dd></div>
        <div><dt>Evidence coverage</dt><dd><ScientificValue value={percent} unit="%" />
          {percent !== null && percent < 100 && <small>Incomplete rubric evidence</small>}</dd></div>
        <div><dt>Method</dt><dd className="exo-code">{record.method ?? 'Unavailable'}</dd></div>
      </dl>
      <h3>Rubric components</h3>
      <dl className="exo-measurements">
        {rubricComponents.map(([key, label]) => (
          <div key={key}><dt>{label}</dt><dd><ScientificValue value={record.components?.[key]} unit="/ 100" /></dd></div>
        ))}
      </dl>
      {record.interpretation && <p className="exo-source">Service interpretation: {record.interpretation}</p>}
    </section>
  );
}

function ConfirmedContext({ context }) {
  return (
    <section className="exo-block">
      <h2>Confirmed-planet context</h2>
      <p>Optional contextual information from the supplied catalog. Cleaned values may include estimates or imputation.</p>
      <dl className="exo-measurements">
        <div><dt>Planet name</dt><dd>{context.planet_name ?? 'Unavailable'}</dd></div>
        <div><dt>Source</dt><dd>{context.source ?? 'Unavailable'}</dd></div>
        <div><dt>Distance</dt><dd><ScientificValue value={context.distance_pc} unit="parsecs" /></dd></div>
        <div><dt>Mass</dt><dd><ScientificValue value={context.mass_earth} unit="Earth masses" /></dd></div>
      </dl>
    </section>
  );
}

function CandidateProfile({ row }) {
  const researcher = useResearcherPresentation();
  const context = new URLSearchParams({ id: row.id, mission: row.mission });
  return (
    <>
      <dl className="exo-identity">
        <div><dt>Mission</dt><dd><span className="exo-mission">{row.mission}</span></dd></div>
        <div><dt>Source disposition</dt><dd><span className="exo-disposition">{row.disposition ?? 'Unavailable'}</span></dd></div>
      </dl>
      <WorkspaceSections label="Candidate measurements" sections={[
        ['candidate-transit', 'Transit measurements'], ['candidate-properties', 'Planet and host'],
        ['candidate-priority', 'Research priority'], ['candidate-tools', 'Analysis tools'],
      ]} />
      <ScientificNotice>
        {researcher ? 'Transit and host values are reported by the source release. Dispositions retain their mission-specific codes.'
          : 'A dip in starlight can have several causes. The source disposition shows how the mission catalog classified this record.'}
      </ScientificNotice>
      <div className="exo-measurement-grid">
        <Measurements id="candidate-transit" title="Transit measurements" fields={transitFields} record={row} guide />
        <Measurements id="candidate-properties" title="Planetary and stellar properties" fields={propertyFields} record={row} guide={!researcher} />
      </div>
      <p className="exo-source">Host magnitude is mission-native. Values from different passbands cannot be compared directly.</p>
      <Priority record={row} />
      {row.confirmed_planet_context && <ConfirmedContext context={row.confirmed_planet_context} />}
      <section className="exo-block" id="candidate-tools" tabIndex={-1} aria-labelledby="candidate-tools-title">
        <h2 id="candidate-tools-title">Continue investigating</h2>
        <p>The catalog does not yet link this record to a verified observation or light curve. Light Curve Lab supports independent CSV uploads and educational simulation. AI Analysis Lab can prefill available catalog measurements for your review.</p>
        <div className="actions">
          <AccessLink as={Button} to={`/exoplanets/light-curves?${context}`} variant="secondary">Light Curve Lab</AccessLink>
          <Button to={`/exoplanets/ai-lab?${context}`} variant="secondary">AI Analysis Lab</Button>
        </div>
      </section>
    </>
  );
}

function LookupMessage({ result, id }) {
  const { state } = useLocation();
  const ambiguous = result.state === 'ambiguous';
  const description = ambiguous
    ? 'More than one exact record matches this identifier. Choose a mission where available, or return to the catalog.'
    : result.capped
      ? 'The bounded catalog search could not resolve this identifier. A mission-specific link may help. The result limit prevents ruling out additional records.'
      : 'The catalog returned no exact identifier and mission match. Check the identifier or return to the catalog.';
  return (
    <EmptyState title={ambiguous ? 'Ambiguous candidate identifier' : 'Candidate lookup unresolved'} description={description}>
      {(result.choices.length > 1 || (!ambiguous && result.choices.length > 0)) && (
        <div className="actions">
          {result.choices.map((mission) => <Button key={mission} to={candidatePath(id, mission)} state={state}
            variant="secondary">Open {mission} record</Button>)}
        </div>
      )}
    </EmptyState>
  );
}

export default function CandidateObservatory() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const { state } = useLocation();
  const missionValues = params.getAll('mission');
  const mission = missionValues[0];
  const invalid = !validIdentifier(id) || missionValues.length > 1 || (missionValues.length === 1 && !missions.includes(mission));
  const query = invalid ? null : new URLSearchParams(mission ? { q: id, mission } : { q: id }).toString();
  const { data, error, loading, retry } = useCatalogRequest(lookupCandidate, query);
  const backParams = catalogParams(new URLSearchParams(state?.catalogQuery));
  const catalog = `/exoplanets/catalog${backParams.size ? `?${backParams}` : ''}`;

  return (
    <div className="exo-page" data-destination="exoplanets">
      <header className="exo-heading">
        <p className="exo-label">Candidate Observatory</p>
        <h1>{data?.row?.id ?? (invalid ? 'Candidate Observatory' : id)}</h1>
        <Button to={catalog} variant="secondary">Back to Catalog</Button>
      </header>
      {invalid && <EmptyState title="Invalid candidate link" description="Use a catalog identifier and, when supplied, a single supported mission (Kepler or TESS)." />}
      {loading && <LoadingState message="Looking up the candidate…" />}
      {error && <CatalogError error={error} retry={retry} />}
      {data && (data.state === 'found' ? <CandidateProfile row={data.row} /> : <LookupMessage result={data} id={id} />)}
    </div>
  );
}
