# Web Motion Craft, Transitions and Procedural Audio

Distilled from `motiondivision/motion` (MIT), `Tonejs/Tone.js` (MIT), `lottiefiles/dotlottie-web` (MIT), `Jakubantalik/transitions.dev` (Transitions.dev source-available license: free in apps, no pack redistribution), `kute.js` (MIT) and `lax.js` (MIT).

## Web motion choreography (`web-motion-upgrade`)

- Start with native CSS (`@starting-style`, `View Transitions API`, `animation-timeline: view()`) and `DESIGN.md` tokens. Add `motion` (React/DOM) only for spring physics, shared layout (`layoutId`) or exit orchestration that CSS cannot express.
- Wrap Motion trees in `<MotionConfig reducedMotion="user">`. Inside custom animations read `useReducedMotion()` or `window.matchMedia("(prefers-reduced-motion: reduce)")` and replace spatial travel with instantaneous state or subtle opacity fades.
- Prefer compositor-only properties (`transform`, `opacity`, `clip-path`). Never animate layout geometry (`width`, `height`, `top`, `left`) across large lists.
- For Lottie micro-illustrations use `@lottiefiles/dotlottie-react` / `@lottiefiles/dotlottie-web` (`dotLottie` binary compression cuts bundle size relative to raw JSON). Stop playback when `prefers-reduced-motion: reduce` matches or when `IntersectionObserver` reports off-screen.
- Keep `transitions.dev` / `kute.js` / `lax.js` single-purpose: never load two timeline engines in one route.

## Procedural audio and SFX with Tone.js

- Generate subtle UI clicks, whooshes and ambient stingers deterministically via Web Audio / Tone.js only after explicit user interaction (`await Tone.start()`), honoring browser autoplay policy.
- Dispose every synthesized instrument and `Transport` event (`synth.dispose()`) on unmount so audio contexts do not leak across StrictMode double mounts.
- Mute all procedural SFX automatically when a `prefers-reduced-motion` or site mute preference is active, and provide a visible mute toggle.

## Rendered track audio hygiene

When muxing narration (`gemini-media` or local TTS such as Kokoro/Whisper alignment) or Tone.js stems into MP4 deliverables:

- Target integrated loudness near `-14 LUFS` for web/explainer playback.
- Fail any deliverable with `true_peak_dbtp > 0` (`video-check` reports hard clipping) and warn above `-1 dBTP`.
- Verify zero unintended silence stretches longer than `2.5 s` using `python scripts/media.py video-check`.
