import { useEffect, useMemo, useRef, useState } from 'react';
import { Button, FormField, LoadingState } from '../../../components/common/primitives.jsx';
import DataTable from '../../../components/common/DataTable.jsx';
import { maxBytes, maxParquetBytes, numberValue, suggestMapping, validateRows } from './csv.js';
import { isParquetName } from '../../../utils/parquetReader.js';
import { downloadCsv, photometryCsv } from './export.js';
import { displayPoints, medianFlux, phaseError, transformPoints } from './photometry.js';

import SonifiablePlot from './SonifiablePlot.jsx';
import Sonification from './Sonification.jsx';
const initialMetadata = { timeUnit: '', timeSystem: '', offset: '', fluxUnit: '' };
const columnRoles = { time: 'Time', flux: 'Flux', uncertainty: 'Flux uncertainty (optional)', quality: 'Quality flag (optional)' };
const metadataOptions = [
  ['timeUnit', 'Time unit', ['days', 'hours', 'seconds']],
  ['timeSystem', 'Time system', ['BJD (TDB)', 'BKJD (TDB)', 'BTJD (TDB)', 'JD (UTC)', 'MJD (UTC)', 'Relative time']],
  ['fluxUnit', 'Flux unit', ['electrons/s', 'counts/s', 'relative flux', 'ppm', 'magnitude']],
];

