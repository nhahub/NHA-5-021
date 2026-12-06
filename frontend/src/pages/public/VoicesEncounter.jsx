import { useEffect, useRef, useState } from 'react';
import { Headphones, Pause, Play, Square } from 'lucide-react';
import { useAudio } from '../../features/audio/context.js';
import { Button } from '../../components/common/primitives.jsx';
import { imagery } from './imagery.js';

const chapters = [
  { title: 'A point of light', starts: [.12, 2.771, 6.701], speech: 'Imagine watching a distant star. It is too far away to show its planets as separate points. But the amount of light reaching us can still tell a story.' },
  { title: 'The shadow', starts: [.12, 5.608, 7.799], speech: 'When a planet crosses in front of the star, it blocks a small fraction of the light. We call that crossing a transit. The dip appears in a graph of brightness over time.' },
  { title: 'Evidence in the light', starts: [.12, 5.253, 7.627], speech: 'If the dip repeats, the time between crossings can help estimate an orbit. Other things can dim a star too. Scientists compare observations and check other explanations before confirming a planet.' },
].map((chapter) => ({ ...chapter, sentences: chapter.speech.split(/(?<=\.) /) }));

export default function VoicesEncounter() {
  const { preferences, startNarration, stopNarration } = useAudio();
  const audio = useRef(null);
  const owner = useRef(Symbol('voice-of-starlight'));
  const session = useRef(null);
  const activeTrack = useRef(0);
  const [status, setStatus] = useState('idle');
  const [chapter, setChapter] = useState(0);
  const [cue, setCue] = useState(-1);
  const caption = chapters[chapter];
  const image = chapter === 2 ? imagery.analytics : imagery.exoplanets;
  const ready = preferences.enabled && preferences.effectsVolume > 0;

  useEffect(() => {
    const id = owner.current;
    const player = audio.current;
    return () => {
      session.current = null;
      player.pause();
      stopNarration(id);
    };
  }, [stopNarration]);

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
      <div className="encounter-picture" data-chapter={chapter} aria-hidden="true">
        <img src={imagery.exoplanets.src} alt="" width={1440} height={810} loading="lazy" decoding="async" />
        <img src={imagery.analytics.src} alt="" width={1440} height={1133} loading="lazy" decoding="async" />
        <span className="encounter-orbit" />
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
        <p className="encounter-credit">{image.title} · {image.kind} · <a href={image.source}>{image.credit}</a></p>
      </div>
    </section>
  );
}
