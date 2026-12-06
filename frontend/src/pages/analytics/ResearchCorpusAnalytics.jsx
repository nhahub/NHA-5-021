import { BookOpen, Database } from 'lucide-react';
import AnalyticsChart from './AnalyticsChart.jsx';
import { countSeries, number } from './analyticsData.js';

export default function ResearchCorpusAnalytics({ researchCorpus, snapshot, domains }) {
  const { catalogs, priority, lightCurves, earth, conventions } = snapshot;
  const { donki, neows, planets } = domains;

  const sources = [
    ...catalogs.map(({ source }) => source),
    planets.source,
    neows.source,
    donki.source,
    priority.source,
    priority.policySource,
    ...lightCurves.map(({ source }) => source),
    snapshot.lightCurveNotes,
    snapshot.exoplanetModels.source,
    ...Object.values(earth).map(({ source }) => source),
    ...earth.landsat.indexes,
    ...earth.dynamicEarthNet.indexes,
    earth.benchmark.report,
    earth.benchmark.manifest,
    earth.modelReleases.report,
    earth.modelReleases.evidence,
    ...earth.modelReleases.releases.flatMap(({ source, runtime }) => [source, runtime]),
    ...researchCorpus.sources,
    ...snapshot.references,
  ];

  const breakdownLabels = ['External reference passages', 'Project documentation passages', 'Curated educational passages'];
  const breakdownCounts = [
    researchCorpus.externalReferencePassages,
    researchCorpus.projectDocumentPassages,
    researchCorpus.curatedPassages,
  ];

  return (
    <>
      <section className="analytics-section" id="research-corpus" aria-labelledby="corpus-heading">
        <h2 id="corpus-heading"><BookOpen aria-hidden="true" size={23} /> Research Knowledge &amp; Student Corpus</h2>
        <p>
          Inventory of NVIP’s curated retrieval corpus (<code>{researchCorpus.version}</code>) used by Ask NVIP and
          Scientific Literature. Source lineage, retrieval windows, and verification bundles are tracked independently of
          observational catalogs.
        </p>

        <dl className="analytics-metrics">
          <div><dt>Reference source files</dt><dd>{number(researchCorpus.downloadedSources)}</dd></div>
          <div><dt>Total knowledge records</dt><dd>{number(researchCorpus.totalKnowledgeRecords)}</dd></div>
          <div><dt>Retrieval-eligible passages</dt><dd>{number(researchCorpus.retrievalEligiblePassages)}</dd></div>
          <div><dt>Indexed search windows</dt><dd>{number(researchCorpus.indexedSearchWindows)}</dd></div>
        </dl>

        <div className="analytics-route-grid">
          <AnalyticsChart
            title="Curated corpus composition"
            axis="Knowledge records"
            series={[countSeries('Knowledge corpus', breakdownLabels, breakdownCounts, researchCorpus.totalKnowledgeRecords, '--research')]}
          />
          <article className="analytics-route">
            <h3>Student &amp; simulator educational artifacts</h3>
            <dl className="analytics-metrics">
              <div><dt>Learning cards</dt><dd>{number(researchCorpus.studentLearningCards)}</dd></div>
              <div><dt>Navigation guides</dt><dd>{number(researchCorpus.navigationGuides)}</dd></div>
              <div><dt>Worked examples</dt><dd>{number(researchCorpus.workedExamples)}</dd></div>
              <div><dt>Evaluation QA cases</dt><dd>{number(researchCorpus.qaCases)}</dd></div>
            </dl>
          </article>
        </div>
      </section>

      <section className="analytics-section" id="analytics-provenance">
        <h2><Database aria-hidden="true" size={23} /> Provenance and methodology</h2>
        <p>Verified dataset snapshot · generated <time dateTime={snapshot.generatedOn}>{snapshot.generatedOn}</time>.</p>
        <p>{conventions.catalog} {conventions.limitations}</p>
        <p>Figures use verified repository artifacts. Live inference and synthetic examples belong to their respective labs. Descriptive cohorts cannot establish occurrence or discovery rates.</p>
        <details className="analytics-provenance">
          <summary>Repository sources, releases, and SHA-256 checksums</summary>
          <dl>{sources.map(({ path, sha256, releaseDate, checksumBasis }) => <div key={path}>
            <dt><code>{path}</code></dt>
            <dd>{releaseDate ? 'Source release ' + releaseDate : 'Source release date unavailable'}<br />
              <code>{sha256}</code>{checksumBasis && <> ({checksumBasis})</>}</dd>
          </div>)}</dl>
        </details>
      </section>
    </>
  );
}

