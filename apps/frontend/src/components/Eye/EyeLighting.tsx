import { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';

export function EyeLighting() {
  const ambRef = useRef<THREE.AmbientLight | null>(null);
  const rimDirRef = useRef<THREE.DirectionalLight | null>(null);
  const keyRef = useRef<THREE.PointLight | null>(null);
  const rimRef = useRef<THREE.PointLight | null>(null);
  const coreRef = useRef<THREE.PointLight | null>(null);

  useFrame(() => {
    const eng = sharedAnimationEngine;
    const inten = eng.current.lightingIntensity * (1 - eng.closingProgress);
    if (ambRef.current) {
      ambRef.current.color.copy(eng.colors.primary).lerp(eng.colors.secondary, 0.45);
    }
    if (rimDirRef.current) {
      rimDirRef.current.color.copy(eng.colors.accent);
    }
    if (keyRef.current) {
      keyRef.current.color.copy(eng.colors.primary);
      keyRef.current.intensity = 2.8 * inten;
    }
    if (rimRef.current) {
      rimRef.current.color.copy(eng.colors.accent);
      rimRef.current.intensity = 2.0 * inten;
    }
    if (coreRef.current) {
      coreRef.current.color.copy(eng.colors.primary);
      coreRef.current.intensity = (1.2 + eng.current.neuralIntensity) * inten;
    }
  });

  return (
    <>
      <ambientLight ref={ambRef} intensity={0.42} color="#1e66ff" />
      <directionalLight position={[3.5, 4.2, 5.5]} intensity={1.45} color="#f5f5f5" />
      <directionalLight ref={rimDirRef} position={[-3.2, -2.4, 3.0]} intensity={0.75} color="#e69d2c" />
      <pointLight ref={keyRef} position={[2.2, 1.6, 3.2]} distance={12} />
      <pointLight ref={rimRef} position={[-2.6, -1.8, 2.4]} distance={10} />
      <pointLight ref={coreRef} position={[0, 0, 1.8]} distance={6} />
    </>
  );
}
