import test from 'node:test';
import assert from 'node:assert/strict';
import { createAudioEngine } from '../src/features/audio/engine.js';
import { defaultPreferences } from '../src/features/audio/preferences.js';
import { playInfall, renderInfall } from '../src/features/audio/infall.js';

test('the pull rises, peaks late and falls to silence at mobile sample rates', () => {
  for(const rate of [44100,48000]) {
    for(const ms of [680,1080,1120]) {
      const samples = new Float32Array(Math.ceil(rate * ms / 1000));
      let seed=41;
      renderInfall(samples,rate,()=>((seed=seed*16807%2147483647)/2147483647));
      assert.ok(samples.every(n=>Number.isFinite(n) && Math.abs(n*.46)<1));
      assert.ok(Math.abs(samples[0])+Math.abs(samples.at(-1)) < .0001);
      const energy=(start,end)=>samples.slice(start*samples.length,end*samples.length).reduce((s,x)=>s+x*x,0);
      assert.ok(energy(.55,.8)>10*energy(0,.25));
    }
  }
});
test('the pull uses effects volume, cleans up on mute and tolerates missing Web Audio',()=>{
  const gain={gain:{},connect(){},disconnect(){}};
  let stopped=0;
  const source={connect(){},start(){},stop(){stopped++;},disconnect(){}};
  const stop=playInfall({state:'running',sampleRate:48000,createGain:()=>gain,createBufferSource:()=>source,
    createBuffer:(_,n)=>({getChannelData:()=>new Float32Array(n)})},680,.5);
  assert.equal(gain.gain.value,.23);
  stop();
  stop();
  assert.equal(stopped,1);
  assert.equal(playInfall({},680,.5),undefined);
});

test('fallback respects the master and effects controls independently of music', () => {
  const previous = globalThis.Audio;
  const plays = [];
  let stopped = 0;
  globalThis.Audio = class {
    play() { plays.push(this.src); return Promise.resolve(); }
    pause() { stopped++; }
  };
  try {
    const engine = createAudioEngine({ getContext: () => null });
    const active = { ...defaultPreferences, enabled: true, ambient: false, effects: true, effectsVolume: 60 };
    engine.setPreferences(active);
    engine.infall(1080);
    assert.deepEqual(plays, ['/audio/effects/infall-1080.mp3']);
    engine.setPreferences({ ...active, effects: false });
    assert.ok(stopped > 0);
    engine.infall(680);
    engine.setPreferences({ ...active, enabled: false });
    engine.infall(1120);
    engine.setPreferences({ ...active, effectsVolume: 0 });
    engine.infall(680);
    assert.equal(plays.length, 1);
  } finally {
    if (previous === undefined) delete globalThis.Audio;
    else globalThis.Audio = previous;
  }
});
