import { AlertTriangle, CheckCircle2, Rocket, ShieldAlert } from 'lucide-react';
import { Button, ErrorState, LoadingState } from '../../../components/common/primitives.jsx';
import { foodProfileOptions, waterProfileOptions } from './studentBoundary.js';

const priorityLabels = {
  required: 'Required',
  recommended_for_eva: 'EVA',
  conditional: 'Conditional',
  trap_misconception: 'Concept Check',
};

function formatAmount(value, unit) {
  if (value && typeof value === 'object') {
    return `${value.min}–${value.max} ${unit}`;
  }
  return `${value} ${unit}`;
}

export default function MissionRealityPanel({
  scenarios,
  elements,
  nonAdditiveRules,
  missionState,
  onChangeState,
  simulationResult,
  simulationBusy,
  simulationError,
  onRunSimulation,
  onAskAboutMission,
}) {
  const activeScenario = scenarios.find((sc) => sc.scenario_id === missionState.scenario_id) || scenarios[0];
  const selectedSet = new Set(missionState.selected_elements || []);

  function selectScenario(nextId) {
    const scenario = scenarios.find((sc) => sc.scenario_id === nextId);
    if (!scenario) return;
    onChangeState({
      ...scenario.default_inputs,
      scenario_id: scenario.scenario_id,
      selected_elements: [...(scenario.required_elements || [])],
    });
  }

  function toggleElement(elementId) {
    const next = selectedSet.has(elementId)
      ? (missionState.selected_elements || []).filter((id) => id !== elementId)
      : [...(missionState.selected_elements || []), elementId];
    onChangeState({ ...missionState, selected_elements: next });
  }

  return (
    <div className="student-main">
      <section className="student-panel" aria-labelledby="sim-reality-title">
        <div className="student-panel-title">
          <Rocket size={20} aria-hidden="true" />
          <h2 id="sim-reality-title">Space Mission Simulation — What to Bring &amp; Use</h2>
        </div>
        <p>
          {activeScenario?.brief ||
            'Step into a simulated space mission, pick the elements astronauts must bring and use, and inspect NASA source-grounded calculations.'}
        </p>

        <form
          id="mission-supplies" className="sim-controls"
          onSubmit={(event) => {
            event.preventDefault();
            onRunSimulation();
          }}
        >
          <div className="sim-control-wide">
            <label htmlFor="sim-scenario">Mission scenario</label>
            <select
              id="sim-scenario"
              value={missionState.scenario_id}
              onChange={(event) => selectScenario(event.target.value)}
            >
              {scenarios.map((sc) => (
                <option key={sc.scenario_id} value={sc.scenario_id}>
                  {sc.title}
                </option>
              ))}
            </select>
            {activeScenario && <p className="student-note">{activeScenario.environment}</p>}
          </div>

          <div>
            <label htmlFor="sim-crew">Crewmembers (1–12)</label>
            <input
              id="sim-crew"
              type="number"
              min={1}
              max={12}
              value={missionState.crewmembers}
              onChange={(event) =>
                onChangeState({
                  ...missionState,
                  crewmembers: Math.max(1, Math.min(12, Number(event.target.value) || 1)),
                })
              }
            />
          </div>

          <div>
            <label htmlFor="sim-days">Mission duration in days (1–180)</label>
            <input
              id="sim-days"
              type="number"
              min={1}
              max={180}
              value={missionState.duration_days}
              onChange={(event) =>
                onChangeState({
                  ...missionState,
                  duration_days: Math.max(1, Math.min(180, Number(event.target.value) || 1)),
                })
              }
            />
          </div>

          <div>
            <label htmlFor="sim-eva">EVA crewmember-hours (0–500)</label>
            <input
              id="sim-eva"
              type="number"
              min={0}
              max={500}
              step="0.5"
              value={missionState.eva_crewmember_hours}
              onChange={(event) =>
                onChangeState({
                  ...missionState,
                  supplies: {},
                  eva_crewmember_hours: Math.max(0, Math.min(500, Number(event.target.value) || 0)),
                })
              }
            />
          </div>

          <div>
            <label htmlFor="sim-reserve">Optional reserve fraction (0.00–1.00)</label>
            <input
              id="sim-reserve"
              type="number"
              min={0}
              max={1}
              step="0.05"
              value={missionState.reserve_fraction}
              onChange={(event) =>
                onChangeState({
                  ...missionState,
                  reserve_fraction: Math.max(0, Math.min(1, Number(event.target.value) || 0)),
                })
              }
            />
          </div>

          <div>
            <label htmlFor="sim-water-profile">Water reference profile (non-additive)</label>
            <select
              id="sim-water-profile"
              value={missionState.water_profile}
              onChange={(event) => onChangeState({ ...missionState, supplies: {}, water_profile: event.target.value })}
            >
              {waterProfileOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="sim-food-profile">Food reference profile (non-additive)</label>
            <select
              id="sim-food-profile"
              value={missionState.food_profile}
              onChange={(event) => onChangeState({ ...missionState, supplies: {}, food_profile: event.target.value })}
            >
              {foodProfileOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="sim-control-wide">
            <h3>Select Mission Elements to Bring</h3>
            <p className="student-note">
              Inspect what each element provides, what astronauts use it for, and any missing assumptions before running your simulation.
            </p>
            <ul className="sim-element-list">
              {elements.map((el) => {
                const checked = selectedSet.has(el.element_id);
                const checkboxId = `sim-el-${el.element_id}`;
                return (
                  <li key={el.element_id} className="sim-element-card">
                    <label htmlFor={checkboxId}>
                      <input
                        id={checkboxId}
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleElement(el.element_id)}
                      />
                      <div>
                        <strong>{el.name}</strong>{' '}
                        <span
                          className={
                            'student-badge' +
                            (el.bring_priority === 'trap_misconception' ? ' student-badge--warn' : '')
                          }
                        >
                          {priorityLabels[el.bring_priority] || el.bring_priority}
                        </span>
                        <p className="student-note">{el.summary}</p>
                      </div>
                    </label>
                    <p>
                      <strong>What to bring:</strong> {el.what_to_bring}
                    </p>
                    <p>
                      <strong>What to use it for:</strong> {el.what_to_use_it_for}
                    </p>
                    <p className="student-note">
                      <strong>Exclusions:</strong> {el.exclusions}
                    </p>
                  </li>
                );
              })}
            </ul>
          </div>

          <div className="sim-control-wide actions">
            <Button type="submit" disabled={simulationBusy}>
              Run mission simulation
            </Button>
            <Button variant="secondary" onClick={onAskAboutMission}>
              Ask Student Chatbot about this mission
            </Button>
          </div>
        </form>

        {nonAdditiveRules?.length > 0 && (
          <details>
            <summary>Profile separation rules (do not mix)</summary>
            <ul>
              {nonAdditiveRules.map((rule) => (
                <li key={rule}>{rule}</li>
              ))}
            </ul>
          </details>
        )}
      </section>

      {simulationBusy && <LoadingState message="Calculating mission consumables and kit coverage…" />}
      {simulationError && <ErrorState message={simulationError} onRetry={onRunSimulation} />}

      {simulationResult && (
        <section className="student-panel" aria-labelledby="sim-results-title">
          <div className="student-panel-title">
            {simulationResult.status === 'ready_for_review' || simulationResult.status === 'observatory_brief' ? (
              <CheckCircle2 size={20} aria-hidden="true" />
            ) : (
              <ShieldAlert size={20} aria-hidden="true" />
            )}
            <h2 id="sim-results-title">Simulation Report — {simulationResult.scenario_title}</h2>
          </div>

          {simulationResult.readiness && simulationResult.readiness.state !== 'not_applicable' && (
            <section aria-labelledby="resource-coverage-title">
              <h3 id="resource-coverage-title">Resource readiness</h3>
              <p>Enter the available supply or removal capacity in the unit shown. Run the calculation again after editing. Percentages use the requirement including reserve and the upper end of a reference range.</p>
              {simulationResult.readiness.resources.map((resource) => (
                <div key={resource.parameter_id}>
                  <label htmlFor={`supply-${resource.parameter_id}`}>
                    {resource.label} · available ({resource.unit})
                  </label>
                  <input id={`supply-${resource.parameter_id}`} type="number" step="any" min="0" max="1000000000000"
                    form="mission-supplies" value={missionState.supplies?.[resource.parameter_id]?.amount ?? ''}
                    disabled={!resource.packed}
                    onChange={(event) => {
                      const supplies = { ...missionState.supplies };
                      if (event.target.value === '') delete supplies[resource.parameter_id];
                      else supplies[resource.parameter_id] = { amount: Number(event.target.value), unit: resource.unit };
                      onChangeState({ ...missionState, supplies });
                    }} />
                  <p>Required with reserve: {formatAmount(resource.required_with_reserve, resource.unit)} ·
                    Last calculated coverage: {resource.coverage_percent == null ? 'Unknown' : `${resource.coverage_percent}%`}
                    {resource.state === 'shortage' && ' · Shortage'}
                    {resource.state === 'depends_on_profile_range' && ' · Depends on the reference range'}
                  </p>
                </div>
              ))}
              <Button type="submit" form="mission-supplies" disabled={simulationBusy}>Check available supplies</Button>
              <p role="status">Overall resource readiness: {simulationResult.readiness.state}.
                {simulationResult.readiness.limiting_resource && ` Limiting resource: ${simulationResult.readiness.resources.find(item => item.parameter_id === simulationResult.readiness.limiting_resource)?.label}.`}
                {simulationResult.readiness.unquantified_elements.length > 0 && ' Some essential equipment has no verified quantitative requirement.'}
              </p>
            </section>
          )}

          {simulationResult.warnings?.length > 0 && (
            <div className="sim-alert" role="status">
              {simulationResult.warnings.map((warning) => (
                <p key={warning}>
                  <AlertTriangle size={16} aria-hidden="true" /> {warning}
                </p>
              ))}
            </div>
          )}

          {simulationResult.missing_elements?.length > 0 && (
            <div className="student-subbox">
              <h3>Missing Essential Elements</h3>
              <ul>
                {simulationResult.missing_elements.map((item) => (
                  <li key={item.element_id}>
                    <strong>{item.name}:</strong> {item.why_needed}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div style={{ overflowX: 'auto' }}>
            <table className="sim-table">
              <thead>
                <tr>
                  <th scope="col">Resource</th>
                  <th scope="col">Formula</th>
                  <th scope="col">Baseline</th>
                  <th scope="col">With reserve</th>
                  <th scope="col">Source</th>
                </tr>
              </thead>
              <tbody>
                {simulationResult.calculations.map((row) => (
                  <tr key={row.parameter_id}>
                    <td>
                      <strong>{row.label}</strong>
                      <div className="student-note">{row.profile_id}</div>
                    </td>
                    <td>
                      <code>{row.formula}</code>
                    </td>
                    <td>{formatAmount(row.baseline_amount, row.unit)}</td>
                    <td>{formatAmount(row.total_with_reserve, row.unit)}</td>
                    <td>
                      {row.source_document_id} ({row.source_locator})
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {simulationResult.unresolved_inputs?.length > 0 && (
            <div className="student-subbox">
              <h3>Unresolved Mission Parameters (Explicitly Not Invented)</h3>
              <ul>
                {simulationResult.unresolved_inputs.map((entry) => (
                  <li key={entry.parameter}>
                    <code>{entry.parameter}</code>: <em>null</em> — {entry.reason}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <p className="student-note">{simulationResult.limitations}</p>
        </section>
      )}
    </div>
  );
}
