import { useEffect, useMemo, useRef, useState } from 'react';
import { FileUp } from 'lucide-react';
import { Link } from 'react-router-dom';
import WorkspaceBanner from '../../components/common/WorkspaceBanner.jsx';
import WorkspaceSections from '../../components/common/WorkspaceSections.jsx';
import { Button } from '../../components/common/primitives.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import { useAudio } from '../../features/audio/context.js';
import { audioEvents } from '../../features/audio/tones.js';
import { ColumnSchema, DatasetPreview, DatasetSummary } from './builder/DatasetInspection.jsx';
import DashboardResults from './builder/DashboardResults.jsx';
import DashboardFilters from './builder/DashboardFilters.jsx';
import ChartManager from './builder/ChartManager.jsx';
import { addChart, columnNames, computationKey, moveChart, recommendedConfigs, removeChart } from './builder/chartConfig.js';
import { newCondition } from './builder/filters.js';
import { configurationJson, downloadLocal } from './builder/exports.js';
import { normalizeMissingTokens } from './builder/schema.js';
import { createWorkerController } from './builder/workerController.js';
import './analytics.css';
import './builder/builder.css';
import './builder/dashboard.css';

const idle = { phase: 'idle' };
const builderBannerImage = {
  src: `${import.meta.env.BASE_URL}imagery/hub-lunar-mosaic.webp`,
  width: 1024,
  height: 1024,
  title: 'LRO Moon Mosaic',
  kind: 'NASA Scientific Visualization Studio',
  credit: 'NASA SVS / LRO',
  source: 'https://svs.gsfc.nasa.gov/5001/',
};

