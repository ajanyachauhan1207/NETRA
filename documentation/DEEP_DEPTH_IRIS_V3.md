# NETRA — Deep-Depth Mechanical Iris Evolution (V3.0)

## 1. Deep Navy-Blue & Burnished Amber Palette
- [ColorController.ts](file:///d:/netra/apps/frontend/src/engine/ColorController.ts), [IrisController.ts](file:///d:/netra/apps/frontend/src/engine/IrisController.ts), [iris.frag](file:///d:/netra/apps/frontend/src/shaders/iris.frag)
- Primary iris shifted to deep navy blue (`#071633`), royal/cobalt blue (`#1e66ff` / `#2589ff`), vibrant sapphire, and icy blue-white highlights, contrasted against a burnished amber/copper inner collarette (`#e69d2c` / `#f5b841`).

## 2. Noticeable Biological Pupil Dilation + Radial Iris Deformation
- [IrisController.ts](file:///d:/netra/apps/frontend/src/engine/IrisController.ts): Expanded configurable range to `[MIN_PUPIL_RADIUS = 0.58, MAX_PUPIL_RADIUS = 1.42]` with state-driven targets (`idle=1.04 ± 0.095` breathing, `volt/processing=0.72`, `oracle/deep_analysis=0.64 ± 0.11`, `aurora=1.14`, `ragnar/error=0.68`, `nexus/generating=1.26`).
- [iris.vert](file:///d:/netra/apps/frontend/src/shaders/iris.vert): Added radial vertex deformation (`dilationDelta`) so iris fibers compress/stretch around the pupil boundary as it dilates and contracts.

## 3. 3D Mechanical Depth, Inertia Rings & Parallax
- [AnimationEngine.ts](file:///d:/netra/apps/frontend/src/engine/AnimationEngine.ts): Asymmetric mechanical inertia (`accelRate = 1.65*dt` on ramp-up, `0.95*dt` on coast-down) across `idle (0.32)`, `listening (1.45)`, `processing (2.15)`, `analyzing (2.85)`, `success (0.75)`, `error (0.42)`.
- [OrbitalRings.tsx](file:///d:/netra/apps/frontend/src/components/Eye/OrbitalRings.tsx): 3D depth-separated groups (`innerFrameRef` `z=-0.025..-0.04` with 48 metallic ticks, `primaryAssemblyRef` `z=-0.09..-0.14` with brushed torus + 24 nodes + scanning arcs, `outerTechRef` `z=-0.19..-0.26` with anodized outer torus + 36 indicators) with per-layer mouse parallax (`0.03`, `0.065`, `0.105`).
- [EyeLighting.tsx](file:///d:/netra/apps/frontend/src/components/Eye/EyeLighting.tsx): Deep navy ambient (`#1b3a70`), crisp sapphire key (`#dcebff`), and warm amber rim (`#f5a638`).

## 4. 4-Layer Dense Granular Particle Belt
- [ParticleFieldController.ts](file:///d:/netra/apps/frontend/src/engine/ParticleFieldController.ts): Increased default count to `14,000` (`5,500` on low-core/mobile, `800` on `prefers-reduced-motion`).
- [FluidParticles.tsx](file:///d:/netra/apps/frontend/src/components/Eye/FluidParticles.tsx), [fluidParticles.vert](file:///d:/netra/apps/frontend/src/shaders/fluidParticles.vert), [fluidParticles.frag](file:///d:/netra/apps/frontend/src/shaders/fluidParticles.frag): 4 interconnected orbital belts (`Inner`, `Primary`, `Outer`, `Background Volumetric Field` at `z=-1.65..-3.4`) with deep navy, sapphire, icy white, and gold grain highlights.
