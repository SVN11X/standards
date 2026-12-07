# Programmatic Video: Remotion, HyperFrames and Launch Promos

Distilled guidance from `remotion-dev/remotion` (Remotion License, see upstream terms), `heygen-com/hyperframes` (Apache-2.0/check upstream terms), `alexgreensh/anidoodle` (MIT), `bangtutorial/bang-motion` (MIT), `gl-transitions` (MIT), `Vincentwei1021/video-shotcraft` (Apache-2.0) and `latent-spaces/brag` (MIT).

## Choosing the engine

| Need | Engine | Why |
| --- | --- | --- |
| Data-driven React composition with typed props and frame-exact hooks (`useCurrentFrame`, `spring`, `interpolate`) | Remotion (`video-explainer`) | Frame-accurate determinism and React component reuse |
| Self-contained HTML/CSS timeline compositions or batch batching from static DOM | HyperFrames | HTML/CSS layout with timeline markers and fast DOM composition |
| Real repository showcase using live Playwright screenshots or scrolling captures | Video Shotcraft + Remotion (`repo-launch-video`) | Integrates authentic UI captures instead of mocked boxes |
| Lightweight SVG/CSS explainer animations with code highlighting animations | Anidoodle / Bang Motion | Lower runtime overhead when full video encoding is optional |

## Core composition rules

- Compute every pixel transform and opacity strictly from `frame` and `fps` (`useCurrentFrame()`). Never rely on CSS wall-clock transitions inside rendered Remotion/HyperFrames scenes, because capture timing drifts across frames.
- Clamp `interpolate(frame, inputRange, outputRange, { extrapolateLeft: "clamp", extrapolateRight: "clamp" })` unless overshoot is explicitly desired.
- Use `gl-transitions` GLSL shaders only when transitioning between discrete raster captures, keeping transition durations between 200 ms and 450 ms.
- Prepare raw assets (background removal, upscaling) with `scripts/media.py` before rendering so heavy video jobs never stall waiting on preprocessing.

## Launch videos (`repo-launch-video`)

1. Start a local build of the target app and record genuine viewport captures (`360 px` and `1280 px`) with standard Playwright (never CloakBrowser).
2. Composite captures cleanly with captions, cursor focus rings and semantic step callouts (`storyboard-validate` checked first).
3. Enforce max concurrency 1 on render commands (`npx remotion render <entry-point> <composition-id> <output-location>` uses the `heavy_job` lock).

## Pre-delivery check

- Run `python scripts/media.py extract-keyframes <video> --out-dir <tmp>` to capture frames at `0%, 25%, 50%, 75%, 100%`.
- Run `python scripts/media.py video-check <video>` to verify streams, non-silent audio, `-1 dBTP` ceiling and zero unexpected black intervals.
