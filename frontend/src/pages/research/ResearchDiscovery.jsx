import { Link } from 'react-router-dom';
import ReferenceLink from '../../components/common/ReferenceLink.jsx';
import { ArrowUpRight, BookOpen, ListFilter, MessageSquareText, Search, Telescope } from 'lucide-react';
import { Button, SectionHeading } from '../../components/common/primitives.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import { imagery } from '../public/imagery.js';
import './research.css';

const tools = [
  { key: 'workspaces', title: 'Research workspaces', Icon: MessageSquareText, status: 'Private discussions',
    copy: 'Create a workspace, invite a colleague and share observations and links.', action: 'Open research workspaces' },
  {
    key: 'assistant', title: 'Ask NVIP', Icon: MessageSquareText,
    status: 'Curated corpus question answering',
    copy: 'Ask a question or follow up on a topic. The assistant cites the public reference collection and identifies questions with insufficient evidence.',
    action: 'Open Ask NVIP',
  },
  {
    key: 'literature', title: 'Scientific Literature', Icon: BookOpen,
    status: 'Reference passages and paper search',
    copy: 'Search the project’s scientific reference passages or discover journal articles through Crossref and open their publication records.',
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
  const image = imagery.research;

  return (
    <div className="research-discovery" data-destination="research">
      <section className="research-hero observatory-intro" aria-labelledby="research-title">
        <img src={image.src} alt={image.alt} width={image.width} height={image.height} fetchPriority="high" />
        <div className="research-hero-content">
          <p className="research-label">Research Center</p>
          <h1 id="research-title">Every discovery begins with a question.</h1>
          <p>{researcher
            ? 'Investigate scientific questions, examine source evidence, and explore the relationships between observations, scientific literature, and analytical results.'
            : 'Start by asking a question about Earth or space. Ask NVIP draws on a public reference collection. Use Scientific Literature to find sources and open the original publications.'}</p>
          <div className="actions">
            <Button to="/research/assistant">Ask NVIP</Button>
            <Button to="/research/literature" variant="secondary">Explore scientific literature</Button>
            {researcher && <Button to="/research/workspaces" variant="secondary">Open research workspaces</Button>}
          </div>
        </div>
        <p className="research-credit">{image.title} · {image.kind}<br /><ReferenceLink href={image.source}>{image.credit}</ReferenceLink></p>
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
            <ul>{questions[researcher ? 'researcher' : 'explorer'].map((question) => <li key={question}>
              <Link to={{ pathname: '/research/assistant', search: new URLSearchParams({ question }).toString() }}>{question}</Link>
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
