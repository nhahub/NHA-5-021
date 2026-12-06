import { useEffect, useId, useRef, useState } from 'react';
import { Headphones, Pause, Play, Square } from 'lucide-react';
import { useAudio } from '../../features/audio/context.js';
import { useReducedMotion } from '../../features/accessibility/useReducedMotion.js';
import { Button } from '../../components/common/primitives.jsx';
import ReferenceLink from '../../components/common/ReferenceLink.jsx';
import ImageCredits from '../../components/common/ImageCredits.jsx';
import { imagery } from './imagery.js';
import envelope from './narrationEnvelope.json';

const chapters = [
  { title: 'A point of light', starts: [.12, 2.771, 6.701], speech: 'Imagine watching a distant star. It is too far away to show its planets as separate points. But the amount of light reaching us can still tell a story.' },
  { title: 'The shadow', starts: [.12, 5.608, 7.799], speech: 'When a planet crosses in front of the star, it blocks a small fraction of the light. We call that crossing a transit. The dip appears in a graph of brightness over time.' },
  { title: 'Evidence in the light', starts: [.12, 5.253, 7.627], speech: 'If the dip repeats, the time between crossings can help estimate an orbit. Other things can dim a star too. Scientists compare observations and check other explanations before confirming a planet.' },
].map((chapter) => ({ ...chapter, sentences: chapter.speech.split(/(?<=\.) /) }));

function PlanetPortrait() {
  const id = useId();
  // Trace the limb in the 16:9 artwork's coordinate space. The image and
  // trace share the same crop and zoom at every viewport and chapter.
  const limb = 'M 217 209 C 214 121 288 41 378 37 C 473 33 550 111 553 202 C 557 294 481 373 389 376 C 295 379 219 304 217 209 Z';
  return <div className="encounter-planet">
    <img src={imagery.exoplanets.src} alt="" width={1440} height={810} loading="lazy" decoding="async" />
    <svg className="encounter-limb" viewBox="0 0 750 421.875" preserveAspectRatio="xMidYMid slice"
      focusable="false" fill="none">
      <defs>
        <linearGradient id={id + '-limb'} gradientUnits="userSpaceOnUse" x1="216" y1="77" x2="550" y2="322">
          <stop stopColor="#ffd09f" stopOpacity=".94" />
          <stop offset=".36" stopColor="#ffc196" stopOpacity=".68" />
          <stop offset=".67" stopColor="#b996ec" stopOpacity=".32" />
          <stop offset="1" stopColor="#9089dc" stopOpacity=".12" />
        </linearGradient>
        <filter id={id + '-halo'} x="-25%" y="-25%" width="150%" height="150%">
          <feGaussianBlur stdDeviation="13" />
        </filter>
        <filter id={id + '-atmosphere'} x="-15%" y="-15%" width="130%" height="130%">
          <feGaussianBlur stdDeviation="4" />
        </filter>
      </defs>
      <g stroke={`url(#${id}-limb)`}>
        <path d={limb} strokeWidth="31" opacity=".72" filter={`url(#${id}-halo)`} />
        <path d={limb} strokeWidth="12" opacity=".68" filter={`url(#${id}-atmosphere)`} />
      </g>
    </svg>
  </div>;
}