function DataPreview({ parsed }) {
  const formatLabel = parsed.format === 'parquet' ? 'Parquet' : 'CSV';
  return (
    <div className="exo-table-scroll" role="region" aria-label={`${formatLabel} preview`} tabIndex={0}>
      <table className="exo-table lc-preview">
        <caption>Parsed {formatLabel} preview · first {Math.min(4, parsed.rows.length)} records and up to 6 columns</caption>
        <thead><tr>{parsed.columns.slice(0, 6).map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
        <tbody>{parsed.rows.slice(0, 4).map((row, index) => (
          <tr key={index}>{parsed.columns.slice(0, 6).map((column, cell) => <td key={column}>{row[cell]?.slice(0, 140) || '—'}</td>)}</tr>
        ))}</tbody>
      </table>
    </div>
  );
}

function Analysis({ points, researcher, file, active, excluded }) {
  const [metadata, setMetadata] = useState(initialMetadata);
  const [view, setView] = useState('original');
  const [periodText, setPeriod] = useState('');
  const [epochText, setEpoch] = useState('');
  const [compatible, setCompatible] = useState(false);
  const [uncertainties, setUncertainties] = useState(false);
  const median = useMemo(() => medianFlux(points), [points]);
  const normalizationAllowed = median !== null && !['magnitude', 'ppm'].includes(metadata.fluxUnit);
  const period = numberValue(periodText);
  const epoch = numberValue(epochText);
  const offset = numberValue(metadata.offset);
  const invalidOffset = metadata.offset !== '' && offset === null;
  const basePhaseError = invalidOffset ? 'Enter a valid time reference offset or leave it unspecified.'
    : phaseError({ period, epoch, compatible }, metadata);
  const settings = { view, median, period, epoch };
  const transformed = useMemo(() => {
    if ((view === 'phase' && basePhaseError) || (view === 'normalized' && !normalizationAllowed)) return null;
    return transformPoints(points, { view, median, period, epoch });
  }, [points, view, median, period, epoch, basePhaseError, normalizationAllowed]);
  const invalidX = transformed?.some((point) => !Number.isFinite(point.x));
  const drawn = useMemo(() => transformed && !invalidX ? displayPoints(transformed) : null, [transformed, invalidX]);
  const tableRows = useMemo(() => transformed?.map((point) => [
    point.sourceRecord, point.x, point.y, point.error ?? 'Unavailable', point.quality ?? 'Unavailable',
  ]), [transformed]);
  const fluxRange = useMemo(() => transformed?.reduce(([min, max], { y }) =>
    [Math.min(min, y), Math.max(max, y)], [Infinity, -Infinity]), [transformed]);
  const hasUncertainty = points.some((point) => point.uncertainty !== null);
  const suppliedFlags = points.filter((point) => point.quality !== null);
  const flagExamples = [...new Set(suppliedFlags.map((point) => point.quality))].slice(0, 5);
  const qualityCount = suppliedFlags.length;
  const minTime = points.reduce((min, point) => Math.min(min, point.time), Infinity);
  const maxTime = points.reduce((max, point) => Math.max(max, point.time), -Infinity);
  const yLabel = view === 'normalized' ? 'Median-normalized flux (dimensionless)' : `Supplied flux (${metadata.fluxUnit || 'unit unspecified'})`;
  const xLabel = view === 'phase' ? 'Orbital phase (cycles)' : `Observation time (${metadata.timeUnit || 'unit unspecified'})`;

  function updateMetadata(key, value) {
    setMetadata({ ...metadata, [key]: value });
    if (key !== 'fluxUnit') setCompatible(false);
  }

  return (
    <>
      <div className="lc-controls">
        <label className="field">Analytical view
          <select value={view} onChange={(event) => setView(event.target.value)}>
            <option value="original">Original flux</option>
            <option value="normalized" disabled={!normalizationAllowed && view !== 'normalized'}>Normalized flux</option>
            <option value="phase">Phase-folded flux</option>
          </select>
        </label>
        {hasUncertainty && <label className="lc-check"><input type="checkbox" checked={uncertainties}
          onChange={(event) => setUncertainties(event.target.checked)} /> Show supplied uncertainties</label>}
      </div>
      <p>{normalizationAllowed
        ? 'Median normalization divides flux and its uncertainty by the positive median of valid fluxes. It does not detrend or calibrate the measurements.'
        : 'Median normalization is unavailable for the selected representation or because the median or scaled values are unsuitable.'}</p>
      {view === 'normalized' && metadata.fluxUnit === 'relative flux' && <p>This view rescales supplied relative flux by its median.</p>}
      {view === 'phase' && (
        <fieldset className="lc-fieldset">
          <legend>Phase-folding inputs</legend>
          <p>{researcher ? 'Cycle phase is centered in [−0.5, 0.5). Flux remains in its supplied representation.'
            : 'Folding aligns repeated cycles around a reference time you supply. It does not discover an orbital period.'}</p>
          <div className="lc-controls">
            <FormField id="lc-period" label={`Period (${metadata.timeUnit || 'select time unit'})`} inputMode="decimal"
              value={periodText} onChange={(event) => setPeriod(event.target.value)} />
            <FormField id="lc-epoch" label="Reference epoch" inputMode="decimal"
              value={epochText} onChange={(event) => setEpoch(event.target.value)} />
          </div>
          <label className="lc-check"><input type="checkbox" checked={compatible} onChange={(event) => setCompatible(event.target.checked)} />
            My period uses the observation time unit, and my epoch uses the same unit, time system and reference offset as the timestamps.</label>
          {(basePhaseError || invalidX) && <p role="status">{basePhaseError || 'These inputs produce a nonfinite phase.'}</p>}
        </fieldset>
      )}
      {drawn && (
        <section className="lc-observation-view" aria-labelledby="lc-active-chart">
          <h3 id="lc-active-chart">Light curve</h3>
          <p>Flux range in this view: {fluxRange[0]} to {fluxRange[1]}. {view === 'normalized' && <>Median used: {median}. </>}
            {view === 'phase' && <>Supplied period: {period} {metadata.timeUnit}. Reference epoch: {epoch} {metadata.timeUnit}. </>}
            {view === 'original' && 'The original flux values are displayed. '}</p>
          <SonifiablePlot points={drawn} xLabel={xLabel} yLabel={yLabel} uncertainties={uncertainties}
            sourcePoints={active && metadata.fluxUnit !== 'magnitude' ? transformed : null} phase={view === 'phase'} excluded={excluded}
            source={`Imported ${file?.format === 'parquet' ? 'Parquet' : 'CSV'} · ${view === 'original' ? 'original flux' : view === 'normalized' ? 'median-normalized flux' : 'phase-folded flux'}`}
            unavailable={metadata.fluxUnit === 'magnitude' ? 'Magnitude is an inverse brightness scale. Select flux measurements to sonify this curve.' : undefined}
            description={`User-provided data. Displaying ${drawn.length.toLocaleString()} of ${points.length.toLocaleString()} valid observations. ${drawn.length < points.length ? 'The plot samples flux extrema across sorted buckets. CSV exports retain every valid observation. ' : ''}Markers show individual measurements without connecting gaps.`} />
          <details className="lc-fieldset">
            <summary>View valid measurements</summary>
            <DataTable caption="Valid photometry measurements" headers={['Source record', xLabel, yLabel, 'Flux uncertainty', 'Quality flag']}
              rows={tableRows} tableClass="exo-table lc-preview" regionClass="exo-table-scroll" />
          </details>
        </section>
      )}
      {!drawn && <Sonification unavailable="Complete the current transformation to sonify this representation." />}
      <details className="lc-fieldset" open>
        <summary>Data provenance and measurement metadata</summary>
        <dl className="lc-metadata">
          <div><dt>Source</dt><dd>User-provided CSV</dd></div>
          <div><dt>File</dt><dd>{file.name} · {file.size.toLocaleString()} bytes</dd></div>
          <div><dt>Valid measurements</dt><dd>{points.length.toLocaleString()}</dd></div>
          <div><dt>Original time range</dt><dd>{minTime} to {maxTime}</dd></div>
          <div><dt>Uncertainty</dt><dd>{hasUncertainty ? 'Supplied for some or all rows' : 'Unavailable'}</dd></div>
          <div><dt>Quality flags</dt><dd>{qualityCount} supplied. No quality filter applied.
            {flagExamples.length > 0 && <> Examples: {flagExamples.map((flag) => flag.slice(0, 32)).join(', ')}.</>}</dd></div>
        </dl>
        <fieldset className="lc-fieldset">
          <legend>Timestamp and flux metadata</legend>
          <p>Declare the supplied metadata if known. These controls label the data and do not change its time scale or reference zero.</p>
          <div className="lc-controls">
            {metadataOptions.map(([key, label, choices]) => (
              <label className="field" key={key}>{label}
                <select value={metadata[key]} onChange={(event) => updateMetadata(key, event.target.value)}>
                  <option value="">Unspecified</option>
                  {choices.map((choice) => <option key={choice}>{choice}</option>)}
                </select>
              </label>
            ))}
            <FormField id="lc-offset" label="Time reference offset (days, optional)" inputMode="decimal"
              value={metadata.offset} error={invalidOffset ? 'Enter a finite offset.' : undefined}
              onChange={(event) => updateMetadata('offset', event.target.value)} />
          </div>
        </fieldset>
      </details>
      <div className="actions" role="group" aria-label="Photometry CSV exports">
        <Button variant="secondary" disabled={invalidOffset} onClick={() => downloadCsv('nvip-original-photometry.csv',
          photometryCsv(points, { ...metadata, offset }, { view: 'original' }))}>Download original valid CSV</Button>
        {view !== 'original' && <Button variant="secondary" disabled={!drawn || invalidOffset} onClick={() =>
          downloadCsv(`nvip-${view}-photometry.csv`, photometryCsv(transformed, { ...metadata, offset }, settings))}>
          Download transformed CSV
        </Button>}
      </div>
    </>
  );
}

export default function UploadPhotometry({ researcher, active }) {
  const [upload, setUpload] = useState(null);
  const [mapping, setMapping] = useState({});
  const [validated, setValidated] = useState(null);
  const [validationError, setValidationError] = useState('');
  const worker = useRef(null);
  const generation = useRef(0);
  const input = useRef(null);

  useEffect(() => () => { generation.current++; worker.current?.terminate(); }, []);

  function clear() {
    generation.current++;
    worker.current?.terminate();
    worker.current = null;
    if (input.current) input.current.value = '';
    setUpload(null);
    setValidated(null);
    setValidationError('');
  }

  async function load(file) {
    if (!file) return;
    clear();
    const current = generation.current;
    const parquet = isParquetName(file.name);
    const csv = /\.csv$/i.test(file.name);
    const info = { name: file.name, size: file.size, format: parquet ? 'parquet' : 'csv' };
    if ((!csv && !parquet) || !file.size || file.size > (parquet ? maxParquetBytes : maxBytes)) {
      setUpload({
        ...info,
        error: parquet
          ? 'Choose a nonempty Parquet file no larger than 12 MiB.'
          : 'Choose a nonempty CSV or Parquet file (CSV ≤ 3 MiB, Parquet ≤ 12 MiB).',
      });
      return;
    }
    setUpload({ ...info, loading: true });
    try {
      const payload = parquet ? { format: 'parquet', buffer: await file.arrayBuffer() } : { format: 'csv', text: await file.text() };
      if (generation.current !== current) return;
      const parser = new Worker(new URL('./csv.worker.js', import.meta.url), { type: 'module' });
      worker.current = parser;
      function finish(result) {
        parser.terminate();
        if (generation.current !== current) return;
        worker.current = null;
        setUpload({ ...info, ...result });
        if (result.result) setMapping(suggestMapping(result.result.columns));
      }
      parser.onmessage = (event) => finish(event.data);
      parser.onerror = () => finish({ error: `The ${parquet ? 'Parquet' : 'CSV'} file could not be parsed.` });
      if (parquet) parser.postMessage(payload, [payload.buffer]);
      else parser.postMessage(payload);
    } catch {
      if (generation.current === current) setUpload({ ...info, error: 'The file could not be read.' });
    }
  }

  function confirm(event) {
    event.preventDefault();
    try {
      setValidated(validateRows(upload.result, mapping));
      setValidationError('');
    } catch (error) {
      setValidated(null);
      setValidationError(error.message);
    }
  }

  const counts = validated?.counts;
  const excluded = counts ? counts.shape + counts.missing + counts.invalid : 0;
  const importStatus = validated ? `${validated.points.length.toLocaleString()} valid measurements. ${excluded.toLocaleString()} excluded.` :
    upload?.result && !validationError ? `${upload.result.rows.length.toLocaleString()} ${upload.format === 'parquet' ? 'Parquet' : 'CSV'} records parsed. Map columns to continue.` : '';
  return (
    <section className="lc-panel" aria-labelledby="lc-upload-title">
      <h2 id="lc-upload-title">Upload Your Own Light Curve</h2>
      <p>Choose a comma-separated CSV or Apache Parquet file with time and flux columns. Optional columns can carry uncertainty and quality flags. Limits are 3 MiB (CSV), 12 MiB (Parquet), and 25,000 nonblank decoded data records.</p>
      <p>Files stay in this browser tab. Refreshing clears the temporary upload. Supplied data are not independently verified.</p>
      {!researcher && <p>Each valid row pairs a timestamp with a brightness measurement. Confirm which columns represent those values before plotting.</p>}
      <div className="lc-drop" onDragOver={(event) => event.preventDefault()} onDrop={(event) => {
        event.preventDefault();
        load(event.dataTransfer.files[0]);
      }}>
        <label className="field">Choose or drop a CSV or Parquet file
          <input ref={input} type="file" accept=".csv,.parquet,text/csv" onChange={(event) => load(event.target.files[0])} />
        </label>
        {upload && <Button variant="secondary" onClick={clear}>Clear file</Button>}
      </div>
      <Button variant="secondary" onClick={() => downloadCsv('nvip-synthetic-csv-template.csv',
        'time,flux,flux_err,quality\r\n0,1.00,0.01,0\r\n1,0.98,0.01,0\r\n2,1.00,0.01,0\r\n')}>Download synthetic CSV template</Button>
      {upload && <p className="exo-code">{upload.name} · {upload.size.toLocaleString()} bytes</p>}
      {upload?.loading && <LoadingState message={`Parsing ${upload.format === 'parquet' ? 'Parquet' : 'CSV'} locally…`} />}
      <p className="sr-only" role="status" aria-atomic="true">{importStatus}</p>
      {upload?.error && <p role="alert" className="lc-error">{upload.error}</p>}
      {upload?.result && (
        <>
          <DataPreview parsed={upload.result} />
          <form className="lc-fieldset" onSubmit={confirm}>
            <h3>Map columns</h3>
            <div className="lc-controls">
              {Object.entries(columnRoles).map(([key, label]) => (
                <label className="field" key={key}>{label}
                  <select value={mapping[key] ?? ''} onChange={(event) => {
                    setMapping({ ...mapping, [key]: event.target.value });
                    setValidated(null);
                    setValidationError('');
                  }}>
                    <option value="">Choose column</option>
                    {upload.result.columns.map((column, index) => <option key={column} value={index}>{column}</option>)}
                  </select>
                </label>
              ))}
            </div>
            <Button type="submit">Apply mapping</Button>
          </form>
        </>
      )}
      {validationError && <p role="alert" className="lc-error">{validationError}</p>}
      {validated && (
        <>
          <p>{validated.points.length.toLocaleString()} valid · {excluded.toLocaleString()} excluded.
            Malformed width: {counts.shape}. Missing time or flux: {counts.missing}. Invalid time or flux: {counts.invalid}.
            Invalid uncertainty ignored: {counts.uncertainty}. Duplicate timestamps retained: {counts.duplicates}.</p>
          {validated.points.length ? <Analysis points={validated.points} file={upload} researcher={researcher} active={active} excluded={excluded} />
            : <p role="alert" className="lc-error">No valid observations remain. Check the mapping or choose another file.</p>}
        </>
      )}
      {!validated?.points.length && <Sonification />}
    </section>
  );
}
