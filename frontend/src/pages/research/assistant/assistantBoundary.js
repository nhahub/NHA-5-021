import { missions, validIdentifier } from '../../exoplanets/catalogApi.js';
import { ApiError, apiFetch } from '../../../services/api.js';
import { safeSourceUrl } from '../sourceContext.js';
export { safeSourceUrl } from '../sourceContext.js';

export const questionLimit = 2000;
export const questionLength = (question) => Array.from(question.trim()).length;
const deadlineMs = 45000;
const invalidReply = 'The research service returned an invalid response. Try again.';

const displayText = (value) => typeof value === 'string' && value.trim() ? value : '';

export function normalizeAssistantReply(reply) {
  if (!displayText(reply?.model) || !displayText(reply.answer) || !Array.isArray(reply.citations)) {
    throw new Error(invalidReply);
  }
  const { model, status, answer } = reply;
  if (status === 'insufficient_evidence' && !reply.citations.length) {
    return { model, status, answer, citations: [] };
  }
  if (status !== 'answered' || !['source_excerpt', 'verified_generation'].includes(reply.answer_mode)) {
    throw new Error(invalidReply);
  }

  const distinct = new Map();
  for (const citation of reply.citations) {
    const { passage_id, document_id, title, quote, required_notice } = citation ?? {};
    if (![passage_id, document_id, title, quote, required_notice].every(displayText)) continue;
    if (!distinct.has(passage_id)) distinct.set(passage_id, {
      passageId: passage_id, documentId: document_id, title, excerpt: quote,
      institution: displayText(citation.institution), locator: displayText(citation.locator),
      url: safeSourceUrl(citation.source_url), licenseUrl: safeSourceUrl(citation.license_url),
      notice: required_notice,
    });
  }
  if (!distinct.size) {
    throw new Error('The answer could not be shown because the service returned no usable supporting evidence.');
  }
  const focus = displayText(reply.focus);
  return {
    model, status, answer, mode: reply.answer_mode,
    focus: [...distinct.values()].some(({ excerpt }) => excerpt.includes(focus)) ? focus : '',
    citations: [...distinct.values()],
    missingEvidence: distinct.size !== reply.citations.length,
  };
}

export async function askResearchQuestion(question, signal, history = []) {
  const length = questionLength(question);
  if (!length || length > questionLimit) {
    throw new Error('Enter a question between 1 and 2,000 characters.');
  }
  const timeout = AbortSignal.timeout(deadlineMs);
  try {
    const reply = await apiFetch(history.length ? '/research/conversations' : '/research/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-NVIP-Request': '1' },
      credentials: 'same-origin',
      body: JSON.stringify(history.length ? { question: question.trim(), history: history.slice(-4) } : { question: question.trim() }),
      signal: AbortSignal.any([signal, timeout]),
    });
    return normalizeAssistantReply(reply);
  } catch (error) {
    if (signal.aborted) throw error;
    if (timeout.aborted) throw new Error('The research request timed out. Try again in a moment.', { cause: error });
    if (!(error instanceof ApiError)) throw error;
    let message = invalidReply;
    if (!error.status || error.status >= 500 || error.status === 404) {
      message = 'The research assistant is unavailable. Check that the backend is running and its research model files are installed, then try again.';
    } else if (error.status === 401 || error.status === 403) {
      message = 'Sign in with a verified researcher account to ask a research question.';
    } else if (error.status === 429) {
      message = 'Another research question is running. Wait a moment, then try again.';
    } else if ([400, 413, 415].includes(error.status)) {
      message = 'The research service rejected the question. Edit it to between 1 and 2,000 characters and submit again.';
    }
    throw new Error(message, { cause: error });
  }
}

export function readAssistantContext(params) {
  const [question] = params.getAll('question');
  const [id] = params.getAll('id');
  const [mission] = params.getAll('mission');
  const draft = params.getAll('question').length === 1 && questionLength(question) <= questionLimit ? question.trim() : '';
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
  }]));
}
