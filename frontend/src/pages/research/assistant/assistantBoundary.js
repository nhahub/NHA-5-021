import { missions, validIdentifier } from '../../exoplanets/catalogApi.js';
export { safeSourceUrl } from '../sourceContext.js';

export const questionLimit = 2000;

// Replace this boundary only after the service contract has been verified.
export const assistantService = {
  available: false,
  notice: 'The question-answering service is unavailable. You can prepare a question here for this visit.',
};

export function readAssistantContext(params) {
  const [question] = params.getAll('question');
  const [id] = params.getAll('id');
  const [mission] = params.getAll('mission');
  const draft = params.getAll('question').length === 1 && question.length <= questionLimit ? question.trim() : '';
  const candidate = params.getAll('id').length === 1 && params.getAll('mission').length === 1 &&
    validIdentifier(id) && missions.includes(mission) ? { id, mission } : null;
  return { draft, candidate };
}

export function evidenceIndex(entries, prefix) {
  const records = new Map();
  const duplicates = new Set();
  for (const entry of entries) {
    if (typeof entry?.id !== 'string' || !entry.id.trim() || duplicates.has(entry.id)) continue;
    if (records.has(entry.id)) {
      records.delete(entry.id);
      duplicates.add(entry.id);
    } else {
      records.set(entry.id, entry);
    }
  }
  return new Map([...records].map(([id, entry], index) => [id, {
    ...entry,
    title: typeof entry.title === 'string' ? entry.title : '',
    anchor: `${prefix}-${index + 1}`,
    number: index + 1,
  }]));
}
