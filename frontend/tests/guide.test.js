import assert from 'node:assert/strict';
import test from 'node:test';
import { guidePath, optionsFor } from '../src/features/guide/routes.js';
import { pickPreferredVoice, prepareSpokenAnswer, splitSpeechChunks } from '../src/pages/research/assistant/useCompanionSpeech.js';

test('assistant limits choices by role and resolves only known internal route keys', () => {
  assert.deepEqual(optionsFor('explorer'), ['navigate', 'cards', 'mission']);
  assert.deepEqual(optionsFor('researcher'), ['navigate', 'papers', 'research', 'priority']);
  for (const [key, path] of Object.entries({
    compare: '/earth/change-detection', student: '/research/student', papers: '/research/literature',
    priority: '/exoplanets/ai-lab', workspace: '/research/workspaces', hub: '/hub',
    gallery: '/earth/gallery', lightcurves: '/exoplanets/light-curves', analytics: '/analytics/scientific',
    builder: '/analytics/builder', accessibility: '/accessibility', account: '/account', methodology: '/methodology',
  })) assert.equal(guidePath(key), path);
  assert.equal(guidePath('https://example.test'), null);
  assert.equal(guidePath('__proto__'), null);
});

test('Arabic narration keeps Arabic sentences and prefers an installed language-matched voice', () => {
  const voices = [
    { name: 'Arabic online', lang: 'ar-EG', localService: false },
    { name: 'English', lang: 'en-US', localService: true },
    { name: 'Arabic local', lang: 'ar-EG', localService: true },
  ];
  assert.equal(pickPreferredVoice(voices, 'English', 'ar'), voices[2]);
  assert.equal(pickPreferredVoice(voices.slice(0, 2), '', 'ar'), null);
  assert.doesNotMatch(prepareSpokenAnswer({status:'insufficient_evidence', answer:'السؤال غير مدعوم.'}, 'ar'), /evidence/);
  assert.deepEqual(splitSpeechChunks('ما السبب؟ ما الدليل؟', 9), ['ما السبب؟', 'ما الدليل؟']);
});
