# NVIP audio foundation

NVIP sound starts enabled. Sound & Atmosphere in Account and Settings manages browser-local preferences. The shared header button toggles background music. Master sound in Settings controls all audio.

| Preference | Default |
| --- | --- |
| Master sound | On |
| Play background music | On |
| Interface effects | On |
| Hover sounds | On |
| Companion voice volume | 100% |
| Ambient volume | 20% |
| Effects volume | 30% |

Only these fields are saved under `nvip.audio.preferences.v1` using schema version 1. Invalid fields use defaults. Missing, malformed, and unsupported-version data use all defaults. Unavailable storage leaves the current page session usable.

## Architecture and playback

`src/features/audio/` contains the provider, context and `useAudio` hook, preferences, playback engine, tones, navigation handler, soundscape registry, global button, and settings. The provider stays mounted across route changes. The engine creates one native Web Audio context lazily during a supported gesture. Failed activation is handled without a blocking dialog. Start sound, preview, or re-enabling sound can retry it. Regular workflow events only play through an already activated engine.

Master mute stops all active voices. When the tab is hidden, the engine stops interface and scientific playback while music can continue. Interface tones use soft envelopes and short cooldowns. Mouse hover can play a quieter tone after activation.

## Events

| Event | Meaning |
| --- | --- |
| `navigation` | An explicit destination selection |
| `selection` | An explicitly designated workflow selection |
| `success` | Completion of an operation such as an export |
| `analysisComplete` | Processing finished independently of its scientific result |
| `warning` | An important input validation or technical issue |

All five sounds are original sine tones synthesized locally. The navigation tone is wired to Hub destination cards, workspace sidebar destinations and subpages, public and exploration navbar links, authentication header links, footer links, and the workspace bar’s Hub link. The workspace sidebar uses the selection tone for opening and explicitly closing its mobile menu, including Escape. Closing the menu as part of following a link uses only the navigation tone. Settings offers explicit previews of all five.

Shared links attach `onNavigationClick` from `useAudio()` directly to their `Link` or `NavLink`. It accepts same-origin links to a different pathname, including keyboard activation, and ignores the same pathname with only a fragment, query, or trailing slash change. It filters disabled links, downloads, other browsing targets, prevented events, and modified or non-primary clicks. A native click is handled once even if received by multiple registered handlers. The engine’s existing cooldown still applies to separate rapid actions. Automatic redirects use the router directly and stay silent.

```jsx
import { useAudio } from './features/audio/context.js';
import { audioEvents } from './features/audio/tones.js';

// Inside a component with an existing completion handler
const { play } = useAudio();

function handleCompleted(result) {
  setResult(result);
  play(audioEvents.analysisComplete);
}
```

Keep visual and accessible status feedback. Use the same completion tone for any scientific outcome. A catalog priority, a prediction category, a change direction, or lack of evidence should never be encoded as success or failure.

## Instrumental background music

The header speaker reflects the saved music preference. Muting it leaves click and hover effects, narration and scientific playback available. When Master sound is off, use Settings to restore audio. Toggle music off and on to retry a failed track.

NVIP uses four instrumental recordings by Kevin MacLeod (Incompetech). Landing, sign-in, registration, and the Hub share **Almost New**. Exoplanet Explorer uses **Clean Soul**, Earth Observation uses **Friday Morning**, and Research and Analytics share **Backed Vibes (clean)**. The music is decorative. The [asset register](ASSET_ATTRIBUTION.md#instrumental-background-music) lists the publisher links, license, edits, durations, and compressed sizes. In-app music credits are available in the landing footer and Sound & Atmosphere settings.

The first supported click, tap, or keyboard activation starts enabled music after a reload. Start sound and explicit previews can also activate playback. The engine fetches the current route’s local track (`.ogg` Opus where supported, with automatic `.mp3` fallback for Safari, iOS WebKit, and browsers without Ogg Opus decoding, plus native `<audio>` fallback when Web Audio is unavailable) and caches up to two decoded tracks. Routes that share a track keep its playback position.

Each track repeats sample by sample in a buffer source. An available destination track crossfades with the prior track over 1.4 seconds. At most one current source and one fading source remain active. Navigation is immediate. If the new file takes longer than one second, the previous source begins fading while the request continues. Missing, corrupt, or unsupported files leave ambience quiet. An explicit sound activation can retry. Stale fetches are cancelled and late decode results discarded. No requests leave the site for atmospheric audio.

Volume adjustments use short gain ramps. The music gain ceiling is 0.085 and the interaction-tone ceiling is 0.24. The saved volume percentages scale these gains. Turning off music releases its sources independently of other audio and retains decoded tracks in memory for the current session.

## Scientific playback

Light Curve Lab’s **Listen to the light** plays the current flux representation on a single voice. The engine suppresses effects and ducks armed ambience during playback, restoring it afterward. An explicit Play gesture can activate scientific playback with effects disabled. Stop, reset, representation or dataset replacement, leaving the lab, master mute, and hidden-document or device interruption clean up the voice. Pause retains its time offset. Completion never loops. See [Light Curve Lab](LIGHT_CURVE_LAB.md) for the exact mapping, gaps, and limits. This is an audio representation of data. There is no recorded astronomical sound.

## Companion robot voice and local TTS

Ask NVIP, the Student Chatbot, and the floating bilingual NVIP assistant share `useCompanionSpeech` and `robotVoiceDsp.js`, backed by the local `/api/research/speak` endpoint (`AI/speech.py`). All speech synthesis stays strictly on-device with no external cloud TTS services.

- **Voice styles**: Companion workspaces default to **Robot companion** (`robot`) and let users switch live to **Natural voice** (`natural`). In Web Audio mode, `connectVoiceGraph` shapes voice clarity (125 Hz high-pass, 2.5 kHz presence peak, 7.6 kHz smoothing), adds a 3-tap micro-resonator waveguide and subtle 88 Hz harmonic shimmer, and meters live RMS levels to drive the animated `CompanionAvatar` holographic voiceform. When Web Audio is unavailable, the frontend falls back to native `<audio>` WAV playback rendered with matching NumPy robot DSP in `AI/speech.py` (`apply_robot_companion_timbre`), and falls back to on-device `window.speechSynthesis` (`localService === true`) when the local synthesis service is unavailable.
- **Enhanced TTS pipeline**: Spoken output normalizes scientific acronyms, chemical formulas, catalog identifiers, units, numeric ranges, and punctuation spacing before synthesis (`enhanceSpeechText`). Long answers are split into sentence-bounded chunks with a compact opening chunk and background prefetching of subsequent chunks so playback begins quickly without truncating long explanations. Backend synthesis caches recent WAV results in a bounded thread-safe LRU cache and supports Windows OneCore/SAPI voices (English and Arabic) as well as eSpeak NG on Linux.
- **Controls and accessibility**: Companion voice volume is controlled independently in Sound & Atmosphere (`speechVolume`, softly capped at `0.45`). Ask NVIP and Student Chatbot expose opt-in auto-read, voice style selection, reading speed (`0.65×`–`1.35×`), instant voice preview, and on-device fallback voice selection; the floating Guide keeps its narrator preferences isolated (`nvip.guide.narrator`, `nvip.guide.voiceStyle`).

Browsers with native media playback alone use MP3 for music and interface effects. The nine short interface recordings reproduce the shared tone definitions and total 15,948 bytes. To regenerate them, install FFmpeg and run `node frontend/scripts/render-interface-tones.mjs` from the repository root. The music toggle leaves interface sounds enabled.
