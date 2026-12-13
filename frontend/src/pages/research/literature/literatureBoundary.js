import { readSourceContext, safeSourceUrl } from '../sourceContext.js';

export const queryLimit = 500;

export const literatureModes = {
  reference: {
    title: 'NVIP Reference Library',
    description: 'A curated project collection of scientific references, technical documentation, educational materials, project documents, and source-grounded passages.',
    endpoint: '/research/knowledge',
  },
  publication: {
    title: 'Scientific Paper Search',
    description: 'A workspace for finding publications by topic, title, author, or identifier and examining their bibliographic records.',
    endpoint: '/research/papers',
  },
};

const metadataFields = [
  'id', 'title', 'institution', 'publicationDate', 'updatedDate', 'sourceType', 'venue', 'domain',
  'abstract', 'approvedSummary', 'identifier', 'documentId', 'provenance', 'approvedPassage', 'passageId', 'rights',
];
const cleanText = (value) => typeof value === 'string' ? value.trim() : '';

export function normalizeSource(raw) {
  const source = Object.fromEntries(metadataFields.map((key) => [key, cleanText(raw?.[key])]));
  const contextParams = new URLSearchParams();
  if (typeof raw?.publicContextId === 'string' && typeof raw?.kind === 'string') {
    contextParams.set('sourceKind', raw.kind);
    contextParams.set('sourceId', raw.publicContextId);
  }
  return {
    ...source,
    notices: Array.isArray(raw?.relation?.notices) ? raw.relation.notices
      .filter(n => typeof n?.doi === 'string' && /^10\.\d{4,9}\/[^\s<>]+$/i.test(n.doi) && cleanText(n.type))
      .map(n => ({doi: n.doi, type: cleanText(n.type)})) : [],
    authors: Array.isArray(raw?.authors) ? raw.authors.map(cleanText).filter(Boolean) : [],
    doi: /^10\.\d{4,9}\/\S+$/i.test(cleanText(raw?.doi)) ? cleanText(raw.doi) : '',
    url: safeSourceUrl(raw?.url),
    openAccess: typeof raw?.openAccess === 'boolean' ? raw.openAccess : null,
    context: readSourceContext(contextParams),
  };
}

export function bibliographicCitation(source) {
  const contributor = source.authors.join(', ') || source.institution;
  const year = /^(\d{4})(?:$|-\d{2}(?:-\d{2})?$)/.exec(source.publicationDate)?.[1];
  const locator = source.doi ? 'DOI ' + source.doi : source.url;
  if (!source.title || !contributor || !year || !locator) return '';
  return [contributor, '(' + year + ')', source.title, source.venue, locator].filter(Boolean).join('. ');
}

export function investigationPath(context) {
  if (!context) return null;
  const params = new URLSearchParams({ sourceKind: context.kind, sourceId: context.id });
  return readSourceContext(params) ? '/research/assistant?' + params : null;
}
