import { Volume2, VolumeX } from 'lucide-react';
import { useAudio } from './context.js';

export default function SoundToggle() {
  const { preferences, playbackState, status, activate, update } = useAudio();
  const retry = preferences.enabled && (playbackState === 'retry' || status === 'blocked');
  const Icon = preferences.enabled ? Volume2 : VolumeX;
  const title = retry ? 'Retry NVIP sound' : preferences.enabled ? 'Mute NVIP sound' : 'Start NVIP sound';

  function toggle() {
    if (retry) void activate();
    else update({ enabled: !preferences.enabled });
  }
  return (
    <button data-own-audio="" className="sound-toggle" type="button" aria-label="NVIP sound" aria-pressed={preferences.enabled} title={title}
      onClick={toggle}>
      <Icon size={19} aria-hidden="true" />
    </button>
  );
}
