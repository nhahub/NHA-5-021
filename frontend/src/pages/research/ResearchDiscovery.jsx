import { Link } from 'react-router-dom';
import { ArrowUpRight, BookOpen, ListFilter, MessageSquareText, Search, Telescope } from 'lucide-react';
import { Button, SectionHeading } from '../../components/common/primitives.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import { imagery } from '../public/imagery.js';
import './research.css';

const tools = [
  {
    key: 'assistant', title: 'Ask NVIP', Icon: MessageSquareText,
    status: 'Question answering pending',
    copy: 'The planned assistant will take scientific questions in everyday language and explain its answers with source excerpts and citations. Questions about NVIP workflows or individual analyses will need verified links to the relevant records.',
    action: 'Open Ask NVIP',
  },
  {
    key: 'literature', title: 'Scientific Literature', Icon: BookOpen,
    status: 'Reference corpus prepared · Search pending',
    copy: 'The prepared collection brings together curated scientific references, technical documents, and educational sources. Broader paper discovery depends on connecting a compatible publication provider.',
    action: 'Open Scientific Literature',
  },
];

const topics = [
  {
    title: 'Exoplanet detection', path: '/exoplanets',
    explorer: 'Find out how a dip in starlight can reveal a possible planet and why scientists look for further evidence.',
    researcher: 'Examine the distinction between transit-like signals, candidates, and confirmation.',
  },
  {
    title: 'Kepler and TESS observations', path: '/exoplanets/catalog',
    explorer: 'Compare how two missions record signals and why their catalog labels matter.',
    researcher: 'Inspect mission-specific source dispositions and transit measurements in the catalog.',
  },
  {
    title: 'Transit photometry', path: '/exoplanets/light-curves',
    explorer: 'Explore how brightness varies over time and what can cause a dip.',
    researcher: 'Inspect supplied photometry and evaluate normalization, phase folding, and uncertainty.',
  },
  {
    title: 'Earth observation and remote sensing', path: '/earth/gallery',
    explorer: 'See how images taken at different times help us ask what changed on Earth.',
    researcher: 'Review repeat-observation imagery, sensor context where available, and provenance.',
  },
  {
    title: 'Scientific data interpretation', path: '/earth/change-detection',
    explorer: 'Compare two images and learn what a model estimate can tell you about changes on the ground.',
    researcher: 'Interpret modeled change against comparable coverage, quality masks, and benchmark limitations.',
  },
];

const workflow = [
  { title: 'Question', detail: 'Define the observation or scientific claim you want to examine.', Icon: MessageSquareText },
  { title: 'Retrieve evidence', detail: 'Search approved references and relevant records once retrieval is available.', Icon: Search },
  { title: 'Examine sources', detail: 'Check the citation, method, date, and supporting passage.', Icon: ListFilter },
  { title: 'Interpret findings', detail: 'Explain what the evidence supports and identify what remains uncertain.', Icon: Telescope },
];

const questions = {
  explorer: ['Why can a star dim even when there is no planet?', 'How can two satellite images help us study change on Earth?'],
  researcher: ['What evidence distinguishes a transit candidate from a false positive?', 'How does joint coverage affect interpretation of a change estimate?'],
};

export default function ResearchDiscovery() {
  const { session, preview } = useAuth();
  const researcher = (session?.role ?? preview?.role) === 'researcher';
  const image = imagery.research;

  return (
    <div className="research-discovery" data-destination="research">
      <section className="research-hero" aria-labelledby="research-title">
        <img src={image.src} alt={image.alt} width={image.width} height={image.height} fetchPriority="high" />
        <div className="research-hero-content">
          <p className="research-label">Scientific destination 03 / Research Center</p>
          <h1 id="research-title">Every discovery begins with a question.</h1>
          <p>{researcher
            ? 'Investigate scientific questions, examine source evidence, and explore the relationships between observations, scientific literature, and analytical results.'
            : 'Follow your curiosity, explore scientific evidence, and discover how research helps us understand Earth and the worlds beyond it.'}</p>
          <div className="actions">
            <Button to="/research/assistant">Ask NVIP</Button>
            <Button to="/research/literature" variant="secondary">Explore scientific literature</Button>
          </div>
        </div>
        <p className="research-credit">{image.title} · {image.kind}<br /><a href={image.source}>{image.credit}</a></p>
      </section>

      <section aria-labelledby="research-tools-title">
        <SectionHeading id="research-tools-title" title="Research tools" />
        <div className="research-tools">
          {tools.map(({ key, title, Icon, status, copy, action }) => (
            <article key={key} className={'research-tool research-tool--' + key}>
              <Icon size={27} strokeWidth={1.5} aria-hidden="true" />
              <p className="research-label">{status}</p>
              <h3>{title}</h3>
              <p>{copy}</p>
              <Button to={'/research/' + key} variant="secondary">{action}</Button>
            </article>
          ))}
        </div>
      </section>

      <section className="research-topics" aria-labelledby="research-topics-title">
        <div>
          <SectionHeading id="research-topics-title" title="Find a question worth asking"
            description="Explore topics represented in the prepared corpus through NVIP’s existing scientific workspaces." />
          <aside className="research-questions" aria-labelledby="research-questions-title">
            <h3 id="research-questions-title">{researcher ? 'Investigation prompts' : 'Questions to explore'}</h3>
            <ul>{questions[researcher ? 'researcher' : 'explorer'].map((question) => <li key={question}>{question}</li>)}</ul>
          </aside>
        </div>
        <ul className="research-topic-list">
          {topics.map((topic) => (
            <li key={topic.path}>
              <Link to={topic.path}>
                <div><h3>{topic.title}</h3><p>{researcher ? topic.researcher : topic.explorer}</p></div>
                <ArrowUpRight size={20} aria-hidden="true" />
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section className="research-foundation" aria-labelledby="research-foundation-title">
        <div>
          <p className="research-label">Audited knowledge snapshot · 25 October 2026</p>
          <SectionHeading id="research-foundation-title" title="A foundation for cited research" />
          <p>Shahd’s prepared corpus includes NASA and W3C references on exoplanets, remote sensing, and related topics. The snapshot contains 21 evidence sources and two rights references. Its 711 records comprise 675 external excerpts, 16 project passages, 12 authored learning explanations, and eight navigation guides.</p>
          <p>Content acceptance and runtime evaluation remain pending. The stored validation report checks dataset integrity. The authored evaluation cases have no recorded model results.</p>
        </div>
        <dl className="research-counts">
          <div><dt>Reference files</dt><dd>23</dd></div>
          <div><dt>Knowledge records</dt><dd>711</dd></div>
          <div><dt>Authored evaluation cases</dt><dd>28</dd></div>
          <div><dt>Stored dataset checks passed</dt><dd>79</dd></div>
        </dl>
      </section>

      <section aria-labelledby="research-workflow-title">
        <SectionHeading id="research-workflow-title" title="From question to interpretation"
          description="The intended research workflow. Evidence retrieval and answer generation are pending backend integration." />
        <ol className="research-workflow">
          {workflow.map(({ title, detail, Icon }) => (
            <li key={title}><Icon size={23} strokeWidth={1.5} aria-hidden="true" /><h3>{title}</h3><p>{detail}</p></li>
          ))}
        </ol>
        <p className="research-integrity">Scientific answers require supporting evidence. When evidence is insufficient, the planned assistant should say so. Any generated explanation still needs scientific verification.</p>
        <Link to="/methodology">Behind the Science</Link>
      </section>
    </div>
  );
}
