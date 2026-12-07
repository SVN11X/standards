# Blender 3D Modeling and Viewport Verification (`scene-3d-blender`)

Distilled from `ahujasid/mcp-for-blender` (formerly `blender-mcp`, GPL-3.0, status `assess` in `settings/mcp/catalog.yml`) and Blender Python API conventions.

## Activation and serialization

- Load `blender-mcp` (`launch: [uvx, mcp-for-blender]`) ONLY when the router returns `scene-3d-blender` and `"blender-mcp"` in `mcp_required`. Never keep it active globally.
- Every headless `blender -b ...` render or bake command runs serialized through `resources.heavy_job_lock` (concurrency 1) so it does not compete with local models or parallel builds for VRAM/CPU.
- Check `python scripts/readiness.py --tools --json` to confirm `blender` exists on `PATH` before issuing render jobs.

## Scene structure and preservation

- Save the editable `.blend` master file cleanly beside intermediate exports in an ignored or LFS-tracked assets folder (never commit raw `.blend` binaries or PNG frame sequences to normal Git history).
- Organize collections explicitly: `Camera_Rig`, `Lighting`, `Hero_Mesh`, `Props`. Name materials and meshes semantically in English.
- Apply non-uniform transforms (`Ctrl+A` / `bpy.ops.object.transform_apply`) before exporting `.glb`/`.stl` so downstream Three.js or CAD scale remains `1.0`.
- When exporting for the web (`scene-3d-web` step after `scene-3d-blender`), export `.glb` with embedded PBR textures, keep polygon budget documented, then optimize with `glTF-Transform`.

## Multi-angle viewport proof

Never stop after executing scene-building Python calls in Blender without visual proof:

1. Render at least three canonical camera angles (front/hero 3/4, top/orthographic silhouette, detail closeup) into a temporary directory using `Cycles` (low preview samples first, higher samples for final stills) or `EEVEE`.
2. Inspect contact shadows, clipping/intersections, scale proportions and lighting contrast across all rendered angles.
3. For turntable animations rendered to `.mp4`, pass the output through `python scripts/media.py extract-keyframes` (`0/25/50/75/100%`) and `video-check`.
