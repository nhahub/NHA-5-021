import { useState } from 'react';
import { useAudio } from '../../../features/audio/context.js';
import { number } from '../../analytics/analyticsData.js';
import { datasets, filterDatasets } from './evidence.js';
import { flows, nodes, otherNodes, pipelines, statuses } from './systems.js';

const domains = [...new Set(datasets.map(({ domain }) => domain))];
const formats = [...new Set(datasets.map(({ format }) => format))];

function Status({ id }) {
  return <span className="methods-status" data-status={id}>{statuses[id].label}</span>;
}

function NodeButton({ id, selected, onChoose }) {
  const [label, status] = nodes[id];
  return <button data-own-audio="" type="button" className="methods-node" aria-pressed={selected === id}
    aria-controls="methods-component-detail" onClick={() => onChoose(id)}>
    <strong>{label}</strong><Status id={status} />
  </button>;
}

export function Architecture({ researcher }) {
  const [selected, setSelected] = useState('sources');
  const { select } = useAudio();
  const [label, status, explanation, evidence] = nodes[selected];
  function choose(id) {
    if (id === selected) return;
    setSelected(id);
    void select();
  }

  return <>
    <dl className="methods-legend" aria-label="Architecture status legend">
      {Object.entries(statuses).map(([id, { description }]) => <div key={id}>
        <dt><Status id={id} /></dt><dd>{description}</dd>
      </div>)}
    </dl>
    <div className="methods-architecture">
      <div className="methods-flows">
        {flows.map(({ name, steps }) => <section key={name}>
          <h3>{name}</h3>
          <ol className="methods-flow" aria-label={name + ' flow'}>
            {steps.map((id) => <li key={id}><NodeButton id={id} selected={selected} onChoose={choose} /></li>)}
          </ol>
        </section>)}
      </div>
      <section className="methods-panel methods-component" id="methods-component-detail"
        aria-label="Selected architecture component" aria-live="polite" aria-atomic="true">
        <Status id={status} />
        <h3>{label}</h3>
        <p>{explanation}</p>
        {researcher && <p className="methods-note">{evidence}</p>}
      </section>
    </div>
    <section className="methods-adjacent">
      <h3>Related services and access</h3>
      <p>These components have different responsibilities. Only the flows above show verified data connections.</p>
      <ul className="methods-node-grid">{otherNodes.map((id) => <li key={id}><NodeButton id={id} selected={selected} onChoose={choose} /></li>)}</ul>
    </section>
    <details className="methods-disclosure">
      <summary>Read the full architecture as text</summary>
      <ol>{flows.map(({ name, text }) => <li key={name}><strong>{name}</strong><p>{text}</p></li>)}</ol>
      <dl className="methods-values">{Object.entries(nodes).map(([id, [name, nodeStatus, description, reference]]) => <div key={id}>
        <dt>{name} · {statuses[nodeStatus].label}</dt>
        <dd>{description}{researcher && <> {reference}</>}</dd>
      </div>)}</dl>
    </details>
  </>;
}

export function Pipeline({ researcher }) {
  const [domain, setDomain] = useState(0);
  const [stage, setStage] = useState(0);
  const { select } = useAudio();
  const { name, stages } = pipelines[domain];
  const [phase, status, title, description] = stages[stage];

  return <>
    <label className="methods-field methods-domain">Pipeline domain
      <select data-own-audio="" value={domain} onChange={(event) => {
        setDomain(Number(event.target.value));
        setStage(0);
        void select();
      }}>
        {pipelines.map(({ name: option }, index) => <option key={option} value={index}>{option}</option>)}
      </select>
    </label>
    <ol className="methods-flow methods-stages" aria-label={name + ' stages'}>
      {stages.map(([item, state], index) => <li key={item}>
        <button data-own-audio="" type="button" className="methods-node" aria-pressed={stage === index} aria-controls="methods-stage-detail" onClick={() => {
          if (stage === index) return;
          setStage(index);
          void select();
        }}><strong>{item}</strong><Status id={state} /></button>
      </li>)}
    </ol>
    <section className="methods-panel methods-stage-detail" id="methods-stage-detail"
      aria-label="Selected pipeline stage" aria-live="polite" aria-atomic="true">
      <Status id={status} />
      <h3>{phase} · {title}</h3>
      <p>{description}</p>
    </section>
    <details className="methods-disclosure" open={researcher}>
      <summary>Read all domain pipelines as text</summary>
      {pipelines.map(({ name: domainName, stages: entries }) => <div key={domainName}>
        <h3>{domainName}</h3>
        <ol>{entries.map(([item, state, output, text]) => <li key={item}>
          <strong>{item} · {output}</strong> <Status id={state} /><p>{text}</p>
        </li>)}</ol>
      </div>)}
    </details>
  </>;
}

export function DataCatalog({ researcher }) {
  const [query, setQuery] = useState('');
  const [domain, setDomain] = useState('');
  const [format, setFormat] = useState('');
  const { select } = useAudio();
  const results = filterDatasets(query, domain, format);
  function reset() {
    setQuery('');
    setDomain('');
    setFormat('');
    void select();
  }

  return <>
    <div className="methods-filter">
      <label className="methods-field">Search datasets <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} /></label>
      <label className="methods-field">Dataset domain
        <select data-own-audio="" value={domain} onChange={(event) => { setDomain(event.target.value); void select(); }}>
          <option value="">All domains</option>{domains.map((item) => <option key={item}>{item}</option>)}
        </select>
      </label>
      <label className="methods-field">File format
        <select data-own-audio="" value={format} onChange={(event) => { setFormat(event.target.value); void select(); }}>
          <option value="">All formats</option>{formats.map((item) => <option key={item}>{item}</option>)}
        </select>
      </label>
      <button data-own-audio="" className="button button--secondary" type="button" onClick={reset} disabled={!(query || domain || format)}>Clear dataset filters</button>
    </div>
    <p role="status">{results.length ? number(results.length) + ' of ' + number(datasets.length) + ' datasets' : 'No datasets match the current filters.'}</p>
    <ul className="methods-catalog-list">{results.map((entry) => <li key={entry.name}>
      <article className="methods-panel">
        <p className="methods-note">{entry.domain} · {entry.format} · Repository snapshot</p>
        <h3>{entry.name}</h3>
        <p>{entry.organization}</p>
        <dl className="methods-values">
          <div><dt>Records</dt><dd>{number(entry.count)}</dd></div>
          <div><dt>Record entity</dt><dd>{entry.entity}</dd></div>
          <div><dt>Pipeline product</dt><dd>{entry.stage}</dd></div>
        </dl>
        <p>{entry.limitation}</p>
        <details className="methods-disclosure">
          <summary>Fields and provenance</summary>
          <p>{entry.fields}</p>
          <p><code>{entry.source.path}</code></p>
          <p>{entry.source.releaseDate ? 'Source release ' + entry.source.releaseDate :
            entry.artifactDate ? 'Artifact evidence ' + entry.artifactDate :
              entry.version ? 'Artifact version ' + entry.version : 'Source date unavailable'}</p>
          {researcher && entry.source.sha256 && <p>SHA-256 <code>{entry.source.sha256}</code>
            {entry.source.checksumBasis && <> ({entry.source.checksumBasis})</>}</p>}
          {entry.reference && <p><a href={entry.reference}>Source documentation for {entry.name}</a></p>}
        </details>
      </article>
    </li>)}</ul>
  </>;
}
