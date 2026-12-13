import { useCallback, useRef, useState } from 'react';
import { Activity, Cpu, Database, FileSpreadsheet, Globe2, Layers, Server, Sparkles } from 'lucide-react';
import { useReducedMotion } from '../../../features/accessibility/useReducedMotion.js';
import { useSceneActivity } from '../../../features/ambient/useSceneActivity.js';
import { useAudio } from '../../../features/audio/context.js';
import './pipeline.css';

const PIPELINE_DOMAINS = [
  {
    id: 'exoplanets',
    label: 'Exoplanet Catalogs',
    Icon: Sparkles,
    summary: 'NASA Exoplanet Archive KOI & TOI catalogs feed reproducible cohort snapshots, SVM training, and Azure SQL catalog lookup.',
    stages: [
      { title: 'Sources', detail: 'NASA KOI (9,564) & TOI (8,148)', badge: 'External archive', state: 'verified' },
      { title: 'Acquisition', detail: 'Canonical CSV capture & schema check', badge: 'Prepared input', state: 'verified' },
      { title: 'Bronze', detail: 'Original disposition & error bounds preserved', badge: 'Prepared input', state: 'verified' },
      { title: 'Silver', detail: 'Cleaned KOI/TOI & Planets (6,425)', badge: 'Prepared dataset', state: 'verified' },
      { title: 'Serving & Models', detail: 'Priority rubric (11,457) & RBF SVMs', badge: 'Server inference', state: 'verified' },
      { title: 'APIs & Snapshot', detail: '/api/catalog, /api/classify/* & snapshot.json', badge: 'Python + Vite', state: 'verified' },
      { title: 'Exploration UI', detail: 'Catalog, AI Lab & Scientific Analytics', badge: 'Interactive UI', state: 'verified' },
    ],
  },
  {
    id: 'lightcurves',
    label: 'Stellar Light Curves',
    Icon: Activity,
    summary: 'MAST Lightkurve photometry flows through Bronze target manifests and Silver detrending; user uploads run 100% browser-local.',
    stages: [
      { title: 'Sources', detail: 'NASA Kepler & TESS via MAST', badge: 'External archive', state: 'verified' },
      { title: 'Acquisition', detail: '1,000 planned stars & failure logs', badge: 'Prepared metadata', state: 'verified' },
      { title: 'Bronze', detail: 'targets.parquet (17,594) & raw flux', badge: 'Parquet', state: 'verified' },
      { title: 'Silver', detail: 'silver_signals.parquet (1,437 detrended)', badge: 'Parquet', state: 'verified' },
      { title: 'Gold Layer', detail: 'Gold light-curve directory unpopulated', badge: 'Incomplete / Local', state: 'incomplete' },
      { title: 'SQL & Workers', detail: 'science.LightCurveSignals & Web Workers', badge: 'Azure SQL + Browser', state: 'verified' },
      { title: 'Exploration UI', detail: 'Light Curve Lab (CSV/Parquet + Sonification)', badge: 'Browser-local', state: 'verified' },
    ],
  },
  {
    id: 'earth',
    label: 'Earth Observation',
    Icon: Globe2,
    summary: 'DynamicEarthNet and Landsat-SCD v2 pair catalogs drive spatial evaluation and ONNX change-detection serving.',
    stages: [
      { title: 'Sources', detail: 'DynamicEarthNet & Landsat-SCD archives', badge: 'Remote sensing', state: 'verified' },
      { title: 'Acquisition', detail: 'RGB frame checksums & scene pairing', badge: 'Prepared input', state: 'verified' },
      { title: 'Bronze', detail: 'Modis / Landsat-SCD raw manifests', badge: 'Prepared input', state: 'verified' },
      { title: 'Silver', detail: 'Spatial splits & overlap-buffer exclusion', badge: 'Prepared split', state: 'verified' },
      { title: 'Gold Indexes', detail: '900 DynamicEarthNet & 2,385 Landsat pairs', badge: 'Curated JSONL', state: 'verified' },
      { title: 'ONNX Serving', detail: 'v2 change models + registered/vegetation', badge: 'Server inference', state: 'verified' },
      { title: 'Exploration UI', detail: 'Satellite Gallery & Compare Images Lab', badge: 'Interactive UI', state: 'verified' },
    ],
  },
  {
    id: 'research',
    label: 'Research & Student AI',
    Icon: Database,
    summary: 'Curated NASA and W3C references are chunked into verifiable passages for grounded RAG retrieval and Crossref paper lookup.',
    stages: [
      { title: 'Sources', detail: '23 NASA, W3C & reference documents', badge: 'Curated sources', state: 'verified' },
      { title: 'Acquisition', detail: 'Raw HTML/PDF bytes & retrieval logs', badge: 'Prepared input', state: 'verified' },
      { title: 'Bronze', detail: 'Source manifest & SHA-256 checksums', badge: 'Prepared input', state: 'verified' },
      { title: 'Silver', detail: '711 knowledge records & locators', badge: 'Prepared JSONL', state: 'verified' },
      { title: 'Gold Bundle', detail: '567 eligible passages & 1,640 windows', badge: 'research-rag-v1', state: 'verified' },
      { title: 'APIs & SQL', detail: '/api/research/*, /api/student/* & rooms', badge: 'Python + Azure SQL', state: 'verified' },
      { title: 'Exploration UI', detail: 'Ask NVIP (Voice), Literature & Workspaces', badge: 'Interactive UI', state: 'verified' },
    ],
  },
  {
    id: 'spaceweather',
    label: 'Space Weather & NEOs',
    Icon: FileSpreadsheet,
    summary: 'Cleaned NASA DONKI solar flares and NeoWs asteroid close approaches plus browser-local CSV/Parquet uploads feed analytics.',
    stages: [
      { title: 'Sources', detail: 'NASA DONKI (GOES-P) & JPL NeoWs', badge: 'External archive', state: 'verified' },
      { title: 'Acquisition', detail: 'Raw flare logs & nested NeoWs JSON', badge: 'Prepared input', state: 'verified' },
      { title: 'Bronze', detail: 'DONKI.csv & NeoWs.csv archived', badge: 'Prepared input', state: 'verified' },
      { title: 'Silver', detail: 'Flattened 10 flares & 34 NEO approaches', badge: 'Cleaned CSV', state: 'verified' },
      { title: 'Snapshot Build', detail: 'Deterministic domains-snapshot.json', badge: 'Reproducible JSON', state: 'verified' },
      { title: 'Worker Engine', detail: 'Browser CSV & Parquet Web Workers', badge: 'Browser-local', state: 'verified' },
      { title: 'Exploration UI', detail: 'Scientific Analytics & Dashboard Builder', badge: 'Interactive UI', state: 'verified' },
    ],
  },
];

