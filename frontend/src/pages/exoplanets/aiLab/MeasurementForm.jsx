import { useState } from 'react';
import { Button, FormField } from '../../../components/common/primitives.jsx';
import { missions } from '../catalogApi.js';
import { fieldValues, fieldsByMode, inputOrigin } from './contracts.js';
import { validateFields } from './validation.js';
import { useAnalysis } from './useAnalysis.js';
import AnalysisResult from './AnalysisResult.jsx';

export default function MeasurementForm({ mode, record, researcher }) {
  const baseline = fieldValues(mode, record);
  const [draft, setDraft] = useState(null);
  const [errors, setErrors] = useState({});
  const analysis = useAnalysis(mode);
  const values = draft ?? baseline;
  const origin = inputOrigin(values, baseline, record);
  const priority = mode === 'priority';

  function edit(key, value) {
    analysis.reset();
    setDraft({ ...values, [key]: value });
    setErrors({});
  }

  function run(event) {
    event.preventDefault();
    const checked = validateFields(mode, values);
    setErrors(checked.errors);
    if (Object.keys(checked.errors).length) return;
    const candidate = record ? { id: record.id, mission: record.mission, disposition: record.disposition } : null;
    if (!priority && origin === 'catalog-derived' && record.mission === 'Kepler') {
      if (record.disposition === 'CONFIRMED') candidate.reference_label = 'planet';
      if (record.disposition === 'FALSE POSITIVE') candidate.reference_label = 'not_planet';
    }
    analysis.submit(checked.payload, { input: checked.payload, origin, candidate });
  }

  return (
    <div className="analysis-workbench">
      <section className="analysis-panel" data-destination={priority ? 'analytics' : 'exoplanets'}>
        <h2>{priority ? 'Research Prioritization' : 'Transit Feature Classification'}</h2>
        <p>{priority ? 'Rank a target for follow-up using a deterministic rubric. Blank measurements remain unavailable. Host magnitude is mission-native and is not interchangeable between passbands.'
          : researcher ? 'Submit a mission, orbital period, duration and depth to the released tabular classifier.'
            : 'Estimate whether the supplied transit measurements look planet-like to the model. A brightness dip can have other causes.'}</p>
        {record && <p>Input origin: <strong>{origin}</strong>{origin === 'catalog-modified' && '. Edited inputs do not represent the original candidate measurements.'}</p>}
        <form onSubmit={run} noValidate className="analysis-stack">
          <div className="analysis-fields">
            <label className="field">Mission
              <select value={values.mission} aria-invalid={errors.mission ? true : undefined}
                aria-describedby={errors.mission ? 'analysis-mission-error' : undefined} onChange={(event) => edit('mission', event.target.value)}>
                <option value="">Select a mission</option>
                {missions.map((mission) => <option key={mission}>{mission}</option>)}
              </select>
              {errors.mission && <small id="analysis-mission-error" className="field-error">{errors.mission}</small>}
            </label>
            {fieldsByMode[mode].map(({ key, label, unit, detail }) => (
              <FormField key={key} id={`analysis-${key}`} label={`${label} (${unit})`}
                value={values[key]} inputMode="decimal" required={!priority} placeholder="Unavailable"
                error={errors[key]} hint={[priority && 'Optional', record && (values[key] !== baseline[key] ? 'Edited value' : baseline[key] && 'From catalog'), !researcher && detail].filter(Boolean).join(' · ') || undefined}
                onChange={(event) => edit(key, event.target.value)} />
            ))}
          </div>
          {Object.keys(errors).length > 0 && <p role="alert" className="analysis-error">Review the highlighted measurements before submitting.</p>}
          <div className="actions">
            <Button type="submit" disabled={analysis.pending}>{priority ? 'Analyze priority' : 'Analyze features'}</Button>
            {origin === 'catalog-modified' && <Button variant="secondary" onClick={() => {
              analysis.reset(); setDraft(null); setErrors({});
            }}>Restore catalog values</Button>}
            {analysis.pending && <Button variant="secondary" onClick={analysis.reset}>Cancel request</Button>}
          </div>
        </form>
      </section>
      <AnalysisResult analysis={analysis} />
    </div>
  );
}
