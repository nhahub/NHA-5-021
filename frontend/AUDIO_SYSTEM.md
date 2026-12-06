# NVIP audio foundation

NVIP sound starts off. Sound & Atmosphere in Account and Settings manages browser-local preferences. The small sound button in shared navigation controls master sound.

| Preference | Default |
| --- | --- |
| Master sound | Off |
| Play background music | On |
| Interface effects | On |
| Ambient volume | 20% |
| Effects volume | 30% |

Only these fields are saved under `nvip.audio.preferences.v1` using schema version 1. Invalid fields use defaults. Missing, malformed, and unsupported-version data use all defaults. Unavailable storage leaves the current page session usable.

## Architecture and playback

`src/features/audio/` contains the provider, context and `useAudio` hook, preferences, playback engine, tones, navigation handler, soundscape registry, global button, and settings. The provider stays mounted across route changes. The engine creates one native Web Audio context lazily during a supported gesture. Failed activation is handled without a blocking dialog. Start sound, preview, or re-enabling sound can retry it. Regular workflow events only play through an already activated engine.

Master mute immediately stops and disconnects all active voices. Hiding the page does the same. Returning to a visible page requires another supported gesture. The engine reuses the existing context and closes it on provider teardown. Interface tones use soft gain envelopes with a capped peak, at most one voice, and a 160 ms cooldown. Mount, hover, text input, and chart manipulation emit no effects. Activated background music follows eligible routes without delaying navigation.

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

The toolbar speaker reflects playback activation. After a refresh or interruption, click it once to start saved sound preferences. If the background track failed to load, the same control retries. The master checkbox in Settings controls the stored preference.

NVIP uses four instrumental recordings by Kevin MacLeod (Incompetech). Landing, sign-in, registration, and the Hub share **Almost New**. Exoplanet Explorer uses **Clean Soul**, Earth Observation uses **Friday Morning**, and Research and Analytics share **Backed Vibes (clean)**. The music is decorative. The [asset register](ASSET_ATTRIBUTION.md#instrumental-background-music) lists the publisher links, license, edits, durations, and compressed sizes. In-app music credits are available in the landing footer and Sound & Atmosphere settings.

Master enable, **Start sound**, and explicit sound previews arm background music. Saved preferences alone leave it off after refresh. Existing navigation and menu gestures can activate interface effects independently. After arming, the engine fetches only the current route's local Opus file and decodes it through the shared Web Audio context. It retains up to two recently decoded tracks per active session. Routes sharing a track keep its current playback position. Behind the Science and Settings are silent.

Each track repeats sample by sample in a buffer source. An available destination track crossfades with the prior track over 1.4 seconds. At most one current source and one fading source remain active. Navigation is immediate. If the new file takes longer than one second, the previous source begins fading while the request continues. Missing, corrupt, or unsupported files leave ambience quiet. An explicit sound activation can retry. Stale fetches are cancelled and late decode results discarded. No requests leave the site for atmospheric audio.

Volume adjustments use short gain ramps with a capped output. Ambient disable or zero volume releases ambient sources and decoded buffers immediately. Master mute, page hiding, device suspension, or provider teardown stop sound, and resuming requires another appropriate gesture. Preferences retain their original keys and defaults.

## Scientific playback

Light Curve Lab’s **Listen to the light** plays the current flux representation on a single voice. The engine suppresses effects and ducks armed ambience during playback, restoring it afterward. An explicit Play gesture can activate scientific playback with effects disabled. Stop, reset, representation or dataset replacement, leaving the lab, master mute, and hidden-document or device interruption clean up the voice. Pause retains its time offset. Completion never loops. See [Light Curve Lab](LIGHT_CURVE_LAB.md) for the exact mapping, gaps, and limits. This is an audio representation of data. There is no recorded astronomical sound.
