# NVIP frontend imagery

The public landing, authentication, Exploration Hub, and Exoplanet Discovery pages serve local WebP derivatives from `public/imagery/`. Original release pages give scientific context and full-resolution downloads. The pages credit imagery where it appears and use CSS cropping for composition. The landing page also lists its imagery credits in the footer and labels conceptual illustrations. The chart contains published Webb observations.

| Local asset | Original source | Creator credit | Usage |
| --- | --- | --- | --- |
| `crescent-jupiter.webp` | [A View of Crescent Jupiter from Juno](https://science.nasa.gov/photojournal/a-view-of-crescent-jupiter-from-juno/) | Image data NASA/JPL-Caltech/SwRI/MSSS. Image processing Kevin M. Gill © CC BY. | The source explicitly marks the processing CC BY and does not specify a version. The derivative is re-encoded as WebP. |
| `hubble-jupiter-opal.webm`, `hubble-jupiter-opal.webp` | [OPAL 2024 Jupiter Rotation](https://science.nasa.gov/asset/hubble/opal-2024-jupiter-rotation/) | NASA, ESA, Amy Simon (NASA-GSFC). Image processing by Joseph DePasquale (STScI). | [STScI content use policy](https://www.stsci.edu/copyright). Cropped and re-encoded for silent playback, with a poster extracted from the clip. The sequence projects January 2024 Hubble images onto a rotating sphere. |
| `cassini-saturn-jewel.webp`, `cassini-saturn-jewel-mobile.webp` | [Jewel of the Solar System, PIA17474](https://science.nasa.gov/image-detail/amf-pia17474/) | NASA/JPL-Caltech/SSI/Cornell | [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/). The desktop and mobile WebP versions retain the mosaic’s natural color. The landing composition adds a slow camera move, a decorative star field and atmospheric lighting. |
| `cassini-saturn-rotation.mp4`, `cassini-saturn-rotation.webp` | [Staring at Saturn, PIA21047](https://science.nasa.gov/resource/staring-at-saturn/) | NASA/JPL-Caltech/Space Science Institute | [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/). Retained comparison assets from the prior hero. The landing credit links to NASA’s original April 2016 observation. |
| `wasp-39b.webp` | [Artist’s Impression of WASP-39 b and Its Star](https://esawebb.org/images/weic2213a/) | NASA, ESA, CSA, and J. Olmsted (STScI) | ESA/Webb CC BY 4.0. Resized and re-encoded. Used in the landing and Hub Exoplanet Explorer panels, the Explorer account panel, and Exoplanet Discovery with an artist’s concept label. |
| `yukon-delta.webp` | [Yukon Delta, Alaska](https://science.nasa.gov/earth/earth-observatory/yukon-delta-alaska-72762/) | NASA Earth Observatory image created by Jesse Allen and Robert Simmon using USGS Landsat data | NASA Earth Science reuse policy applies. The release credits NASA Earth Observatory and USGS data and carries no separate copyright restriction. Resized and re-encoded. |
| `webb-deep-field.webp` | [Webb Delivers Deepest Infrared Image of Universe Yet](https://esawebb.org/images/webb-first-deep-field/) | NASA, ESA, CSA, and STScI | ESA/Webb CC BY 4.0. Re-encoded. Used in the Research Center destination previews, the Research Discovery hero, and the Researcher account panel. |
| `wasp-39b-transits.webp` | [Hot Gas Giant Exoplanet WASP-39 b (NIRSpec Transit Light Curves)](https://esawebb.org/images/weic2213c/) | NASA, ESA, CSA, and L. Hustak (STScI). Science credited to the JWST Transiting Exoplanet Community Early Release Science Team. | ESA/Webb CC BY 4.0. Resized and re-encoded. The full chart is preserved, including its artist’s concept background. |
| `cosmic-cliffs.webp` | [NIRCam Image of the Cosmic Cliffs in Carina](https://esawebb.org/images/weic2205a/) | NASA, ESA, CSA, and STScI | ESA/Webb CC BY 4.0. Re-encoded as WebP and cropped in the shared sign-in and registration layout. |
| `iss-earth-horizon.webp` | [The Galaxy Next Door](https://science.nasa.gov/earth/earth-observatory/the-galaxy-next-door/) | Image courtesy of the Earth Science and Remote Sensing Unit, NASA Johnson Space Center. ISS Expedition 73, photograph ISS073-E-1198989. | [NASA astronaut photography reuse terms](https://eol.jsc.nasa.gov/FAQ/). The NASA Earth Observatory release was cropped, resized, and re-encoded for the Hub hero. |

The Hub also reuses the credited WASP-39 b concept, Yukon Delta observation, and Webb deep field. Its SVG analytics illustration contains no measured data.

Usage terms are available from [NASA Images and Media](https://www.nasa.gov/nasa-brand-center/images-and-media/), [NASA Earth Science](https://science.nasa.gov/earth/faq/), and [ESA/Webb](https://esawebb.org/copyright/). The ESA/Webb license is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). NVIP is an independent academic project.

## Voices of the Universe

`public/audio/narration/starlight-1.mp3` through `starlight-3.mp3` are an original NVIP script rendered offline with the `am_michael` stock voice from [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M), licensed under Apache 2.0. The three masters run approximately 10.66, 11.41, and 14.53 seconds. Sentence cue offsets derive from the rendered audio. The recordings are educational narration. NVIP’s scientific sonification is a separate feature.

## Earth Observation comparison files

The Yukon Delta Landsat 7 observation above is also used in Earth Discovery and Satellite Gallery as an educational scene.

The April 1, 2018 and April 1, 2019 DynamicEarthNet demo JPEGs were copied byte for byte from the existing project examples. Source is DynamicEarthNet by Toker et al., compressed RGB by Vincent et al., under CC BY-SA 4.0. No quality mask came with these files. The project demo does not provide exact site, sensor or product identifiers for the JPEGs.

- [DynamicEarthNet archive](https://mediatum.ub.tum.de/1650201)
- [SitsSCD compressed RGB distribution](https://github.com/ElliotVincent/SitsSCD)
- [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
- [Project model release and attribution](../models/paired-land-cover-v1/README.md)

SHA-256 for dynamic-earthnet-2018.jpg is a95bca696a4a57e5de9ec765d8a5e19ccf57d0459a6611f2c653a6c3db15b324. SHA-256 for dynamic-earthnet-2019.jpg is 6c3f0c2446cc3d8482f52a75874cd81945f0a914eada247adfe4f9d291b09c68.

## Instrumental background music

Music and recordings by Kevin MacLeod (Incompetech). Each publisher page links the recording by ISRC and explicitly offers it under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/legalcode.en). This grant allows copying, redistribution, and adaptation, including in the repository and on the website, with the creator credit, license link, and modification notice. NVIP displays these credits in the landing footer and Sound & Atmosphere. The licensed files retain track, creator, license, source, and modification tags.

NVIP used MP3 source bytes from Incompetech's own downloads and prepared stereo 80 kbps Ogg Opus excerpts with level matching, light peak limiting where needed, and blended boundaries, plus matching stereo 96 kbps MP3 siblings (`*.mp3`) for Safari, iOS WebKit, and other browsers without Ogg Opus decoding. Source spans include the overlapping audio used at the loop boundary.

| Original track and preview | Workspace | Local file | Source span | Loop length | Compressed bytes |
| --- | --- | --- | ---: | ---: | ---: |
| [Almost New](https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1800008) | Landing, sign-in, registration, and Hub | `almost-new.ogg` | 0–98.90 s | 97.90 s | 993,039 |
| [Clean Soul](https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1300033) | Exoplanet Explorer | `clean-soul.ogg` | 0–86.95 s | 85.90 s | 871,266 |
| [Friday Morning](https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100224) | Earth Observation | `friday-morning.ogg` | 0–101.35 s | 100.50 s | 1,019,380 |
| [Backed Vibes (clean)](https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100479) | Research Center and Analytics & Insights | `backed-vibes-clean.ogg` | 4.22–92.94 s | 88.54 s | 898,092 |

The four Ogg excerpts total 3,781,777 bytes. The four MP3 alternatives total 4,477,938 bytes. The browser selects a compatible recording for the active section.
