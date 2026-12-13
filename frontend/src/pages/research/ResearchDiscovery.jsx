import { Link } from 'react-router-dom';
import ReferenceLink from '../../components/common/ReferenceLink.jsx';
import { ArrowUpRight, BookOpen, ListFilter, MessageSquareText, Search, Telescope } from 'lucide-react';
import { Button, SectionHeading } from '../../components/common/primitives.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import { imagery } from '../public/imagery.js';
import './research.css';

const researcherTools = [
  {
    key: 'assistant', title: 'Ask NVIP (Researcher RAG)', Icon: MessageSquareText,
    status: 'Curated RAG & source paper viewer',
    copy: 'Ask research questions over the curated reference corpus, inspect insufficient-evidence limits, and click source buttons to open cited papers.',
    action: 'Open Researcher RAG',
  },
  {
    key: 'literature', title: 'Scientific Literature', Icon: BookOpen,
    status: 'Reference passages and paper search',
    copy: 'Search the project’s scientific reference passages or discover journal articles through Crossref and open their publication records.',
    action: 'Open Scientific Literature',
  },
  {
    key: 'workspaces', title: 'Research workspaces', Icon: Telescope, status: 'Private discussions',
    copy: 'Create a workspace, invite a colleague and share observations and links.', action: 'Open research workspaces',
  },
];

const studentTools = [
  {
    key: 'student', title: 'Student Learning Cards & Mission Sim', Icon: BookOpen,
    status: 'Learning cards & space mission app',
    copy: 'Explore Student Learning Cards and enter a simulated space mission to decide which elements astronauts bring and use.',
    action: 'Open Student Cards & Mission',
  },
  {
    key: 'literature', title: 'Reference library', Icon: Search,
    status: 'Curated scientific references',
    copy: 'Read the original sources for space and Earth science concepts.',
    action: 'Browse references',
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
  { title: 'Retrieve evidence', detail: 'Submit the question in Ask NVIP to find candidate passages in the Gold reference collection.', Icon: Search },
  { title: 'Examine sources', detail: 'Check the citation, method, date, and supporting passage.', Icon: ListFilter },
  { title: 'Interpret findings', detail: 'Explain what the evidence supports and identify what remains uncertain.', Icon: Telescope },
];

const questions = {
  explorer: ['What does the term exoplanet mean?', 'What is remote sensing?'],
  researcher: ["What does a star's brightness plotted against time let a transit observer see?", 'How does the International Space Station reclaim water from the cabin air?'],
};

export default function ResearchDiscovery() {
  const { session } = useAuth();
  const researcher = (session?.role) === 'researcher';
  const activeTools = researcher ? researcherTools : studentTools;
  const image = imagery.research;

  return (
    <div className="research-discovery" data-destination="research">
      <section className="research-hero observatory-intro" aria-labelledby="research-title">
        <img src={image.src} alt={image.alt} width={image.width} height={image.height} fetchPriority="high" />
        <div className="research-hero-content">
          <p className="research-label">Research Center</p>
          <h1 id="research-title">Every discovery begins with a question.</h1>
          <p>{researcher
            ? 'Investigate scientific questions with RAG source paper drawers, search peer-reviewed literature, and collaborate inside private workspaces.'
            : 'Learn through interactive Student Learning Cards and space mission applications, or ask guided scientific questions.'}</p>
          <div className="actions">
            {researcher ? (
              <>
                <Button to="/research/assistant">Ask NVIP (RAG)</Button>
                <Button to="/research/literature" variant="secondary">Explore scientific literature</Button>
                <Button to="/research/workspaces" variant="secondary">Open research workspaces</Button>
              </>
            ) : (
              <>
                <Button to="/research/student">Learning Cards &amp; Mission App</Button>
                <Button to="/research/literature" variant="secondary">Browse references</Button>
              </>
            )}
          </div>
        </div>
        <p className="research-credit">{image.title} · {image.kind}<br /><ReferenceLink href={image.source}>{image.credit}</ReferenceLink></p>
      </section>

      <section aria-labelledby="research-tools-title">
        <SectionHeading id="research-tools-title" title={researcher ? 'Researcher tools & RAG' : 'Student cards, apps & exploration'} />
        <div className="research-tools">
          {activeTools.map(({ key, title, Icon, status, copy, action }) => (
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
            <ul>{questions[researcher ? 'researcher' : 'explorer'].map((question) => <li key={question}>
              <Link to={{ pathname: researcher ? '/research/assistant' : '/research/student', search: new URLSearchParams({ question }).toString() }}>{question}</Link>
            </li>)}</ul>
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
          <p className="research-label">Gold research snapshot · November 2026</p>
          <SectionHeading id="research-foundation-title" title="A foundation for cited research" />
          <p>Shahd’s Gold corpus includes NASA and W3C references on exoplanets, mission systems, remote sensing, and related topics. The assistant searches passages whose text and source lineage were checked during preparation.</p>
          <p>The team’s benchmark measured answer quality separately from dataset integrity. Review the quoted evidence before relying on a response.</p>
        </div>
        <dl className="research-counts">
          <div><dt>Indexed reference documents</dt><dd>23</dd></div>
          <div><dt>Gold research passages</dt><dd>669</dd></div>
          <div><dt>Passages eligible for retrieval</dt><dd>567</dd></div>
          <div><dt>Indexed search windows</dt><dd>1,640</dd></div>
        </dl>
      </section>

      <section aria-labelledby="research-workflow-title">
        <SectionHeading id="research-workflow-title" title="From question to interpretation"
          description="Ask a question about the curated collection and inspect the source returned with the answer." />
        <ol className="research-workflow">
          {workflow.map(({ title, detail, Icon }) => (
            <li key={title}><Icon size={23} strokeWidth={1.5} aria-hidden="true" /><h3>{title}</h3><p>{detail}</p></li>
          ))}
        </ol>
        <p className="research-integrity">When evidence is insufficient, Ask NVIP reports that limit. Check whether the cited passage supports the answer. Scientific Literature remains a separate workspace for reference and publication workflows.</p>
        <Link to="/methodology">Behind the Science</Link>
      </section>
    </div>
  );
}
