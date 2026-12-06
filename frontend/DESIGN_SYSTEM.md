# NVIP visual design

NVIP stands for NASA Visual Intelligence Platform. **Beyond observation. Into discovery.** is the public tagline. The footer identifies NVIP as an independent academic project. Keep the mark distinct from NASA insignia and retain the project disclosure in public materials.

## Orbital monogram

The mark combines a geometric N, a diagonal orbit, and one celestial body. Use the shared `Logo` component for app surfaces.

| Variant | Use |
| --- | --- |
| Primary | Symbol, NVIP wordmark, and expanded name on account pages and footers. |
| Compact | Symbol and wordmark in the public navigation and workspace sidebar. |
| Symbol | Standalone mark. The wrapper provides the accessible NVIP name. |
| Monochrome and high contrast | The orbit and monogram use one foreground color. NVIP high contrast uses text tokens, and forced-colors mode uses the system canvas text color. |
| Favicon | Self-contained SVG in `public/favicon.svg` with a simpler orbit, a thicker monogram, and a midnight backing for small tab sizes. |

The lockups expose the brand name as text and hide the SVG details from assistive technology. Use the signature off-white and muted blue on midnight surfaces. Keep clear space around the orbit and preserve its proportions.

## Color and type

| Role | Base tokens |
| --- | --- |
| Canvas, panel, elevated surface | `--deep-space` #070B14, `--midnight` #0E1625, `--observatory` #172334 |
| Surface rule and control boundary | `--orbital-border` #2B394D, `--control-border` #647A98 |
| Primary and secondary text | `--starlight` #F0F4FA, `--cosmic-dust` #A1B0C5 |
| Exoplanets, Earth, Research | `--exoplanets` #8CB9F5, `--earth` #72C5B2, `--research` #B9A6E9 |
| Analytics, Behind the Science | `--analytics` #D9B979, `--methodology` #9BB4C9 |
| Success, warning, error | `--success` #57BFA1, `--warning` #E6B86A, `--error` #EF8C8C |

Use `data-destination` to select the local accent. Inherit surface, focus, and text tokens so [high contrast](ACCESSIBILITY.md) can replace the base combinations. Keep visible text and shape cues for active routes, selection, errors, and availability.

Space Grotesk is the display face. Inter carries explanations, controls, and tables. IBM Plex Mono identifies short metadata, sources, and scientific identifiers. Use `--type-page` and `--type-section` for the shared heading scale and `--type-caption` for supporting text. Use the reading-width token for continuous prose. Measurements and tables use tabular numerals while keeping each view’s scientific precision.

## Layout and components

- Use the recurring spacing tokens for control groups, panel padding, and section breaks. Public pages use the editorial frame and generous section margins. The workspace uses a narrower gutter and a compact toolbar. Inputs, results, units, and provenance should remain easy to distinguish.
- Reuse `Button`, `Card`, `FormField`, `DataTable`, and the feedback components. Use the primary accent for the main action, a bordered secondary button for alternate actions, and an underlined tertiary button for a quieter link. Destructive actions use the error token with an explicit verb. Icon controls need an accessible name and a generous target. Disabled and busy treatments retain the control label.
- Use the control boundary for interactive outlines and the quieter surface rule for grouping. Keep validation and service feedback in text. Pair an indeterminate loading indicator with a meaningful status.
- Keep table headings, row rules, and numeric alignment. Wide measurements and charts belong in named, keyboard-reachable scroll regions. Maintain a visible text or table alternative for chart content.
- Use the compact lockup in navigation. Identify the current route with a highlighted surface and an inset accent rail where available. Keep visible keyboard focus and hover feedback, and underline inline links, scientific citations, and image credits. Retain the native skip link and preserve Escape and focus return on disclosures. The workspace Accessibility disclosure keeps the current analysis open.

## Public imagery, motion, and reflow

Use the credited JunoCam Jupiter, Cassini Saturn, and ISS horizon imagery. Preserve image descriptions, source links, and the distinction between observations, artist concepts, and illustrations. Use scene-wide gradients to keep hero text legible, with opaque local backings in high-contrast mode. The Hub places destination text below its imagery for predictable contrast. Behind the Science and the [pipeline documentation](../docs/pipeline.md) describe Bronze, Silver, and the proposed Gold serving layer.

| Motion token | Duration | Use |
| --- | ---: | --- |
| `--button-motion` | 140 ms | Hover and press feedback |
| `--selection-motion` / `--interaction` | 180 / 200 ms | Navigation, role, toggle, and control feedback |
| `--card-motion` | 240 ms | Border, image, arrow, and elevation feedback |
| `--section-motion` | 480 ms | One-time scroll entrance |
| `--hero-motion` | 740 ms | Coordinated hero entrance |
| `--page-motion` | 250 ms | Auth, native disclosures and dialogs, and shared state feedback |

Use `--ease-enter` (`cubic-bezier(.2, .65, .24, 1)`) for entrances and `--ease-interaction` (`cubic-bezier(.2, .55, .35, 1)`) for control feedback. Animate transform and opacity for decorative entrances. The Jupiter image settles separately from the gradient, and the introduction, headline, copy, and actions follow in short succession. Actions are visible and actionable throughout. Use `.motion-enter` on a result panel when it mounts and preserve scientific values from its first rendered frame. Keep native visibility, dismissal, and focus behavior for disclosures and dialogs.

`useSectionReveal` observes `[data-reveal]` elements in one page, marks each only once, and disconnects on cleanup. The resting CSS exposes all content before the observer runs and when the browser lacks that API. Both the system and NVIP reduced-motion settings disable decorative transitions, scaling, and smooth anchor scrolling. Keep captions and controls in the document flow at narrow widths, including at 200% NVIP text scaling. Check keyboard focus before adding motion to an interactive container.

