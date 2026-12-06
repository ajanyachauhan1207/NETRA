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

  // Tapered 5-sided crystalline micro-shard geometry (distinct physical nanostructure, not a dot)
  const geometry = useMemo(() => {
    const geo = new THREE.CylinderGeometry(0.0022, 0.0075, 0.056, 5, 1, false);
    const basePos = new Float32Array(count * 3);
    const specs = new Float32Array(count * 4);
    const stream = new Float32Array(count * 3);

    for (let i = 0; i < count; i++) {
      // 3 overlapping coherent streams: 0=primary sweeping stream, 1=secondary merging branch, 2=deep current
      const streamId = i % 10 < 5 ? 0 : i % 10 < 8 ? 1 : 2;
      const layer = streamId === 2 ? 0.0 : i % 4 === 0 ? 1.0 : 0.5;
      const bandOffset = (Math.random() - 0.5) * (streamId === 0 ? 1.85 : streamId === 1 ? 1.4 : 3.2);

      const x = (Math.random() - 0.5) * 11.6;
      const yBase = streamId === 0 ? 0.15 : streamId === 1 ? -0.35 : 0.0;
      const y = yBase + bandOffset;
      const z =
        layer === 0.0
          ? -2.5 + Math.random() * 0.9
          : layer === 0.5
            ? -1.1 + Math.random() * 1.1
            : 0.25 + Math.random() * 0.9;

      basePos[i * 3] = x;
      basePos[i * 3 + 1] = y;
      basePos[i * 3 + 2] = z;

      // Subtle variations in length, width, depth layer & metallic/gold tone
      specs[i * 4] = 0.65 + Math.random() * 1.15;
      specs[i * 4 + 1] = 0.7 + Math.random() * 0.85;
      specs[i * 4 + 2] = layer;
      specs[i * 4 + 3] = Math.random();

      stream[i * 3] = streamId;
      stream[i * 3 + 1] = Math.random() * 10.0;
      stream[i * 3 + 2] = bandOffset;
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
      uReveal: { value: 1.0 },
      uPrimary: { value: new THREE.Color('#7dd3fc') },
      uAccent: { value: new THREE.Color('#e2a84b') },
      uGlowIntensity: { value: 0.82 },
      uPulse0: { value: new THREE.Vector4(0, 0, -1, 0) },
      uPulse1: { value: new THREE.Vector4(0, 0, -1, 0) },
      uPulse2: { value: new THREE.Vector4(0, 0, -1, 0) },
      uPulse3: { value: new THREE.Vector4(0, 0, -1, 0) },
    }),
    []
  );

  useFrame(({ clock }, dt) => {
    const ctrl = particleFieldController;
    ctrl.step(dt);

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
    mat.uniforms.uTurbulence.value = cfg.turbulence;
    mat.uniforms.uVortexStrength.value = cfg.vortexStrength;
    mat.uniforms.uNeuralIntensity.value = eng.iris.neuralIntensity;
    mat.uniforms.uReveal.value = eng.startupProgress * (1.0 - eng.closingProgress);
    mat.uniforms.uPrimary.value.copy(eng.iris.primary);
    mat.uniforms.uAccent.value.copy(eng.iris.accent);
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
