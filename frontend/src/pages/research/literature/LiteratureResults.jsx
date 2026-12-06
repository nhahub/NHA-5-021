import { BookOpen, Search } from 'lucide-react';
import { Button, EmptyState, ErrorState, LoadingState } from '../../../components/common/primitives.jsx';
import LiteratureSource from './LiteratureSource.jsx';

export default function LiteratureResults({
  status, notice, records = [], researcher, message, page, onCancel, onRetry, onPage,
}) {
  return (
    <section className="literature-panel literature-results" aria-labelledby="literature-results-title">
      <div className="literature-heading"><BookOpen size={21} aria-hidden="true" /><h2 id="literature-results-title">Search results</h2></div>
      {status === 'unavailable' && <div className="literature-status research-service-state">
        <h3>Retrieval unavailable</h3>
        <p id="literature-service-state" role="status">{notice} You can prepare a search draft for this visit.</p>
      </div>}
      {status === 'initial' && <div className="literature-status">
        <Search size={21} aria-hidden="true" /><p>Enter a topic or publication detail to search.</p>
      </div>}
      {status === 'empty' && <EmptyState title="No matching sources" description="Try a different term or identifier." />}
      {status === 'loading' && <div>
        <LoadingState message="Searching for sources…" />
        {onCancel && <Button variant="secondary" onClick={onCancel}>Cancel search</Button>}
      </div>}
      {status === 'error' && <ErrorState message={message} onRetry={onRetry} />}
      {status === 'limited' && <p className="literature-status" role="status">{message || 'The service returned an access limit.'}</p>}
      {status === 'success' && <>
        {records.map((record) => <LiteratureSource key={record.id} record={record} researcher={researcher} />)}
        {onPage && (page?.previous != null || page?.next != null) && <nav className="actions" aria-label="Search results pages">
          {page.previous != null && <Button variant="secondary" onClick={() => onPage(page.previous)}>Previous page</Button>}
          {page.next != null && <Button variant="secondary" onClick={() => onPage(page.next)}>Next page</Button>}
        </nav>}
      </>}
    </section>
  );
}