export default function VoicesEncounter() {
  const { preferences, startNarration, stopNarration } = useAudio();
  const audio = useRef(null);
  const picture = useRef(null);
  const owner = useRef(Symbol('voice-of-starlight'));
  const session = useRef(null);
  const activeTrack = useRef(0);
  const [status, setStatus] = useState('idle');
  const [chapter, setChapter] = useState(0);
  const [cue, setCue] = useState(-1);
  const caption = chapters[chapter];
  const image = imagery.exoplanets;
  const ready = preferences.enabled && preferences.effectsVolume > 0;
  const reduced = useReducedMotion();

  useEffect(() => {
    const id = owner.current;
    const player = audio.current;
    return () => {
      session.current = null;
      player.pause();
      stopNarration(id);
    };
  }, [stopNarration]);

  useEffect(() => {
    if (status !== 'playing' || reduced) return;
    const player = audio.current;
    const image = picture.current;
    let frame;
    let level = 0;
    let previous = performance.now();

    function illuminate(now) {
      // The 50 ms RMS samples come from the shipped MP3s. Read the media
      // clock so seeking, buffering, and chapter changes follow playback.
      const samples = envelope.tracks[activeTrack.current];
      const position = player.currentTime * envelope.sampleRate;
      const index = Math.floor(position);
      const fraction = position - index;
      const target = player.paused || player.readyState < 3 ? 0
        : ((samples[index] || 0) * (1 - fraction) + (samples[index + 1] || 0) * fraction) / 100;
      const response = target > level ? 85 : 210;
      level += (target - level) * (1 - Math.exp(-(now - previous) / response));
      previous = now;
      image.style.setProperty('--voice-level', level.toFixed(3));
      frame = requestAnimationFrame(illuminate);
    }

    frame = requestAnimationFrame(illuminate);
    return () => {
      cancelAnimationFrame(frame);
      image.style.removeProperty('--voice-level');
    };
  }, [status, reduced]);

  function end(next) {
    session.current = null;
    audio.current.pause();
    stopNarration(owner.current);
    setStatus(next);
    if (next === 'idle') {
      audio.current.currentTime = 0;
      setChapter(0);
      setCue(-1);
    }
  }

  function syncCue(player) {
    const current = session.current;
    if (current) setCue(chapters[current.index].starts.findLastIndex((start) => player.currentTime >= start));
  }

  function start(index, resume = false) {
    const player = audio.current;
    if (!startNarration(owner.current, () => end('paused'), player)) return;
    const request = { index };
    session.current = request;
    activeTrack.current = index;
    setStatus('playing');
    if (!resume) player.src = `${import.meta.env.BASE_URL}audio/narration/starlight-${index + 1}.mp3`;
    void player.play().catch(() => { if (session.current === request) end('error'); });
  }

  return (
    <section className="encounter landing-section frame" aria-labelledby="voices-title" id="voices">
      <div ref={picture} className="encounter-picture" data-chapter={chapter} aria-hidden="true">
        <PlanetPortrait />
      </div>
      <div className="encounter-content">
        <audio ref={audio} preload="none" aria-hidden="true" onTimeUpdate={(event) => syncCue(event.currentTarget)}
          onPlaying={(event) => {
            if (session.current) setChapter(session.current.index);
            syncCue(event.currentTarget);
          }}
          onEnded={() => {
            if (!session.current) return;
            const next = session.current.index + 1;
            if (next === chapters.length) end('finished');
            else start(next);
          }} />
        <p className="landing-label"><Headphones aria-hidden="true" size={16} /> Voices of the Universe</p>
        <h2 id="voices-title" tabIndex={-1}>The voice of starlight.</h2>
        <p className="encounter-caption"><strong>{caption.title}</strong>{caption.sentences.map((sentence, index) => (
          <span key={sentence} data-speaking={status === 'playing' && index === cue ? '' : undefined}>{sentence}{' '}</span>
        ))}</p>
        <div className="actions" data-own-audio>
          <Button disabled={!ready} onClick={() => status === 'playing'
            ? end('paused') : start(status === 'paused' ? activeTrack.current : 0, status === 'paused')}>
            {status === 'playing' ? <Pause aria-hidden="true" size={16} /> : <Play aria-hidden="true" size={16} />}
            {{ playing: 'Pause narration', paused: 'Resume narration', finished: 'Replay narration' }[status] ?? 'Play narration'}
          </Button>
          <Button variant="secondary" disabled={status === 'idle'} onClick={() => end('idle')}>
            <Square aria-hidden="true" size={14} /> Stop narration
          </Button>
        </div>
        <p className="encounter-note">An original NVIP script read by a synthesized voice, separate from scientific sonification.</p>
        {(!ready || status === 'error') && (
          <p role="status">{!preferences.enabled || !preferences.effectsVolume
            ? 'Enable NVIP sound and raise the effects volume to listen.'
            : 'Narration could not start. Try again or read the full transcript below.'}</p>
        )}
        <details>
          <summary>Read the transcript</summary>
          <ol>{chapters.map(({ title, speech }) => <li key={title}><strong>{title}</strong> {speech}</li>)}</ol>
        </details>
        <div className="encounter-credit reference-note reference-list">
          <ImageCredits images={[image]} />
          {chapter === 2 && <p><ReferenceLink href={imagery.analytics.source}>View Webb’s measured WASP-39 b transit light curves</ReferenceLink></p>}
        </div>
      </div>
    </section>
  );
}
