import { scrollSection } from '../../hooks/scrollSection.js';
import { ArrowUpRight, Cpu, Database, FlaskConical, Layers3, ShieldCheck } from 'lucide-react';
import { useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import AccessLink from '../../features/access/AccessLink.jsx';
import WorkspaceBanner from '../../components/common/WorkspaceBanner.jsx';
import { useAudio } from '../../features/audio/context.js';
import { useAuth } from '../../hooks/useAuth.js';
import { imagery } from '../public/imagery.js';
import { number } from '../analytics/analyticsData.js';
import { lightCurveFollowUp, snapshot } from './methodology/evidence.js';
import AnimatedPipeline from './methodology/AnimatedPipeline.jsx';
import { Architecture, DataCatalog, Pipeline } from './methodology/MethodologyExplorer.jsx';
import { MethodologyMethods } from './methodology/MethodologyMethods.jsx';
import './methodology/methodology.css';

const sections = [
  ['system-architecture', 'System Architecture', Cpu],
  ['data-pipeline', 'Data Engineering Pipeline', Layers3],
  ['scientific-data-catalog', 'Scientific Data & Databases', Database],
  ['ai-methodology', 'AI & Scientific Methodology', FlaskConical],
  ['scientific-integrity', 'Validation & Scientific Integrity', ShieldCheck],
];

export default function Methodology() {
  const { session } = useAuth();
  const { hash, search, state } = useLocation();
  const { onNavigationClick } = useAudio();
  const researcher = (session?.role) === 'researcher';

  useEffect(() => {
    const id = hash.slice(1);
    if (!sections.some(([section]) => section === id)) return;
    const target = document.getElementById(id);
    scrollSection(target);
  }, [hash]);

  return (
    <div className={session ? 'methodology methodology--workspace' : 'frame methodology'} data-destination="methodology">
      <WorkspaceBanner
        eyebrow="Technical Workspace · NVIP Engineering"
        title="Behind the Science"
        description="Every discovery has a story. Every insight has a pipeline. Trace how NVIP connects astronomical archives, Medallion data pipelines, Azure SQL services, AI inference, and browser-local analytics."
        image={imagery.saturnJewel}
        motif="orbital"
        actions={(
          <dl className="methods-overview-counts">
            {snapshot.catalogs.map(({ mission, records }) => (
              <div key={mission}><dt>{mission} catalog records</dt><dd>{number(records)}</dd></div>
            ))}
            <div><dt>DynamicEarthNet pairs</dt><dd>{number(snapshot.earth.dynamicEarthNet.pairs)}</dd></div>
            <div><dt>Curated knowledge</dt><dd>711</dd></div>
          </dl>
        )}
      />

      <div className="methods-workspace-shell">
        <aside className="methods-rail">
          <nav className="methods-nav" aria-label="Behind the Science sections">
            {sections.map(([id, title, Icon]) => (
              <Link
                key={id}
                to={{ hash: '#' + id, search }}
                state={state}
                className={hash === `#${id}` ? 'is-active' : undefined}
              >
                <Icon size={16} aria-hidden="true" />
                <span>{title}</span>
              </Link>
            ))}
          </nav>
        </aside>

        <div className="methods-content-stack">
          <section className="methods-section" id="system-architecture" aria-labelledby="architecture-heading" tabIndex={-1}>
            <h2 id="architecture-heading">System Architecture</h2>
            <p>Explore how reproducible snapshots, Python scientific endpoints, Azure SQL services, and browser-only CSV/Parquet workers divide responsibilities. Select any component to inspect its boundary.</p>
            <Architecture researcher={researcher} />
          </section>

          <section className="methods-section" id="data-pipeline" aria-labelledby="pipeline-heading" tabIndex={-1}>
            <h2 id="pipeline-heading">Data Engineering Pipeline</h2>
            <p>Acquisition preserves raw source arrivals, Bronze maintains immutable inputs, Silver normalizes and validates scientific fields, and Gold or serving layers deliver curated products where complete.</p>
            <AnimatedPipeline />
            <Pipeline researcher={researcher} />
            <div className="methods-panel">
              <h3>Light-curve coverage by entity</h3>
              <p>Signal identifiers, stellar targets, acquisition entries, processed metadata, and failure outcomes use separate denominators.</p>
              <dl className="methods-values methods-coverage">
                {snapshot.lightCurves.map(({ label, count }) => <div key={label}><dt>{label}</dt><dd>{number(count)}</dd></div>)}
                <div><dt>Recoveries among historical failure records</dt><dd>{lightCurveFollowUp.recovered}</dd></div>
                <div><dt>Historical no-data outcomes</dt><dd>{lightCurveFollowUp.noData}</dd></div>
              </dl>
              <p>Failure records reconcile with manifest entries via mission and star ID. The light-curve Gold serving directory remains empty; interactive uploads in Light Curve Lab process user CSV and Parquet files locally in the browser.</p>
            </div>
          </section>

          <section className="methods-section" id="scientific-data-catalog" aria-labelledby="data-catalog-heading" tabIndex={-1}>
            <h2 id="data-catalog-heading">Scientific Data &amp; Databases</h2>
            <p>Search the verified dataset inventory by domain, format, or field, and inspect how Azure SQL separates operational authentication, researcher collaboration, and scientific read views.</p>
            <div className="methods-card-grid">
              <article className="methods-panel">
                <h3>Azure SQL &amp; Identity Architecture</h3>
                <p>Browser authentication uses Managed Identity access to Azure SQL (<code>auth.Users</code>, <code>auth.PasswordCredentials</code>, <code>auth.UserSessions</code>) with PBKDF2-HMAC-SHA256 verification and HttpOnly session cookies.</p>
              </article>
              <article className="methods-panel">
                <h3>Scientific &amp; Collaboration Schemas</h3>
                <p>Researcher rooms persist in <code>research.Workspaces</code> and <code>research.Messages</code>, while exoplanet lookup and signal metadata read from <code>dbo.NVIPCatalogItems</code> and <code>science.*</code> views.</p>
              </article>
            </div>
            <DataCatalog researcher={researcher} />
            <div className="methods-links" data-own-audio="">
              <AccessLink to="/analytics/scientific" onClick={onNavigationClick}>Explore Scientific Analytics <ArrowUpRight aria-hidden="true" size={16} /></AccessLink>
              <Link to="/exoplanets/catalog" onClick={onNavigationClick}>Open Exoplanet Catalog <ArrowUpRight aria-hidden="true" size={16} /></Link>
            </div>
          </section>

          <section className="methods-section" id="ai-methodology" aria-labelledby="ai-methods-heading" tabIndex={-1}>
            <h2 id="ai-methods-heading">AI &amp; Scientific Methodology</h2>
            <p>Each model evaluation applies to a documented cohort and input contract. Priority scoring, browser profiling, and statistical summaries follow deterministic rules.</p>
            <MethodologyMethods researcher={researcher} />
            <div className="methods-links" data-own-audio="">
              <Link to="/exoplanets/ai-lab" onClick={onNavigationClick}>Open AI Analysis Lab <ArrowUpRight aria-hidden="true" size={16} /></Link>
              <Link to="/earth/change-detection" onClick={onNavigationClick}>Open Change Detection Lab <ArrowUpRight aria-hidden="true" size={16} /></Link>
              <Link to="/research/literature" onClick={onNavigationClick}>Open Scientific Literature <ArrowUpRight aria-hidden="true" size={16} /></Link>
            </div>
          </section>

          <section className="methods-section" id="scientific-integrity" aria-labelledby="integrity-heading" tabIndex={-1}>
            <h2 id="integrity-heading">Validation &amp; Scientific Integrity</h2>
            <div className="methods-card-grid">
              <article className="methods-panel">
                <h3>Trace sources and denominators</h3>
                <p>Provenance manifests track release dates and SHA-256 digests so aggregate counts remain reproducible. Catalog cohorts keep candidates and false positives distinct from confirmed planetary properties.</p>
              </article>
              <article className="methods-panel">
                <h3>Keep exclusions transparent</h3>
                <p>Blank cells, invalid numeric tokens, and screening exclusions are reported in separate partitions without silent imputation, so researchers always see qualifying record counts.</p>
              </article>
              <article className="methods-panel">
                <h3>Interpret predictions cautiously</h3>
                <p>Pearson correlation measures pairwise linear association, not causation. Model decision scores and predicted segmentation masks require independent scientific verification.</p>
              </article>
              <article className="methods-panel">
                <h3>Keep local uploads private</h3>
                <p>Dashboard Builder and Light Curve Lab process CSV and Parquet files inside browser Web Workers without transmitting uploaded user datasets to any server.</p>
              </article>
              {researcher && (
                <article className="methods-panel">
                  <h3>Reproduce the scientific snapshot</h3>
                  <p>Regenerate bounded scientific cohort statistics and SHA-256 provenance manifests from project datasets with <code>node frontend/scripts/generate-analytics-snapshot.mjs 2026-12-05</code>.</p>
                </article>
              )}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
