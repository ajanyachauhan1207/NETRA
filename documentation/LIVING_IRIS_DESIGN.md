# NETRA — Living Iris & Granular Orbital Particle Belt Implementation

## 1. Centralized Animation & State Controller
- [AnimationEngine.ts](file:///d:/netra/apps/frontend/src/engine/AnimationEngine.ts) — Added `setEyeState()` mapping `idle`, `processing`, `deep_analysis`, `research`, `generating`, `error`, and `success`, plus smooth `ringSpeed`, `ringDirection`, `outwardFlow`, `syncAlign`, `reducedMotion`, and `performanceMode` interpolation.
- [IrisController.ts](file:///d:/netra/apps/frontend/src/engine/IrisController.ts) & [ColorController.ts](file:///d:/netra/apps/frontend/src/engine/ColorController.ts) — Warmed palette (warm turquoise, deep petrol blue, burnished gold/amber, champagne highlights, restrained amber-red error) and implemented organic multi-harmonic pupil dilation clamped to `[MIN_PUPIL_RADIUS=0.72, MAX_PUPIL_RADIUS=1.24]`.

## 2. Biological Iris, Pupil, Impulses & Orbital Rings
- [pupil.frag](file:///d:/netra/apps/frontend/src/shaders/pupil.frag) — Organic pupillary ruff micro-variation, warm honey/amber inner boundary, and depth reflections.
- [iris.frag](file:///d:/netra/apps/frontend/src/shaders/iris.frag) — Deep petrol stroma, burnished gold/copper collarette, and brighter champagne-white fiber-aligned neural impulses.
- [OrbitalRings.tsx](file:///d:/netra/apps/frontend/src/components/Eye/OrbitalRings.tsx) — Smoothly accumulated per-ring angles (`rotAngles` ref) across 5 independent layers (inner sync shader ring, middle ring + 24 nodes, secondary tech ring + 36 micro-indicators, outer ring, and 3 dynamic scanning arcs with success alignment).

## 3. Module 10 — 3D Granular Orbital Particle Belt
- [FluidParticles.tsx](file:///d:/netra/apps/frontend/src/components/Eye/FluidParticles.tsx), [fluidParticles.vert](file:///d:/netra/apps/frontend/src/shaders/fluidParticles.vert), [fluidParticles.frag](file:///d:/netra/apps/frontend/src/shaders/fluidParticles.frag) — Replaced scattered shards with microscopic `IcosahedronGeometry` sand grains orbiting in 3 interconnected 3D elliptical belts (`Inner`, `Primary`, `Outer Dust`), preserving central iris clearance (`r >= 2.02`), status-driven orbital speed/outward flow, and warm champagne/gold/turquoise glints.
