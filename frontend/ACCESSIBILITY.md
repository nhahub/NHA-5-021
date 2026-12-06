# NVIP accessibility and inclusive design

NVIP uses WCAG 2.2 Level AA as an engineering target. Browser tests, axe scans, and measured contrast cover the tested states. See the [W3C recommendation](https://www.w3.org/TR/WCAG22/) and the [accessibility baseline](ACCESSIBILITY_BASELINE.md).

## Settings and persistence

Public and account pages link to **Accessibility**. On the Hub, open **Account and Settings**. The workspace **Accessibility settings** disclosure applies changes while the current analysis stays open. It uses native disclosure and form controls. Escape closes it and returns focus to its summary. Sound preferences use the existing controls and local storage. The accessibility restore action affects the accessibility fields.

| Field | Values | Default |
| --- | --- | --- |
| `high_contrast` | Boolean | `false` |
| `text_scale` | Integer 100, 125, 150, or 200 | 100 |
| `reduced_motion` | Boolean | `false` |
| `chart_palette` | `default`, `colorblind`, or `monochrome` | `default` |

The provider validates each field in `nvip.accessibility.v1` and applies the result to attributes on the document root. Invalid values fall back field by field. Invalid JSON or unavailable storage falls back to defaults. When storage is blocked, settings still work for the current page session. The stored object contains the four preferences.

Settings are browser-local. A saved `reduced_motion: true` requests reduced motion on any device. With the setting off, NVIP plays its animations even when the device requests reduced motion.

## Contrast, enlargement, and motion

- High contrast overrides the midnight surface, text, border, semantic accent, and focus tokens. Text on principal image overlays gets an opaque backing while the adjacent image remains visible. Links, selected navigation, and disabled controls have non-color cues.
- Text scale changes the root font size relative to the browser preference. Menus and labels wrap, cards grow, and wide scientific plots and tables have named scrolling regions. Plots derive label size from the computed root font size.
- Turn on **Reduce motion** in Accessibility to pause decorative animation throughout NVIP. The hero keeps its static headline and imagery, links move instantly to their target, and the illustrative transit remains available through its position slider.
- The narrated starlight encounter uses local audio with captions and a transcript. Master sound and effects volume apply to narration. Narration temporarily lowers the soundtrack.
- Light Curve Lab sonification is explicitly started. Its controls, progress, current data values, and state are available without hearing, and exact measurements remain accessible. Reduced motion does not disable user-requested audio. Master sound silences it immediately.
- Skip links and post-navigation focus reach the main landmark. Page titles identify the current route. Mobile disclosures support Escape and return focus. Loading, errors, updated catalog counts, and completed scientific analyses provide text or live status.

## Scientific alternatives

| Interface | Accessible scientific information |
| --- | --- |
| Catalog and Candidate Observatory | Named and scrollable tables or measurement lists expose mission, ID, disposition, units, and missing values. |
| Light Curve Lab | The plot is supplemented by axis and flux-range descriptions, transformation details, supplied phase parameters, input exclusions, a paginated table of all valid measurements, and CSV exports. Keyboard buttons zoom or pan without dragging. The transit simulator exposes labeled sliders, depth, and brightness. Its diamond cursor is distinguishable by shape. |
| Scientific Analytics | Chart titles, units, cohorts, summaries, exact values, and missing-data denominators accompany patterned plots. |
| Dashboard Builder | Chart titles, axis descriptions, table alternatives, statistics, and result status remain available with the local-only upload and export workflow. |
| AI Analysis Lab | Visible outcomes and a completion announcement distinguish model classifications, uncalibrated margins, source dispositions, and follow-up scores. Rubric meters are labeled and have adjacent numeric values. |
| Earth Observation | Named earlier and later imagery, keyboard reveal and opacity controls, model identity, comparison coverage, and directional change values accompany the overlay. Scientific mask colors retain the original mapping. Text describes the metrics and limitations of the estimates. |

The default palette preserves NVIP colors. Colorblind-friendly and monochrome palettes apply to Light Curve Lab, Scientific Analytics, Dashboard Builder, and priority meters. Distinct marker shapes and grouped bar patterns supplement color. The palette applies to presentation and image export while the underlying measurements, statistics, labels, and classifications retain their original values.

## Verification

Run `npm.cmd run test:a11y` for recorded axe states and `npm.cmd run test:e2e -- inclusive-design.spec.js` for preferences, keyboard operation, computed contrast, charts, and narrow layout. `npm.cmd test` exercises preference validation and chart encodings. See the [testing guide](TESTING.md) for full regression and local live commands.

Manual screen reader, speech input, and export legibility testing remain open. Check announcement timing, table navigation, and native select behavior with representative assistive technologies. Findings involving rendered imagery, gradients, and Plotly layers require a rendered-background assessment. The baseline records the components and next checks.

The header’s **Background music** button starts enabled and remembers your choice. Muting music leaves interaction sounds, narration and light-curve playback available. **Master sound** in settings controls all site audio.
