---
name: motion-create
description: Create programmatic video, web motion choreography, interactive 3D WebGL scenes, Blender 3D assets, technical explainers and media asset preparation. Use only when the router picks a motion, video, 3D or media recipe (web-motion-upgrade, video-explainer, repo-launch-video, technical-explainer, scene-3d-web, scene-3d-blender, media-asset-prep), never for general UI edits or out-of-domain repositories.
---

# motion-create

Produce programmatic video, 3D scenes, procedural audio and technical explainers from verifiable code and deterministic media pipelines. Keep all source scripts beside the project and verify renders with objective checks instead of visual guesswork.

## Ground rules

- Talk to the owner in their language. Write code, comments and docs in English.
- Stay strictly within the active recipe (`web-motion-upgrade`, `video-explainer`, `repo-launch-video`, `technical-explainer`, `scene-3d-web`, `scene-3d-blender` or `media-asset-prep`).
- Never install external skill packs or copy upstream skills in raw form. Use the distilled references below.
- Never replace Playwright with `cloakbrowser` for local builds or tests.
- Keep paid media generation behind `scripts/guardrails.py` budget checks and explicit owner confirmation.
- Heavy CPU/GPU commands (`remotion render`, `blender`, `manimgx`, `realesrgan`, `comfyui`) run serialized with concurrency 1 via `heavy_job`.

## Mandatory engineering safeguards

1. Reduced motion: read `prefers-reduced-motion` in CSS (`@media (prefers-reduced-motion: reduce)`) and in JS animation loops, `gsap.matchMedia()`, Motion `<MotionConfig reducedMotion="user">` and Lenis `respectReducedMotion: true`.
2. GPU cleanup: dispose every `BufferGeometry`, `Material`, `Texture`, `RenderTarget` and `WebGLRenderer` on unmount in Three.js scenes.
3. Video quality gate: validate the storyboard before rendering (`python scripts/media.py storyboard-validate`), extract 5 evenly spaced frames at 0, 25, 50, 75 and 100% (`python scripts/media.py extract-keyframes`) and run loudness, clipping and black-frame checks (`python scripts/media.py video-check`).
4. Artifact hygiene: keep `.blend` masters and heavy renders out of normal Git history unless configured with Git LFS in `.gitattributes`.
5. Graceful degradation: run `python scripts/readiness.py --tools --json` before invoking optional binaries (`ffmpeg`, `rembg`, `blender`, `manimgx`, `realesrgan-ncnn-vulkan`).

## Progressive references

Read only the reference file that matches the routed recipe:

- Programmatic React video, HTML timeline composition, capture promos and transitions: `references/remotion-and-hyperframes.md`.
- Web microinteractions, timeline choreography, Web Audio / Tone.js SFX and voice/loudness checks: `references/motion-craft-and-audio.md`.
- Interactive Three.js scenes, image-to-3D meshes, papercraft shaders and glTF optimization: `references/threejs-and-img2threejs.md`.
- On-demand `blender-mcp` modeling, lighting and multi-angle viewport verification: `references/blender-workflow.md`.
- ManimGX GPU explainers, isometric exploded views, Excalidraw/Mermaid diagrams and 5-keyframe visual review: `references/explainers-and-styles.md`.

## Workflow

1. Check tool availability with `python scripts/readiness.py --tools --json` when external binaries are needed.
2. Prepare background-free sprites or upscaled frames first with `python scripts/media.py remove-bg` and `python scripts/media.py upscale` (deterministic CLI, no LLM).
3. Author scene components, timeline math or Blender graphs in small deterministic modules, enforcing reduced-motion and GPU `dispose()`.
4. Validate storyboard JSON with `python scripts/media.py storyboard-validate <file> --repo .`.
5. Render one serialized job at a time (`heavy_job` lock) into an ignored/temp output path.
6. Verify output with `python scripts/media.py video-check` and `python scripts/media.py extract-keyframes`, inspect all 5 keyframes (`0%, 25%, 50%, 75%, 100%`), and run Playwright/browser tests (`measure_page.mjs --axe`) for web scenes.
