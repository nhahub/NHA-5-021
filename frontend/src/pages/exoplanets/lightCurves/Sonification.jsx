import { useLayoutEffect, useRef, useState } from 'react';
import { Button } from '../../../components/common/primitives.jsx';
import { useAudio } from '../../../features/audio/context.js';
import { audibleFrequency } from './sonification.js';

const ready = { label: 'Ready', position: 0 };
const ignoreCursor = () => {};

export default function Sonification({ plan, source, phase, excluded, unavailable, onCursor = ignoreCursor }) {
  const { preferences, startSonification, stopSonification } = useAudio();
  const owner = useRef({});
  const request = useRef({ generation: 0 });
  const timer = useRef(null);
  const lastFrame = useRef(-1);
  const clock = useRef(null);
  const [previousPlan, setPreviousPlan] = useState(plan);
  const [playback, setPlayback] = useState(ready);
  const [duration, setDuration] = useState(12);
  const [reference, setReference] = useState(330);
  const [span, setSpan] = useState(12);
  const [volume, setVolume] = useState(25);

  if (previousPlan !== plan) { setPreviousPlan(plan); setPlayback(ready); }

  useLayoutEffect(() => {
    const key = owner.current;
    const pending = request.current;
    return () => {
      pending.generation++;
      clearInterval(timer.current);
      clock.current = null;
      lastFrame.current = -1;
      stopSonification(key);
      onCursor(null);
    };
  }, [plan, stopSonification, onCursor]);

  function stop(label = 'Ready', position = 0) {
    if (label === 'Paused' && position >= duration) label = 'Complete';
    request.current.generation++;
    clearInterval(timer.current);
    clock.current = null;
    if (label === 'Paused') {
      const index = Math.min(plan.samples.length - 1, Math.floor(position * plan.samples.length / duration));
      lastFrame.current = index;
      onCursor({ plan, point: plan.samples[index] });
    } else {
      lastFrame.current = -1;
      onCursor(null);
    }
    stopSonification(owner.current);
    setPlayback({ label, position });
  }

  async function play() {
    if (!plan || !preferences.enabled || !volume) return;
    const offset = playback.label === 'Paused' ? playback.position : 0;
    const token = ++request.current.generation;
    const frames = plan.samples.map((point) => ({ frequency: point ? audibleFrequency(point.y, plan.min, plan.max, reference, span) : null }));
    setPlayback({ label: 'Starting', position: offset });
    const measure = await startSonification(owner.current, { frames, duration, offset, volume: volume / 100 }, (reason) => {
      if (request.current.generation !== token) return;
      stop(reason === 'completed' ? 'Complete' : 'Interrupted', reason === 'completed' ? duration : 0);
    });
    if (request.current.generation !== token) return;
    if (!measure) { stop('Audio unavailable. Try Play again.'); return; }
    clock.current = measure;
    function tick() {
      const position = measure();
      const index = Math.min(plan.samples.length - 1, Math.floor(position * plan.samples.length / duration));
      if (lastFrame.current !== index) {
        lastFrame.current = index;
        onCursor({ plan, point: plan.samples[index] });
      }
      setPlayback({ label: 'Playing', position });
    }
    tick();
    timer.current = setInterval(tick, 80);
  }

  const busy = ['Playing', 'Starting'].includes(playback.label);
  const sample = plan && ['Playing', 'Paused'].includes(playback.label) ?
    plan.samples[Math.min(plan.samples.length - 1, Math.floor(playback.position * plan.samples.length / duration))] : undefined;
  const frequency = sample && audibleFrequency(sample.y, plan.min, plan.max, reference, span);
  function change(event, setter) { stop(); setter(Number(event.target.value)); }

  return (
    <section className="lc-sonification" aria-label="Light curve sonification">
      <h3>Listen to the light</h3>
      <p>Explore changes in stellar brightness through audible pitch. The mapped frequencies are playback settings for the data. No astronomical audio was recorded for this representation.</p>
      {!plan ? <p>{unavailable || 'Import and map a valid CSV, or open the illustrative Transit Simulator.'}</p> : <>
        <p><strong>{source}</strong> · {plan.audible} of {plan.observations} measurements · {plan.rests} silent {plan.rests === 1 ? 'gap' : 'gaps'}
          {excluded ? ` · ${excluded} rejected CSV ${excluded === 1 ? 'row' : 'rows'} omitted` : ''}</p>
        <p>Equal playback steps follow {phase ? 'increasing folded phase' : 'increasing observation time'}. The timing is compressed and does not reproduce the spacing between observations.</p>
        <div className="lc-controls">
          <label className="field">Playback duration<select value={duration} onChange={(event) => change(event, setDuration)}>
            {[8, 12, 20].map((n) => <option key={n} value={n}>{n} seconds</option>)}
          </select></label>
          <label className="field">Reference pitch<select value={reference} onChange={(event) => change(event, setReference)}>
            {[220, 330, 440].map((n) => <option key={n} value={n}>{n} Hz</option>)}
          </select></label>
          <label className="field">Pitch range<select value={span} onChange={(event) => change(event, setSpan)}>
            {[6, 12, 18].map((n) => <option key={n} value={n}>{n} semitones</option>)}
          </select></label>
          <label className="field">Sonification volume ({volume}%)<input type="range" min="0" max="100" step="5" value={volume}
            aria-label="Sonification volume" aria-valuetext={volume + '%'} onChange={(event) => change(event, setVolume)} /></label>
        </div>
        {!preferences.enabled && <p>Enable Master sound in Accessibility or Account and Settings to play this curve.</p>}
        <div className="actions">
          <Button data-own-audio="" onClick={() => { void play(); }} disabled={busy || !preferences.enabled || !volume}>
            {playback.label === 'Paused' ? 'Resume' : playback.label === 'Complete' ? 'Replay' : 'Play'}</Button>
          <Button variant="secondary" disabled={playback.label !== 'Playing'} onClick={() => stop('Paused', clock.current?.() ?? playback.position)}>Pause</Button>
          <Button variant="secondary" disabled={!busy && playback.label !== 'Paused'} onClick={() => stop('Stopped')}>Stop</Button>
          <Button variant="secondary" onClick={() => stop()}>Reset playback</Button>
        </div>
        <p role="status">{playback.label}</p>
        <progress aria-label="Sonification progress" value={playback.position} max={duration} />
        <p className="exo-code">{playback.position.toFixed(1)} / {duration} s{sample === null ? ' · Silence (data gap)' : sample &&
          ` · ${phase ? 'Phase' : 'Time'} ${sample.x} · Flux ${sample.y} · ${frequency.toFixed(1)} Hz`}</p>
        <details className="lc-fieldset"><summary>How pitch and gaps are mapped</summary>
          <p>Pitch uses the full view’s minimum and maximum finite flux. The midpoint maps to the reference pitch, with half the pitch range on either side in semitones. A constant curve uses the reference pitch.</p>
          <p>Long sequences select evenly spaced observation indices and retain a silent step for detected gaps between those observations. Time views mark intervals greater than three times the lower median positive cadence when at least three intervals exist. Folded phase does not infer gaps between cycles. Rejected rows without a usable measurement are counted and have no inferred position.</p>
        </details>
      </>}
    </section>
  );
}
