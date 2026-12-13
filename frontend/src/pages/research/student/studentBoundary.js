import { ApiError, apiFetch } from '../../../services/api.js';
import { safeSourceUrl } from '../sourceContext.js';

export { safeSourceUrl };

export const questionLimit = 2000;
export const questionLength = (question) => Array.from(String(question ?? '').trim()).length;

const deadlineMs = 30000;
const invalidReply = 'The student chatbot returned an invalid response. Try again.';

export const waterProfileOptions = [
  { value: 'water_brief_reference', label: 'NASA Water Tech Brief hydration minimum (2.5 L/crew/day)' },
  { value: 'early_planetary_water', label: 'BVAD Early Planetary Base total water (4.48 kg/crew/day)' },
  { value: 'bvad_nominal_iva', label: 'BVAD Nominal IVA potable water (3.217 kg/crew/day)' },
];

export const foodProfileOptions = [
  { value: 'bvad_nominal_iva', label: 'BVAD dry food solids (0.8 kg & 12.778 MJ/crew/day)' },
  { value: 'iss_packaged_food_reference', label: 'BVAD ISS packaged food range (1.83–2.39 kg/crew/day)' },
];

export const studentSuggestions = [
  'What elements do I need to bring and use for a 4-person 30-day lunar mission?',
  'What is a transit?',
  'How should I read a satellite image?',
  'Why can plants look red in a satellite image?',
  'Why do astronauts need a protected habitat on the Moon?',
  'Can I assume every Moon mission recaps 98% of its water?',
];

const displayText = (value) => (typeof value === 'string' && value.trim() ? value : '');

function normalizeCitations(list) {
  if (!Array.isArray(list)) return [];
  const seen = new Set();
  const out = [];
  for (const item of list) {
    if (!item || typeof item !== 'object') continue;
    const passageId = displayText(item.passage_id || item.passageId);
    const title = displayText(item.title);
    if (!passageId || !title || seen.has(passageId)) continue;
    seen.add(passageId);
    out.push({
      passageId,
      documentId: displayText(item.document_id || item.documentId),
      title,
      institution: displayText(item.institution),
      locator: displayText(item.locator),
      excerpt: displayText(item.quote || item.excerpt),
      url: safeSourceUrl(item.source_url || item.url),
      licenseUrl: safeSourceUrl(item.license_url || item.licenseUrl),
      notice: displayText(item.required_notice || item.notice),
    });
  }
  return out;
}

export function normalizeStudentOverview(data) {
  if (!data || typeof data !== 'object' || !Array.isArray(data.cards) || !Array.isArray(data.elements)) {
    throw new Error('The student learning dataset could not be loaded.');
  }
  return {
    cards: data.cards.map((card) => ({
      ...card,
      citations: normalizeCitations(card.citations),
    })),
    navigationGuides: Array.isArray(data.navigation_guides) ? data.navigation_guides : [],
    glossary: Array.isArray(data.glossary) ? data.glossary : [],
    scenarios: Array.isArray(data.scenarios) ? data.scenarios : [],
    elements: data.elements.map((el) => ({
      ...el,
      citations: normalizeCitations(el.citations),
    })),
    nonAdditiveRules: Array.isArray(data.non_additive_profile_rules) ? data.non_additive_profile_rules : [],
    unresolvedInputs: Array.isArray(data.unresolved_inputs) ? data.unresolved_inputs : [],
  };
}

export function normalizeSimulationResult(data) {
  if (!data || typeof data !== 'object' || !Array.isArray(data.calculations)) {
    throw new Error('The space mission simulator returned an invalid result.');
  }
  return {
    ...data,
    citations: normalizeCitations(data.citations),
  };
}

export function normalizeStudentReply(reply) {
  if (!reply || typeof reply !== 'object' || !displayText(reply.model) || !displayText(reply.answer)) {
    throw new Error(invalidReply);
  }
  const status = reply.status;
  if (status !== 'answered' && status !== 'insufficient_evidence') {
    throw new Error(invalidReply);
  }
  return {
    model: reply.model,
    scope: displayText(reply.scope) || 'student_cards_and_simulation',
    status,
    mode: displayText(reply.answer_mode) || 'learning_card',
    answer: reply.answer,
    learningCards: Array.isArray(reply.learning_cards) ? reply.learning_cards : [],
    navigationGuides: Array.isArray(reply.navigation_guides) ? reply.navigation_guides : [],
    missionElements: Array.isArray(reply.mission_elements) ? reply.mission_elements : [],
    simulation: reply.simulation ? normalizeSimulationResult(reply.simulation) : null,
    followUps: Array.isArray(reply.follow_ups) ? reply.follow_ups.filter(displayText) : [],
    citations: normalizeCitations(reply.citations),
  };
}

function mapApiError(error, fallback) {
  if (!(error instanceof ApiError)) return error;
  if (!error.status || error.status >= 500 || error.status === 404) {
    return new Error(fallback, { cause: error });
  }
  if (error.status === 400 || error.status === 413 || error.status === 415) {
    return new Error('Please check your student question or simulation inputs and try again.', { cause: error });
  }
  return new Error(invalidReply, { cause: error });
}

export async function fetchStudentOverview(signal) {
  const timeout = AbortSignal.timeout(deadlineMs);
  try {
    const data = await apiFetch('/student/overview', {
      method: 'GET',
      credentials: 'same-origin',
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
    return normalizeStudentOverview(data);
  } catch (error) {
    if (signal?.aborted) throw error;
    if (timeout.aborted) throw new Error('Loading student datasets timed out.', { cause: error });
    throw mapApiError(error, 'Student learning cards and simulation datasets are unavailable.');
  }
}

export async function runStudentSimulation(inputs, signal) {
  const timeout = AbortSignal.timeout(deadlineMs);
  try {
    const data = await apiFetch('/student/simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-NVIP-Request': '1' },
      credentials: 'same-origin',
      body: JSON.stringify(inputs),
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
    return normalizeSimulationResult(data);
  } catch (error) {
    if (signal?.aborted) throw error;
    if (timeout.aborted) throw new Error('The simulation request timed out.', { cause: error });
    throw mapApiError(error, 'The space mission simulator is currently unavailable.');
  }
}

export async function askStudentQuestion(question, signal, { history = [], missionState = null, cardId = null } = {}) {
  const size = questionLength(question);
  if (!size || size > questionLimit) {
    throw new Error('Enter a question between 1 and 2,000 characters.');
  }
  const payload = { question: String(question).trim() };
  if (history.length) payload.history = history.slice(-6);
  if (missionState) payload.mission_state = missionState;
  if (cardId) payload.card_id = cardId;

  const timeout = AbortSignal.timeout(deadlineMs);
  try {
    const data = await apiFetch('/student/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-NVIP-Request': '1' },
      credentials: 'same-origin',
      body: JSON.stringify(payload),
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
    return normalizeStudentReply(data);
  } catch (error) {
    if (signal?.aborted) throw error;
    if (timeout.aborted) throw new Error('The student chatbot timed out. Try again in a moment.', { cause: error });
    throw mapApiError(error, 'The student chatbot is unavailable right now.');
  }
}
