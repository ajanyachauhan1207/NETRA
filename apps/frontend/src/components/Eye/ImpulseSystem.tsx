import { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import irisVert from '../../shaders/iris.vert?raw';
import impulseFrag from '../../shaders/impulse.frag?raw';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';
import { FluidParticles } from './FluidParticles';

export function ImpulseSystem() {
  const waveMatRef = useRef<THREE.ShaderMaterial | null>(null);
  const ringARef = useRef<THREE.Mesh | null>(null);
  const ringBRef = useRef<THREE.Mesh | null>(null);

  const waveUniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uColor: { value: new THREE.Color('#38bdf8') },
      uIntensity: { value: 0.0 },
      uProgress: { value: 0.0 },
    }),
    []
  );

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    const eng = sharedAnimationEngine;
    const pSpeed = eng.current.particleSpeed;
    const reveal = eng.startupProgress * (1 - eng.closingProgress);

    if (waveMatRef.current) {
      const w = eng.waves[eng.waves.length - 1];
      waveMatRef.current.uniforms.uTime.value = t;
      waveMatRef.current.uniforms.uColor.value.copy(eng.iris.primary);
      waveMatRef.current.uniforms.uProgress.value = w ? w.progress : 1.0;
      waveMatRef.current.uniforms.uIntensity.value = w ? w.intensity * reveal : 0.0;
    }

    if (ringARef.current) {
      ringARef.current.rotation.z = t * 0.14 * pSpeed;
      (ringARef.current.material as THREE.MeshBasicMaterial).color.copy(eng.iris.primary);
    }
    if (ringBRef.current) {
      ringBRef.current.rotation.z = -t * 0.09 * pSpeed;
      (ringBRef.current.material as THREE.MeshBasicMaterial).color.copy(eng.iris.accent);
    }
  });

  return (
    <group>
      {/* GPU-Accelerated Sand-Like Fluid Particle Environment */}
      <FluidParticles />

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
