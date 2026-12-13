import { Volume2, VolumeX } from 'lucide-react';
import { useAudio } from './context.js';

export default function SoundToggle() {
  const { preferences, update } = useAudio();
  const playing = preferences.enabled && preferences.ambient;
  const Icon = playing ? Volume2 : VolumeX;
  const title = preferences.enabled
    ? (playing ? 'Mute background music' : 'Enable background music')
    : 'Enable master sound in sound settings to play music';

  return (
    <button data-own-audio="" className="sound-toggle" type="button" aria-label="Background music" aria-pressed={playing}
      disabled={!preferences.enabled} title={title} onClick={() => update({ ambient: !preferences.ambient })}>
      <Icon size={19} aria-hidden="true" />
    </button>
  );
}
