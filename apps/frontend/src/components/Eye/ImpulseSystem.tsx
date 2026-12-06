import { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import irisVert from '../../shaders/iris.vert?raw';
import impulseFrag from '../../shaders/impulse.frag?raw';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';

const PARTICLE_COUNT =
  typeof navigator !== 'undefined' && navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 4
    ? 90
    : 150;

export function ImpulseSystem() {
  const instRef = useRef<THREE.InstancedMesh | null>(null);
  const waveMatRef = useRef<THREE.ShaderMaterial | null>(null);
  const ringARef = useRef<THREE.Mesh | null>(null);
  const ringBRef = useRef<THREE.Mesh | null>(null);

  const dummy = useMemo(() => new THREE.Object3D(), []);
  const seeds = useMemo(
    () =>
      Array.from({ length: PARTICLE_COUNT }, (_, idx) => {
        const distant = idx % 3 === 0;
        return {
          angle: Math.random() * Math.PI * 2,
          radius: distant ? 2.4 + Math.random() * 2.2 : 1.55 + Math.random() * 1.4,
          z: distant ? -2.2 + Math.random() * 1.5 : (Math.random() - 0.5) * 1.6,
          speed: distant ? 0.06 + Math.random() * 0.14 : 0.16 + Math.random() * 0.3,
          size: distant ? 0.008 + Math.random() * 0.014 : 0.012 + Math.random() * 0.02,
          phase: Math.random() * Math.PI * 2,
        };
      }),
    []
  );

  const waveUniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uColor: { value: new THREE.Color('#38bdf8') },
      uIntensity: { value: 0.0 },
      uProgress: { value: 0.0 },
    }),
    []
  );

  useFrame(({ clock }, dt) => {
    const t = clock.getElapsedTime();
    const eng = sharedAnimationEngine;
    const pSpeed = eng.current.particleSpeed;
    const reveal = eng.startupProgress * (1 - eng.closingProgress);

    if (instRef.current) {
      const mat = instRef.current.material as THREE.MeshBasicMaterial;
      mat.color.copy(eng.iris.primary);
      mat.opacity = (0.32 + eng.iris.neuralIntensity * 0.35) * reveal * eng.iris.neuralMix;
      const activeCount = Math.floor(PARTICLE_COUNT * eng.iris.particleDensity);

      for (let i = 0; i < PARTICLE_COUNT; i++) {
        const s = seeds[i];
        s.angle += dt * s.speed * pSpeed;
        const bob = Math.sin(t * 1.4 + s.phase) * 0.08;
        const r = s.radius * (0.4 + 0.6 * reveal);
        dummy.position.set(Math.cos(s.angle) * r, Math.sin(s.angle) * r, s.z + bob);
        const sc = i < activeCount ? s.size * (0.7 + eng.iris.neuralIntensity * 0.45) : 0;
        dummy.scale.setScalar(sc);
        dummy.updateMatrix();
        instRef.current.setMatrixAt(i, dummy.matrix);
      }
      instRef.current.instanceMatrix.needsUpdate = true;
    }

    if (waveMatRef.current) {
      const w = eng.waves[eng.waves.length - 1];
      waveMatRef.current.uniforms.uTime.value = t;
      waveMatRef.current.uniforms.uColor.value.copy(eng.colors.primary);
      waveMatRef.current.uniforms.uProgress.value = w ? w.progress : 1.0;
      waveMatRef.current.uniforms.uIntensity.value = w ? w.intensity * reveal : 0.0;
    }

    if (ringARef.current) {
      ringARef.current.rotation.z = t * 0.14 * pSpeed;
      (ringARef.current.material as THREE.MeshBasicMaterial).color.copy(eng.colors.primary);
    }
    if (ringBRef.current) {
      ringBRef.current.rotation.z = -t * 0.09 * pSpeed;
      (ringBRef.current.material as THREE.MeshBasicMaterial).color.copy(eng.colors.accent);
    }
  });

  return (
    <group>
      {/* GPU-Instanced Volumetric Atmospheric Particles */}
      <instancedMesh ref={instRef} args={[undefined, undefined, PARTICLE_COUNT]}>
        <sphereGeometry args={[1, 8, 8]} />
        <meshBasicMaterial transparent opacity={0.55} blending={THREE.AdditiveBlending} depthWrite={false} />
      </instancedMesh>

      {/* Volumetric Energy Wave Plane */}
      <mesh position={[0, 0, 0.14]}>
        <planeGeometry args={[4.4, 4.4]} />
        <shaderMaterial
          ref={waveMatRef}
          vertexShader={irisVert}
          fragmentShader={impulseFrag}
          uniforms={waveUniforms}
          transparent
          depthWrite={false}
          blending={THREE.AdditiveBlending}
        />
      </mesh>

      {/* Subtle Holographic Orbital Rings */}
      <mesh ref={ringARef} position={[0, 0, -0.05]}>
        <ringGeometry args={[1.68, 1.695, 128]} />
        <meshBasicMaterial transparent opacity={0.28} side={THREE.DoubleSide} />
      </mesh>
      <mesh ref={ringBRef} position={[0, 0, -0.18]}>
        <ringGeometry args={[2.02, 2.03, 128]} />
        <meshBasicMaterial transparent opacity={0.18} side={THREE.DoubleSide} />
      </mesh>
    </group>
  );
}
