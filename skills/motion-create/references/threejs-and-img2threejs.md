# Interactive 3D Web Scenes: Three.js, img2threejs and glTF Hygiene

Distilled from `mrdoob/three.js` (MIT), `pmndrs/react-three-fiber` (MIT), `donmccurdy/glTF-Transform` (MIT), `img2threejs/img2threejs` (Apache-2.0) and `xikhar/papercraft` (MIT).

## Architecture and loading (`scene-3d-web`)

- Only add Three.js / React Three Fiber when spatial interaction or geometry inspection conveys real information (never for a decorative spinning logo).
- Load the 3D canvas lazily (`React.lazy` or dynamic `import()`) with an accessible `fallback` card or static diagram so initial HTML and Core Web Vitals stay fast and WebGL failures degrade gracefully.
- Compress external `.glb` assets beforehand using `@gltf-transform/cli` (`npx @gltf-transform/cli optimize input.glb output.glb --compress draco --texture-compress webp --texture-size 1024`). Keep textures <= 2048 px on web targets.

## Mandatory GPU lifecycle and reduced motion

- Track every dynamically created `BufferGeometry`, `Material`, `Texture`, `DataTexture` and `WebGLRenderTarget` and call `.dispose()` inside cleanup (`useEffect` return or component teardown).
- Release renderer resources (`renderer.dispose()`, `controls.dispose()`) and cancel `requestAnimationFrame` handles on unmount, accounting for React StrictMode double invocation.
- Guard all auto-rotation, orbital drift and procedural vertex shaders with `window.matchMedia("(prefers-reduced-motion: reduce)")`: render a clean static key angle at frame 0 while still permitting explicit user pointer/keyboard rotation.
- Pause the render loop when the container is off-screen (`IntersectionObserver`) or `document.hidden` is true.

## Image-to-3D and Papercraft patterns

- When turning flat diagrams or sprites into layered 2.5D/papercraft relief scenes (`img2threejs` / extruded vector layers), remove backgrounds deterministically first with `python scripts/media.py remove-bg`.
- Quantize layer depths on small integer multiples and bake lighting/ambient occlusion where possible so low-power mobile GPUs hold >= 60 fps.
- Verify the live canvas via Playwright (`tests/web/`) with zero WebGL or console errors, a reduced-motion static check and responsive screenshots at 360 px and 1280 px.
