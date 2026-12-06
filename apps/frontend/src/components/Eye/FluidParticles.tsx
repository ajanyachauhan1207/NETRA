import { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import fluidVert from '../../shaders/fluidParticles.vert?raw';
import fluidFrag from '../../shaders/fluidParticles.frag?raw';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';
import { particleFieldController } from '../../engine/ParticleFieldController';

export function FluidParticles() {
  const matRef = useRef<THREE.ShaderMaterial | null>(null);
  const count = particleFieldController.config.particleCount;

  const geometry = useMemo(() => {
    const positions = new Float32Array(count * 3);
    const sizes = new Float32Array(count);
    const seeds = new Float32Array(count);
    const layers = new Float32Array(count);
    const tones = new Float32Array(count);

    for (let i = 0; i < count; i++) {
      // Distribute across 3 depth layers: 0.0 (bg), 0.5 (mid), 1.0 (fg)
      const layer = i % 3 === 0 ? 0.0 : i % 3 === 1 ? 0.5 : 1.0;
      const spreadX = layer === 0.0 ? 5.8 : layer === 0.5 ? 4.8 : 4.1;
      const spreadY = layer === 0.0 ? 3.4 : layer === 0.5 ? 2.8 : 2.3;
      const z =
        layer === 0.0
          ? -2.6 + Math.random() * 1.1
          : layer === 0.5
            ? -1.2 + Math.random() * 1.4
            : 0.3 + Math.random() * 1.0;

      // Bias slightly outside central iris radius while keeping organic distribution
      let x = (Math.random() - 0.5) * 2 * spreadX;
      let y = (Math.random() - 0.5) * 2 * spreadY;
      if (Math.hypot(x, y) < 1.55) {
        const a = Math.random() * Math.PI * 2;
        const r = 1.62 + Math.random() * 2.2;
        x = Math.cos(a) * r;
        y = Math.sin(a) * r;
      }

      positions[i * 3] = x;
      positions[i * 3 + 1] = y;
      positions[i * 3 + 2] = z;

      sizes[i] = 2.6 + Math.random() * 3.8;
      seeds[i] = Math.random() * 10.0;
      layers[i] = layer;
      tones[i] = Math.random();
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geo.setAttribute('aSize', new THREE.BufferAttribute(sizes, 1));
    geo.setAttribute('aSeed', new THREE.BufferAttribute(seeds, 1));
    geo.setAttribute('aLayer', new THREE.BufferAttribute(layers, 1));
    geo.setAttribute('aTone', new THREE.BufferAttribute(tones, 1));
    return geo;
  }, [count]);

  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uPixelRatio: { value: typeof window !== 'undefined' ? Math.min(2, window.devicePixelRatio || 1) : 1 },
      uParticleSize: { value: 1.0 },
      uPointer: { value: new THREE.Vector2(0, 0) },
      uPointerVel: { value: new THREE.Vector2(0, 0) },
      uPointerSpeed: { value: 0 },
      uPointerActive: { value: 0 },
      uInteractionRadius: { value: 1.55 },
      uAttractStrength: { value: 0.42 },
      uRepulseStrength: { value: 0.95 },
      uFlowIntensity: { value: 0.34 },
      uTurbulence: { value: 0.28 },
      uVortexStrength: { value: 0.22 },
      uNeuralIntensity: { value: 0.42 },
      uReveal: { value: 1.0 },
      uPrimary: { value: new THREE.Color('#7dd3fc') },
      uAccent: { value: new THREE.Color('#e2a84b') },
      uGlowIntensity: { value: 0.72 },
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
    mat.uniforms.uFlowIntensity.value = cfg.flowIntensity * (0.8 + eng.iris.neuralIntensity * 0.45);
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
    <points geometry={geometry} frustumCulled={false}>
      <shaderMaterial
        ref={matRef}
        vertexShader={fluidVert}
        fragmentShader={fluidFrag}
        uniforms={uniforms}
        transparent
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </points>
  );
}
