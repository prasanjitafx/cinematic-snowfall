# Cinematic Snowfall (Blender 5.0+)

A hybrid Geometry Nodes falling-snow extension for **Blender 5.0+** featuring bundled semi-realistic organic snowflake PNGs, camera-relative infinite snow volume wrapping, switchable Procedural and Simulation Zone physics, a Cycles + EEVEE translucent/glint shader, and a clean N-panel UI.

## Features
- **Realistic Soft Flake Textures**: Ships 6 organic 512×512 RGBA frosted snow flake textures in `assets/textures/` (`soft_cluster_a`, `soft_cluster_b`, `frosted_puff`, `granular_specks`, `bokeh_flake`, and `soft_graupel`). Also supports custom PNG/EXR/TGA folders or single images.
- **Hybrid Physics Engine**:
  - **Procedural (Instant)**: Zero-bake, scrubbable falling snow with size-coupled terminal velocity, wind + multi-octave gusts, 4D air turbulence, leaf-like flutter, and 3D tumbling.
  - **Simulation Zone (Bakeable)**: Stateful velocity/inertia physics with aerodynamic drag, wind gusts, turbulence drift, and baking support.
- **Camera-Relative Volume**: Seamlessly wraps snow around the active camera with near/far distance fading so flakes never clip the lens.
- **Cycles & EEVEE Ready**: Unified shader with alpha clipping/blending, backlit translucency, icy tint, and view-angle crystal glint sparkle.
- **N-Panel Controls**: Located in `3D Viewport` → `N` → **Snowfall**, with 4 built-in presets (*Light Flurries*, *Steady Snow*, *Cinematic Heavy*, *Blizzard*).

## Installation in Blender 5.x
1. Download `cinematic_snowfall-1.0.0.zip` from the [Releases](https://github.com/prasanjitafx/cinematic-snowfall/releases) page (or build/zip this repository).
2. In Blender, go to **Edit → Preferences → Get Extensions → dropdown (▾) → Install from Disk...**
3. Select the `.zip` file and enable **Cinematic Snowfall**.
4. Open the 3D Viewport sidebar (`N`), switch to the **Snowfall** tab, and click **Create Snowfall Rig**.

## Regenerating / Adding Custom Textures
Drop any transparent PNG/EXR/TGA snowflake images into a folder, switch **Textures** in the N-panel to **Custom Folder / Image**, select your folder, and click **Reload Textures**.
