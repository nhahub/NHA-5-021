import { useState } from 'react';
import { Volume2 } from 'lucide-react';
import { Button, Card } from '../../components/common/primitives.jsx';
import { useAudio } from './context.js';
import { soundscapes } from './soundscape.js';
import { audioEvents } from './tones.js';
import MusicCredits from './MusicCredits.jsx';

const channelControls = [
  { key: 'ambient', title: 'Background music', label: 'Play background music', volume: 'Ambient volume' },
  { key: 'effects', title: 'Interface effects', label: 'Interface effects preference', volume: 'Effects volume' },
];
const availableTones = [
  [audioEvents.hover, 'Hover shimmer'], [audioEvents.menu, 'Menu opening'],
  [audioEvents.navigation, 'Navigation'], [audioEvents.selection, 'Selection'],
  [audioEvents.success, 'Action completed'], [audioEvents.analysisComplete, 'Analysis completed'],
  [audioEvents.warning, 'Input warning'],
];
const anySoundscape = Object.values(soundscapes).some(Boolean);

export default function SoundSettings() {
  const { preferences, status, playbackState, update, restoreDefaults, preview, activate } = useAudio();
  const [tone, setTone] = useState(audioEvents.navigation);
  const effectsStatus = {
    waiting: 'Sound starts with your first action. You can also use Start sound.',
    ready: 'Interface effects are ready.',
    blocked: 'The browser could not start interface effects. Select Preview tone to retry.',
    unsupported: typeof globalThis.Audio === 'function'
      ? 'Music and interface sounds use native browser audio.'
      : 'This browser does not support synthesized interface effects.',
  };

  return (
    <Card as="section" className="sound-settings" aria-labelledby="sound-settings-heading">
      <div className="sound-settings-intro">
        <Volume2 size={21} aria-hidden="true" />
        <div>
          <h2 id="sound-settings-heading">Sound &amp; Atmosphere</h2>
          <p>Sound preferences belong to this browser. Master sound also controls Light Curve Lab playback. Background music is decorative.</p>
        </div>
      </div>
      <label className="sound-setting"><input data-own-audio="" type="checkbox" checked={preferences.enabled}
        onChange={(event) => update({ enabled: event.target.checked })} />Master sound</label>
      <div className="sound-settings-grid">
        {channelControls.map(({ key, title, label, volume }) => {
          const volumeKey = key + 'Volume';
          const unavailable = key === 'ambient' && !anySoundscape;
          return <fieldset key={key}>
            <legend>{title}</legend>
            <label className="sound-setting"><input data-own-audio="" type="checkbox" checked={preferences[key]}
              onChange={(event) => update({ [key]: event.target.checked })} />{label}</label>
            <label className="sound-volume">
              <span>{volume}<span aria-hidden="true">{preferences[volumeKey]}%</span></span>
              <input type="range" min="0" max="100" step="1" value={preferences[volumeKey]}
                aria-valuetext={preferences[volumeKey] + '%'}
                onChange={(event) => update({ [volumeKey]: event.target.valueAsNumber })} />
            </label>
            {key === 'effects' && <label className="sound-setting"><input data-own-audio="" type="checkbox"
              checked={preferences.hoverEffects} onChange={event => update({ hoverEffects: event.target.checked })} />Hover sounds</label>}
            {unavailable && <p>Background music is unavailable. These settings will apply when music is installed.</p>}
          </fieldset>;
        })}
        <fieldset>
          <legend>Companion voice</legend>
          <p>Controls robot companion, Student Tutor, and NVIP assistant spoken response volume independently of interface tones and site audio.</p>
          <label className="sound-volume">
            <span>Voice volume<span aria-hidden="true">{preferences.speechVolume}%</span></span>
            <input type="range" min="0" max="100" step="1" value={preferences.speechVolume}
              aria-valuetext={preferences.speechVolume + '%'}
              onChange={(event) => update({ speechVolume: event.target.valueAsNumber })} />
          </label>
        </fieldset>
      </div>
      <p className="sound-status" role="status">{!preferences.enabled ? 'Master sound is off.' :
        playbackState === 'retry' ? 'The background track could not play. Select Start sound to retry.' :
        !preferences.effects ? 'Interface effects are off.' :
        !preferences.effectsVolume ? 'Effects volume is 0%.' : effectsStatus[status]}</p>
      <div className="sound-preview actions">
        <Button data-own-audio="" variant="secondary" disabled={!preferences.enabled} onClick={() => { void activate(); }}>Start sound</Button>
        <label className="sound-preview-choice">Preview sound
          <select value={tone} onChange={(event) => setTone(event.target.value)}>
            {availableTones.map(([event, label]) => <option key={event} value={event}>{label}</option>)}
          </select>
        </label>
        <Button data-own-audio="" variant="secondary" disabled={!preferences.enabled || !preferences.effects || !preferences.effectsVolume ||
          (status === 'unsupported' && typeof globalThis.Audio !== 'function')} onClick={() => { void preview(tone); }}>Preview tone</Button>
        <Button data-own-audio="" variant="secondary" onClick={restoreDefaults}>Restore defaults</Button>
      </div>
      <MusicCredits />
    </Card>
  );
}