## Landing transit demonstration

The public demo reuses `simulateTransit` and `transitBrightness` from the Light Curve Lab. Time and projected separation have a linear relationship in the example and share one position control. The planet radius is 0.14 times the stellar radius, so the center of the crossing has relative brightness of 98.04%. The same flux drives the readout and plot marker. The SVG plot and star are backed by text about the model and assumptions, with position and brightness exposed on the keyboard-operated slider. No measured observations or astronomical audio are used.

Playback starts on request and runs once for at most 7.6 seconds. Manual input or leaving the visible region pauses it. Playback also stops when the document is hidden, the component unmounts, or reduced motion is enabled. Reduced-motion users can scrub or reset at any time. Keep the animation state local to the demo and use the existing scientific calculations and optimized imagery. Plotly and the full lab remain lazy-loaded.

## Ambient sky and Saturn account panel

`AmbientSky` draws decorative Canvas layers on the landing, account, and Hub pages. The landing reserves space beside the Jupiter image on desktop and below the image on narrow screens. The Hub confines added stars and light to the upper sky. Three drifting star layers use different speeds and gentle changes in brightness. The landing occasionally adds a tapered shooting star. The account panel places ornamental orbital lines and light behind the feathered Saturn photograph. The decorative layers have no pointer, accessibility-tree, or audio behavior.

One animation loop runs only while its canvas intersects the viewport and the document is visible. It paints at roughly 30 fps with at most 68 stars, a 1.5 pixel-ratio limit, and a 2048 px backing-store dimension limit. Resize calculations run through `ResizeObserver`. Unmounting cancels frames and disconnects observers and listeners. The fallback without intersection tracking is static. A pause freezes the scene, and the preference is shared with Accessibility settings through the local `nvip.ambient-motion.v1` key. System reduced motion, NVIP reduced motion, and high contrast suspend the decorative sky without altering that stored preference.

The account form remains separate from the imagery on desktop and precedes the image panel on narrow screens. The locally served 1440 × 856 WebP preserves the center and main rings of *The Day the Earth Smiled* (PIA17172), a natural-color Cassini mosaic from July 19, 2013. The cropped panel credits NASA/JPL-Caltech/SSI. Its orbital lines are illustrative decoration. [NASA image record](https://science.nasa.gov/resource/the-day-the-earth-smiled/) · [JPL image use policy](https://www.jpl.nasa.gov/jpl-image-use-policy/)

## Review

Local Chromium captures are under `frontend/playwright/.cache/task11-visual/`. The set includes landing, login, and Hub at 1440, 1024, 390, and 320 CSS pixels. It includes before-and-after views, a scientific workspace and chart, the combined high-contrast and 200% text state, and the mark and favicon at 16, 24, 32, 48, and 160 px. The folder is ignored by Git.

Task 11B.1 captures are under `frontend/playwright/.cache/task11b1-visual/`. Pixel samples taken from the rendered hero backgrounds gave a minimum measured text contrast of 5.61:1 in the default theme across 320, 390, 1024, and 1440 CSS pixels. The sampled high-contrast heroes at 320 CSS pixels and 200% text reached at least 12.88:1.

Task 11B.2 screenshots and the hero entrance image sequence are under `frontend/playwright/.cache/task11b2-visual/`. They include 1440 px desktop, 390 px mobile, and 320 px with reduced motion, high contrast, and 200% text.

Task 11B.3 idle recordings and desktop, tablet, mobile, and accessibility screenshots are under `frontend/playwright/.cache/task11b3-visual/`.

Task 11B.3.1 places Hub particles above the hero gradient in the upper sky. The Hub uses slightly larger stars, faster depth layers, and a wider range of twinkle brightness so the motion stands out against the ISS photograph. On small screens, the canvas fades out above the welcome copy. The Hub recording and before-and-after frames are under `frontend/playwright/.cache/task11b31-visual/`.

## Scientific workspaces

Use `workspace.css` for shared analytical treatments and each destination’s stylesheet for its specific presentation. Compact workspace headers and control strips separate route context from the controls. `WorkspaceSections` uses router fragment links to focus sections or headings while preserving the current query and navigation context. Display links to results or exports when the corresponding state exists. Keep workspace accents, keyboard focus, and text labels for active filters and selected views.

Catalog tables use an internal scroll region and sticky headers. Keep counts tied to the current returned set, show submitted filters separately from form drafts, and put units with their numeric columns. Candidate summaries pair the mission with the source disposition and retain distinct transit, host, and research-priority sections. In the labs, keep plots and imagery prominent, with exact values, metadata, and exports close to the result. AI outputs have a separate area, and classifier margins retain the exact returned value and uncalibrated scale. For Earth Observation, keep raster extents, alignment guidance, mask limitations, and the model provenance attached to the comparison.

Research views distinguish source authorship, citations, drafts, and unavailable retrieval or generation. Scientific Analytics shows a repository snapshot with separate mission cohorts and an exact-data view. Dashboard Builder shows import, profile, filter, visualization, and export stages as they become available, and its processing remains local. Behind the Science pairs the architecture states with text and distinct border patterns, with the full text alternative and proposed infrastructure labels preserved.

Let controls wrap and let columns stack when their content needs more space. Keep wide tables and plots in named, keyboard-reachable scroll regions. Use the existing reduced-motion settings and chart palettes. Result panel entrances leave displayed values constant. Keep continuous motion on the public-facing scenes.

Behind the Science selects the public or workspace shell from the current session or preview. Keep the canonical `/methodology` route and existing section fragments. Light Curve Lab places optional scientific playback beneath the plot and uses a separate outlined marker plus a textual readout. The global master toggle applies to atmospheric sound, effects, and this scientific voice. See [the audio system](AUDIO_SYSTEM.md).
