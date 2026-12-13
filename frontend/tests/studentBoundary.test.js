import assert from 'node:assert/strict';
import test from 'node:test';
import {
  askStudentQuestion,
  fetchStudentOverview,
  normalizeSimulationResult,
  normalizeStudentOverview,
  normalizeStudentReply,
  questionLength,
  questionLimit,
  runStudentSimulation,
} from '../src/pages/research/student/studentBoundary.js';

const sampleOverview = {
  cards: [
    {
      card_id: 'student_transit',
      question: 'What is a transit?',
      answer: 'A transit happens when an object passes in front of a star.',
      citations: [
        {
          passage_id: 'NASA_TRANSITS:p1',
          title: 'What is a transit?',
          source_url: 'https://science.nasa.gov/exoplanets/whats-a-transit/',
          required_notice: 'Source: NASA',
          quote: 'Exact passage quote.',
        },
        {
          passage_id: 'bad:xss',
          title: 'XSS link check',
          source_url: 'javascript:alert(1)',
          required_notice: 'Notice',
          quote: 'Safe text.',
        },
      ],
    },
  ],
  navigation_guides: [],
  glossary: [],
  scenarios: [],
  elements: [{ element_id: 'breathable_oxygen', name: 'Breathable Oxygen Supply', citations: [] }],
  non_additive_profile_rules: [],
  unresolved_inputs: [],
};

test('normalizes student overview and strips unsafe citation URLs', () => {
  const normalized = normalizeStudentOverview(sampleOverview);
  assert.equal(normalized.cards[0].citations[0].url, 'https://science.nasa.gov/exoplanets/whats-a-transit/');
  assert.equal(normalized.cards[0].citations[1].url, null);
  assert.throws(() => normalizeStudentOverview(null), /dataset could not be loaded/);
});

test('normalizes student replies and mission simulations strictly', () => {
  const reply = normalizeStudentReply({
    model: 'student-chatbot-v1',
    status: 'answered',
    answer_mode: 'mission_simulation',
    answer: 'Bring oxygen and water.',
    learning_cards: [{ card_id: 'student_life_support' }],
    mission_elements: [{ element_id: 'breathable_oxygen' }],
    simulation: {
      scenario_id: 'lunar_base_30d',
      calculations: [{ parameter_id: 'iva_oxygen_consumed', baseline_amount: 107.4, unit: 'kg' }],
      citations: [],
    },
    follow_ups: ['How much water?', ''],
    citations: [],
  });
  assert.equal(reply.mode, 'mission_simulation');
  assert.equal(reply.simulation.calculations[0].baseline_amount, 107.4);
  assert.deepEqual(reply.followUps, ['How much water?']);
  assert.throws(() => normalizeStudentReply({ model: 'x' }), /invalid response/);
  assert.throws(() => normalizeSimulationResult({}), /invalid result/);
});

test('fetches overview, simulates mission, and sends trimmed student question', async (t) => {
  let nextResponse = Response.json(sampleOverview);
  const fetch = t.mock.method(globalThis, 'fetch', async () => nextResponse);
  const controller = new AbortController();

  const overview = await fetchStudentOverview(controller.signal);
  assert.equal(overview.cards.length, 1);
  assert.equal(fetch.mock.calls[0].arguments[0], '/api/student/overview');

  nextResponse = Response.json({
    scenario_id: 'lunar_base_30d',
    calculations: [],
    citations: [],
  });
  await runStudentSimulation({ crewmembers: 4, duration_days: 30 }, controller.signal);
  assert.equal(fetch.mock.calls[1].arguments[0], '/api/student/simulate');

  nextResponse = Response.json({
    model: 'student-chatbot-v1',
    status: 'answered',
    answer_mode: 'learning_card',
    answer: 'Transits measure dips in starlight.',
    citations: [],
  });
  const reply = await askStudentQuestion('  What is a transit? ', controller.signal, {
    history: ['Earlier question'],
    cardId: 'student_transit',
  });
  assert.equal(reply.status, 'answered');
  const [url, options] = fetch.mock.calls[2].arguments;
  assert.equal(url, '/api/student/chat');
  assert.deepEqual(JSON.parse(options.body), {
    question: 'What is a transit?',
    history: ['Earlier question'],
    card_id: 'student_transit',
  });

  await assert.rejects(askStudentQuestion(' ', controller.signal), /between 1 and 2,000/);
  assert.equal(questionLength(' 🚀 '), 1);
  assert.equal(questionLimit, 2000);
});

test('maps backend HTTP failure statuses and timeout aborts cleanly', async (t) => {
  let next = new Response('{}', { status: 503 });
  t.mock.method(globalThis, 'fetch', async () => next);
  const signal = new AbortController().signal;
  await assert.rejects(askStudentQuestion('Hello?', signal), /unavailable/);
  next = new Response('{}', { status: 400 });
  await assert.rejects(runStudentSimulation({}, signal), /check your student question or simulation inputs/i);

  const timeoutReason = new DOMException('Timed out', 'TimeoutError');
  t.mock.method(AbortSignal, 'timeout', () => AbortSignal.abort(timeoutReason));
  t.mock.method(globalThis, 'fetch', async (_, { signal: reqSignal }) => {
    throw reqSignal.reason;
  });
  await assert.rejects(askStudentQuestion('Hello?', signal), /timed out/);
});
