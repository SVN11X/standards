# Technical Explainers, Diagrams and 5-Keyframe Inspection

Distilled from `academa-labs/manimgx` (MIT source, GPL-3.0-or-later prebuilt wheels; `manimgx preview`, `manimgx render`, `manimgx inspect`), `ManimCommunity/manim` (MIT), `excalidraw/excalidraw` (MIT), `mermaid-js/mermaid` (MIT), and `anatomy` / isometric exploded-view patterns.

## Choosing the explainer format (`technical-explainer`)

| Subject | Tool | Deliverable |
| --- | --- | --- |
| Mathematical proofs, linear algebra, algorithm step traces | Manim / `ManimGX` (GPU accelerated when available) | `.mp4` verified by `extract-keyframes` + `video-check` |
| Software/architecture schematics and sequence diagrams | Mermaid or Excalidraw (source `.mmd`/`.excalidraw` kept in repo) | Vector SVG / inline diagram with contrast checked |
| Hardware/system internals and exploded component layers | Isometric exploded diagram (`anatomy explainer`) with interactive hotspots | HTML/SVG accessible widget with keyboard navigation |

## Explainer quality rules

- Explain before decorating: label axes, units, inputs, transformations and invariant quantities at first appearance.
- Keep ManimGX render jobs serialized under `heavy_job` concurrency 1 and degrade gracefully when `manimgx` is absent on the machine (`readiness.py --tools --json` reports fallback to HTML/SVG or standard Python animations).
- Keep scene scripts modular (one concept per scene class) and enforce contrast >= 3:1 for graphical marks and >= 4.5:1 for labels on dark and light backdrops (Okabe-Ito colorblind-safe palette when encoding > 2 categories).

## 5-Keyframe visual verification contract

Whenever `video-explainer`, `repo-launch-video`, `technical-explainer` or turntable `scene-3d-blender` produces a video:

1. Validate captions and pacing first via `python scripts/media.py storyboard-validate <storyboard.json> --repo .`.
2. Extract 5 deterministic frames across the full timeline (`0%, 25%, 50%, 75%, 100%`):
   `python scripts/media.py extract-keyframes <video.mp4> --out-dir <tmp_frames>`.
3. Inspect every frame with a vision model (`settings/models.yml` `inspect 5-keyframe strips`) or owner review to catch blank intros, clipped text, out-of-frame formulas, overlapping labels or cut-off endings before accepting the render.
4. Confirm audio loudness and zero black frames via `python scripts/media.py video-check <video.mp4>`.