export default function AnimatedPipeline() {
  const [domainId, setDomainId] = useState('exoplanets');
  const [activeStage, setActiveStage] = useState(0);
  const [visible, setVisible] = useState(true);
  const container = useRef(null);
  const reduced = useReducedMotion();
  const { select } = useAudio();

  const sync = useCallback((isRunning) => setVisible(isRunning), []);
  useSceneActivity(container, sync);

  const domain = PIPELINE_DOMAINS.find((d) => d.id === domainId) ?? PIPELINE_DOMAINS[0];
  const animate = visible && !reduced;

  return (
    <section
      ref={container}
      className={`pipeline-visual${animate ? ' is-animating' : ''}`}
      aria-labelledby="animated-pipeline-title"
    >
      <div className="pipeline-visual-header">
        <div>
          <p className="pipeline-kicker"><Cpu size={15} aria-hidden="true" /> Conceptual Data Flow</p>
          <h3 id="animated-pipeline-title">Interactive Medallion &amp; Serving Pipeline</h3>
          <p className="methods-note">
            Conceptual architecture visualization illustrating NVIP’s implemented data engineering stages — not a live execution monitor.
          </p>
        </div>
        <div className="pipeline-domain-tabs" role="tablist" aria-label="Select data engineering domain">
          {PIPELINE_DOMAINS.map(({ id, label, Icon }) => {
            const selected = id === domainId;
            return (
              <button
                key={id}
                type="button"
                role="tab"
                data-own-audio=""
                aria-selected={selected}
                className={`pipeline-domain-tab${selected ? ' is-active' : ''}`}
                onClick={() => {
                  setDomainId(id);
                  setActiveStage(0);
                  void select();
                }}
              >
                <Icon size={15} aria-hidden="true" />
                <span>{label}</span>
              </button>
            );
          })}
        </div>
      </div>

      <p className="pipeline-summary">{domain.summary}</p>

      <div className="pipeline-track" role="list" aria-label={`${domain.label} pipeline stages`}>
        {domain.stages.map((stage, index) => {
          const isCurrent = activeStage === index;
          return (
            <div key={stage.title} role="listitem" className="pipeline-step-wrap">
              <button
                type="button"
                data-own-audio=""
                className={`pipeline-stage-card${isCurrent ? ' is-current' : ''}`}
                data-stage-state={stage.state}
                aria-pressed={isCurrent}
                onClick={() => { setActiveStage(index); void select(); }}
              >
                <span className="pipeline-step-index">0{index + 1}</span>
                <strong>{stage.title}</strong>
                <span className="pipeline-stage-detail">{stage.detail}</span>
                <span className="pipeline-stage-badge">{stage.badge}</span>
              </button>
              {index < domain.stages.length - 1 && (
                <div className="pipeline-connector" aria-hidden="true">
                  <svg viewBox="0 0 40 16" fill="none">
                    <path d="M2 8H36" stroke="currentColor" strokeOpacity="0.35" strokeWidth="1.5" strokeDasharray="3 3" />
                    <path d="M31 3L37 8L31 13" stroke="currentColor" strokeOpacity="0.7" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                    {animate && <circle className="pipeline-packet" r="2.6" cx="4" cy="8" style={{ animationDelay: `${index * 0.35}s` }} />}
                  </svg>
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="pipeline-boundary-legend" aria-label="Execution boundaries">
        <span><Layers size={14} aria-hidden="true" /> Prepared repository data &amp; snapshots</span>
        <span><Server size={14} aria-hidden="true" /> Python server inference &amp; Azure SQL</span>
        <span><Activity size={14} aria-hidden="true" /> Browser-local Web Workers (CSV &amp; Parquet)</span>
      </div>
    </section>
  );
}