export default function DashboardBuilder() {
  const { session } = useAuth();
  const researcher = (session?.role) === 'researcher';
  const { play } = useAudio();
  const [state, setState] = useState(idle);
  const [dataset, setDataset] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [configs, setConfigs] = useState(null);
  const [filters, setFilters] = useState([]);
  const [applied, setApplied] = useState([]);
  const [options, setOptions] = useState(null);
  const [aux, setAux] = useState(null);
  const [metadata, setMetadata] = useState({});
  const [overrides, setOverrides] = useState({});
  const [appliedTokens, setAppliedTokens] = useState([]);
  const [tokenDraft, setTokenDraft] = useState('');
  const input = useRef(null);
  const sequence = useRef(0);

  const [worker] = useState(() => createWorkerController(
    () => new Worker(new URL('./builder/dataset.worker.js', import.meta.url), { type: 'module' }),
    (update) => {
      if (update.operation === 'categories' || update.operation === 'csv') {
        setAux(update.phase === 'ready' ? null : { phase: update.phase, operation: update.operation, message: update.message });
        if (update.phase === 'ready' && update.operation === 'categories') setOptions({ ...update.options, request: update.settings });
        if (update.phase === 'ready' && update.operation === 'csv') save(update.csv, 'nvip-selected-rows.csv');
        return;
      }
      setAux(null);
      setState({ phase: update.phase, operation: update.operation, message: update.message });
      if (update.operation === 'analyze') {
        if (update.phase === 'ready') {
          setAnalysis({ result: update.analysis, revision: update.revision, profile: update.selectedProfile });
          setApplied(update.settings?.filters ?? []);
          setConfigs(update.settings?.charts ?? recommendedConfigs(update.analysis.charts, []));
          play(audioEvents.analysisComplete);
        } else setAnalysis(null);
        return;
      }
      setAnalysis(null);
      setOptions(null);
      if (update.phase === 'ready') {
        setDataset({ file: update.file, profile: update.profile });
        if (update.operation === 'import') play(audioEvents.analysisComplete);
      } else if (update.phase !== 'working' || update.operation === 'import') {
        setDataset(null);
      }
    },
  ));
  useEffect(() => () => worker.dispose(), [worker]);

  function clearOptions() {
    setOverrides({});
    setMetadata({});
    setTokenDraft('');
    setAppliedTokens([]);
    setFilters([]);
    setApplied([]);
    setConfigs(null);
    setOptions(null);
  }

  function chooseFile(files) {
    if (!files.length) return;
    clearOptions();
    if (files.length !== 1) worker.reject('Choose one CSV or Parquet file at a time.');
    else worker.importFile(files[0]);
  }

  function reset(phase) {
    worker.reset(phase);
    clearOptions();
    input.current?.focus();
  }

  function changeType(id, value) {
    const next = { ...overrides };
    if (value) next[id] = value;
    else delete next[id];
    setOverrides(next);
    worker.reprofile({ overrides: next, tokens: appliedTokens });
  }

  function applyMissingPolicy(event) {
    event.preventDefault();
    const tokens = normalizeMissingTokens(tokenDraft);
    setAppliedTokens(tokens);
    worker.reprofile({ overrides, tokens });
  }

  function changeMetadata(id, field, value) {
    setMetadata((current) => ({ ...current, [id]: { ...current[id], [field]: value } }));
  }

  function save(blob, name) {
    try {
      downloadLocal(blob, name);
    } catch {
      setAux({ phase: 'error', operation: 'csv', message: 'The browser could not start the download.' });
    }
  }

  function generate(nextFilters = applied, nextCharts = configs) {
    worker.analyze({ filters: nextFilters, charts: nextCharts });
  }

  function saveChart(next) {
    const prior = configs.find(({ id }) => id === next.id);
    const draft = configs.map((config) => config.id === next.id ? next : config);
    if (computationKey(prior) === computationKey(next)) setConfigs(draft);
    else generate(applied, draft);
  }

  const busy = state.phase === 'working';
  const refreshing = busy && state.operation === 'profile';
  const analyzing = busy && state.operation === 'analyze';
  const auxBusy = aux?.phase === 'working';
  const locked = busy || auxBusy;
  const selected = analysis?.profile ?? dataset?.profile;
  const names = useMemo(() => columnNames(dataset?.profile.columns ?? [], metadata), [dataset?.profile.columns, metadata]);

  return (
    <div className="analytics-workspace" data-destination="analytics">
      <WorkspaceBanner
        eyebrow="Analytics & Insights · Browser-Local Data Engineering"
        title="Intelligent Dashboard Builder"
        description={researcher
          ? 'Inspect CSV or Apache Parquet schema, missingness, and type compatibility in browser Web Workers before statistical analysis.'
          : 'Open a CSV or Apache Parquet dataset locally in your browser to inspect quality, filter cohorts, and build interactive Plotly visualizations.'}
        image={builderBannerImage}
        motif="grid"
        actions={<Link className="button button--secondary" to="/analytics/scientific">View Scientific Analytics</Link>}
      />

      <WorkspaceSections label="Dashboard workflow" sections={[
        ['dataset-import', 'Import'], ...(dataset ? [['dataset-overview', 'Profile'], ['dashboard-filters', 'Filter']] : []),
        ['dashboard-heading', 'Visualize'], ...(analysis && dataset ? [['dashboard-actions', 'Export']] : []),
      ]} />

      <section className="dataset-panel" aria-labelledby="dataset-import">
        <div className="dataset-section-title"><h2 id="dataset-import" tabIndex={-1}><FileUp aria-hidden="true" size={23} /> Load a CSV or Parquet file</h2>
          <p>Your file and results stay in this browser tab and are cleared when you leave the page.</p></div>
        <div className="dataset-drop" onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => { event.preventDefault(); chooseFile(event.dataTransfer.files); }}>
          <label htmlFor="builder-file">{dataset ? 'Replace CSV or Parquet file' : 'Choose or drop a CSV or Parquet file'}</label>
          <input ref={input} id="builder-file" type="file" accept=".csv,.parquet,text/csv" aria-describedby="builder-limits"
            onChange={(event) => { chooseFile(event.target.files); event.target.value = ''; }} />
          <p id="builder-limits">One UTF-8 CSV (up to 3 MiB) or Apache Parquet (up to 12 MiB), up to 25,000 decoded rows, 50 columns, 500,000 cells, and 8 KiB per field.</p>
        </div>
        <div className="dataset-status">
          <p role="status">{refreshing ? 'Updating the profile. The last completed profile is shown below.' :
            busy && !analyzing ? 'Reading and profiling dataset…' : state.phase === 'canceled' ? 'Processing canceled. Choose a file to begin again.' :
            dataset ? 'Dataset profile ready.' : state.phase === 'idle' ? 'Choose a file to begin.' : ''}</p>
          {state.phase === 'error' && state.operation !== 'analyze' && <p role="alert">{state.message}</p>}
          {(dataset || busy) && <div className="actions"><Button variant="secondary" onClick={() => reset(locked ? 'canceled' : 'idle')}>
            {locked ? (refreshing || analyzing || auxBusy) ? 'Cancel and clear dataset' : 'Cancel import' : 'Clear dataset'}
          </Button></div>}
        </div>
      </section>

      {dataset && <div className="dataset-results">
        <DatasetSummary file={dataset.file} profile={dataset.profile} />
        <section className="dataset-panel" aria-labelledby="dataset-quality">
          <h2 id="dataset-quality">Missing-value policy</h2>
          <p>Empty and whitespace-only cells are missing. Add literal tokens only if your dataset uses them for missing values.</p>
          <form className="dataset-policy" onSubmit={applyMissingPolicy}>
            <label>Additional missing tokens, one per line
              <textarea value={tokenDraft} rows={3} onChange={(event) => setTokenDraft(event.target.value)} />
            </label>
            <Button type="submit" variant="secondary">Apply missing tokens</Button>
          </form>
          <p>Matching is case-sensitive and ignores surrounding whitespace. Active tokens {appliedTokens.length ?
            appliedTokens.map((token) => <code key={token}>{JSON.stringify(token)} </code>) : 'none'}.</p>
          {researcher && <p>Missing and invalid classifications are exclusive. Invalid values are nonmissing cells incompatible with an active typed interpretation. Distinct counts compare raw spellings, and duplicate checks compare all original fields in order.</p>}
        </section>
        <ColumnSchema columns={dataset.profile.columns} overrides={overrides} metadata={metadata} onType={changeType} onMetadata={changeMetadata} />
        <details className="dataset-panel dashboard-original"><summary>Inspect original data preview</summary>
          <DatasetPreview profile={dataset.profile} metadata={metadata} />
        </details>
      </div>}

      {dataset && <DashboardFilters columns={dataset.profile.columns} metadata={metadata} drafts={filters} applied={applied} result={options} busy={locked}
        onAdd={() => setFilters([...filters, newCondition('condition-' + ++sequence.current, dataset.profile.columns[0])])}
        onChange={(id, changes) => setFilters(filters.map((filter) => filter.id === id ? { ...filter, ...changes } : filter))}
        onRemove={(id) => setFilters(filters.filter((filter) => filter.id !== id))}
        onApply={() => generate(filters)} onReset={() => { setFilters([]); setOptions(null); generate([]); }}
        lookup={worker.lookupCategories} />}
      {aux?.operation === 'categories' && <p role={aux.phase === 'error' ? 'alert' : 'status'}>{aux.message || 'Finding categories…'}</p>}

      <section className="dataset-panel" aria-labelledby="dashboard-heading">
        <h2 id="dashboard-heading" tabIndex={-1}>Generate dashboard</h2>
        <p>Generate descriptive statistics and rule-based chart recommendations from the current schema and missing-value policy.</p>
        <div className="actions"><Button disabled={!dataset || locked} onClick={() => generate()}>
          {analysis ? 'Regenerate dashboard' : 'Generate dashboard'}
        </Button></div>
        <p role="status">{analyzing ? 'Calculating statistics and preparing charts…' : analysis ? 'Dashboard ready.' :
          refreshing ? 'Wait for the updated profile, then generate a dashboard.' : dataset ? 'Generate a dashboard from this profile.' :
          'Dashboard generation becomes available after a CSV or Parquet file is profiled.'}</p>
        {state.phase === 'error' && state.operation === 'analyze' && <p role="alert">{state.message}</p>}
      </section>
      {analysis && dataset && <>
        <ChartManager configs={configs} columns={dataset.profile.columns} names={names} busy={locked}
          onAdd={(config) => generate(applied, addChart(configs, { ...config, id: 'chart-' + ++sequence.current }))}
          onSave={saveChart} onMove={(index, offset) => setConfigs(moveChart(configs, index, offset))}
          onRemove={(id) => setConfigs(removeChart(configs, id))} onRestore={() => generate(applied, null)} />
        <DashboardResults result={analysis.result} profile={selected} names={names} configs={configs} researcher={researcher} />
        <section className="dataset-panel" aria-labelledby="dashboard-actions">
          <h3 id="dashboard-actions" tabIndex={-1}>Selected cohort and downloads</h3>
          <p>{dataset.profile.records.toLocaleString()} original · {selected.records.toLocaleString()} selected · {(dataset.profile.records - selected.records).toLocaleString()} excluded</p>
          <p>CSV includes every selected record. Protective escaping may add an apostrophe to some fields. Spreadsheet apps may reinterpret zeros and large integers.</p>
          {!selected.records && <p>Select at least one record to export CSV.</p>}
          <div className="actions">
            <Button disabled={locked || selected.records === 0} onClick={() => worker.exportCsv(analysis.revision)}>
              {auxBusy && aux.operation === 'csv' ? 'Preparing CSV…' : 'Download selected CSV'}
            </Button>
            <Button variant="secondary" disabled={locked} onClick={() => save(new Blob([
              JSON.stringify(configurationJson(dataset.profile.columns, configs), null, 2) + '\n',
            ], { type: 'application/json' }), 'nvip-dashboard-config.json')}>Download configuration JSON</Button>
          </div>
          <p>Configuration contains positional column types and chart settings. Labels, titles, filters, source names, and results are excluded.</p>
          {aux?.operation === 'csv' && aux.phase === 'error' && <p role="alert">{aux.message}</p>}
        </section>
        {analysis.profile && selected.records > 0 && <details className="dataset-panel dashboard-original"><summary>Inspect selected source rows</summary>
          <DatasetPreview profile={selected} metadata={metadata} selected />
        </details>}
      </>}
    </div>
  );
}
