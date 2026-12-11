import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import fluidVert from '../../shaders/fluidParticles.vert?raw';
import fluidFrag from '../../shaders/fluidParticles.frag?raw';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';
import { particleFieldController } from '../../engine/ParticleFieldController';

export function FluidParticles() {
  const meshRef = useRef<THREE.InstancedMesh | null>(null);
  const matRef = useRef<THREE.ShaderMaterial | null>(null);
  const count = particleFieldController.config.particleCount;

  // Microscopic irregular sand-grain geometry (tiny granular dust & energy fragments)
  const geometry = useMemo(() => {
    const geo = new THREE.IcosahedronGeometry(0.0068, 0);
    const basePos = new Float32Array(count * 3);
    const specs = new Float32Array(count * 4);
    const stream = new Float32Array(count * 3);

    for (let i = 0; i < count; i++) {
      // 4 interconnected orbital belts: 0=Inner Belt, 1=Primary Belt, 2=Outer Belt, 3=Background Volumetric Field
      const mod10 = i % 20;
      const streamId = mod10 < 5 ? 0 : mod10 < 12 ? 1 : mod10 < 16 ? 2 : 3;
      const layer = streamId === 3 ? 0.0 : streamId === 2 ? 0.25 : streamId === 1 ? 0.65 : 1.0;
      const angle = Math.random() * Math.PI * 2;
      const radius =
        streamId === 0
          ? 2.04 + Math.random() * 0.44
          : streamId === 1
            ? 2.40 + Math.random() * 1.12
            : streamId === 2
              ? 3.42 + Math.random() * 1.65
              : 2.15 + Math.random() * 4.25;
      const tiltZ =
        streamId === 0
          ? (Math.random() - 0.5) * 0.42
          : streamId === 1
            ? Math.sin(angle + 0.6) * 0.68 + (Math.random() - 0.5) * 0.40
            : streamId === 2
              ? Math.cos(angle - 0.4) * 1.05 + (Math.random() - 0.5) * 0.95
              : -1.65 - Math.random() * 1.75;

      basePos[i * 3] = angle;
      basePos[i * 3 + 1] = radius;
      basePos[i * 3 + 2] = tiltZ;

      // Fine sand-grain size variation + warm gold & navy-blue highlights
      specs[i * 4] = 0.48 + Math.random() * 1.05;
      specs[i * 4 + 1] = 0.48 + Math.random() * 0.92;
      specs[i * 4 + 2] = layer;
      specs[i * 4 + 3] = Math.random();

      stream[i * 3] = streamId;
      stream[i * 3 + 1] = Math.random() * 14.0;
      stream[i * 3 + 2] = (Math.random() - 0.5) * 0.34;
    }

    geo.setAttribute('aBasePos', new THREE.InstancedBufferAttribute(basePos, 3));
    geo.setAttribute('aSpecs', new THREE.InstancedBufferAttribute(specs, 4));
    geo.setAttribute('aStream', new THREE.InstancedBufferAttribute(stream, 3));
    return geo;
  }, [count]);

  // Initialize identity instance matrices once (all transforms happen on GPU in fluidParticles.vert)
  useEffect(() => {
    const mesh = meshRef.current;
    if (!mesh) return;
    const id = new THREE.Matrix4();
    for (let i = 0; i < count; i++) {
      mesh.setMatrixAt(i, id);
    }
    mesh.instanceMatrix.needsUpdate = true;
    return () => {
      geometry.dispose();
    };
  }, [count, geometry]);

  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uParticleSize: { value: 1.0 },
      uPointer: { value: new THREE.Vector2(0, 0) },
      uPointerVel: { value: new THREE.Vector2(0, 0) },
      uPointerSpeed: { value: 0 },
      uPointerActive: { value: 0 },
      uInteractionRadius: { value: 1.75 },
      uAttractStrength: { value: 0.48 },
      uRepulseStrength: { value: 1.1 },
      uFlowIntensity: { value: 0.44 },
      uTurbulence: { value: 0.24 },
      uVortexStrength: { value: 0.28 },
      uNeuralIntensity: { value: 0.42 },
      uOrbitalSpeed: { value: 0.35 },
      uOutwardFlow: { value: 0.0 },
      uReveal: { value: 1.0 },
      uPrimary: { value: new THREE.Color('#1e66ff') },
      uSecondary: { value: new THREE.Color('#071633') },
      uAccent: { value: new THREE.Color('#e69d2c') },
      uSilver: { value: new THREE.Color('#dbeafe') },
      uGlowIntensity: { value: 0.82 },
      uPulse0: { value: new THREE.Vector4(0, 0, -1, 0) },
      uPulse1: { value: new THREE.Vector4(0, 0, -1, 0) },
      uPulse2: { value: new THREE.Vector4(0, 0, -1, 0) },
      uPulse3: { value: new THREE.Vector4(0, 0, -1, 0) },
    }),
    []
  );

  useFrame(({ clock }) => {
    const ctrl = particleFieldController;
    const mat = matRef.current;
    if (!mat) return;
    const eng = sharedAnimationEngine;
    const cfg = ctrl.config;

    mat.uniforms.uTime.value = clock.getElapsedTime();
    mat.uniforms.uParticleSize.value = cfg.particleSize;
    mat.uniforms.uPointer.value.set(ctrl.pointer.x, ctrl.pointer.y);
    mat.uniforms.uPointerVel.value.set(ctrl.pointer.vx, ctrl.pointer.vy);
    mat.uniforms.uPointerSpeed.value = ctrl.pointer.speed;
    mat.uniforms.uPointerActive.value = ctrl.pointer.active ? 1.0 : 0.0;
    mat.uniforms.uInteractionRadius.value = cfg.interactionRadius;
    mat.uniforms.uAttractStrength.value = cfg.attractionStrength;
    mat.uniforms.uRepulseStrength.value = cfg.repulsionStrength;
    mat.uniforms.uFlowIntensity.value = cfg.flowIntensity * (0.85 + eng.iris.neuralIntensity * 0.45);
    mat.uniforms.uTurbulence.value = cfg.turbulence * (0.65 + eng.iris.neuralIntensity * 0.6);
    mat.uniforms.uVortexStrength.value = cfg.vortexStrength;
    mat.uniforms.uNeuralIntensity.value = eng.iris.neuralIntensity;
    mat.uniforms.uOrbitalSpeed.value = eng.reducedMotion ? 0.12 : eng.current.particleSpeed;
    mat.uniforms.uOutwardFlow.value = eng.outwardFlow;
    mat.uniforms.uReveal.value = eng.startupProgress * (1.0 - eng.closingProgress);
    mat.uniforms.uPrimary.value.copy(eng.iris.primary);
    mat.uniforms.uSecondary.value.copy(eng.iris.secondary);
    mat.uniforms.uAccent.value.copy(eng.iris.accent);
    mat.uniforms.uSilver.value.copy(eng.iris.silver);
    mat.uniforms.uGlowIntensity.value = cfg.glowIntensity;

    const p = ctrl.pulses;
    mat.uniforms.uPulse0.value.set(p[0]?.x ?? 0, p[0]?.y ?? 0, p[0]?.progress ?? -1, p[0]?.kind ?? 0);
    mat.uniforms.uPulse1.value.set(p[1]?.x ?? 0, p[1]?.y ?? 0, p[1]?.progress ?? -1, p[1]?.kind ?? 0);
    mat.uniforms.uPulse2.value.set(p[2]?.x ?? 0, p[2]?.y ?? 0, p[2]?.progress ?? -1, p[2]?.kind ?? 0);
    mat.uniforms.uPulse3.value.set(p[3]?.x ?? 0, p[3]?.y ?? 0, p[3]?.progress ?? -1, p[3]?.kind ?? 0);
  });

  return (
    <instancedMesh ref={meshRef} args={[geometry, undefined, count]} frustumCulled={false}>
      <shaderMaterial
        ref={matRef}
        vertexShader={fluidVert}
        fragmentShader={fluidFrag}
        uniforms={uniforms}
        transparent
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </instancedMesh>
  );
}
