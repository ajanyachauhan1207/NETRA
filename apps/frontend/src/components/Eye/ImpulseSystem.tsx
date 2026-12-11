import { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import irisVert from '../../shaders/iris.vert?raw';
import impulseFrag from '../../shaders/impulse.frag?raw';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';
import { CosmicStarfield } from './CosmicStarfield';
import { FluidParticles } from './FluidParticles';
import { OrbitalRings } from './OrbitalRings';

export function ImpulseSystem() {
  const waveMatRef = useRef<THREE.ShaderMaterial | null>(null);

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
    const reveal = eng.startupProgress * (1 - eng.closingProgress);

    if (waveMatRef.current) {
      const w = eng.waves[eng.waves.length - 1];
      waveMatRef.current.uniforms.uTime.value = t;
      waveMatRef.current.uniforms.uColor.value.copy(eng.iris.primary);
      waveMatRef.current.uniforms.uProgress.value = w ? w.progress : 1.0;
      waveMatRef.current.uniforms.uIntensity.value = w ? w.intensity * reveal : 0.0;
    }
  });

  return (
    <group>
      {/* 4-Layer Midnight-Blue Milky Way Starfield & Shooting Star Meteors */}
      <CosmicStarfield />

      {/* Cursor-Responsive Interactive 3D Cosmic Particle Physics */}
      <FluidParticles />

      {/* Radial Fibre-Aligned Volumetric Energy Filaments */}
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

      {/* Multi-Layer Synchronized Orbital Ring System */}
      <OrbitalRings />
    </group>
  );
}
