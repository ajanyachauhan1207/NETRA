import { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';

export function Pupil() {
  const meshRef = useRef<THREE.Mesh | null>(null);

  useFrame(() => {
    const mesh = meshRef.current;
    if (!mesh) return;
    const scale = sharedAnimationEngine.iris.pupilSize;
    const collapse = 1.0 - sharedAnimationEngine.closingProgress * 0.7;
    mesh.scale.set(scale * collapse, scale * collapse, 1);
  });

  return (
    <group>
      {/* Deep recessed obsidian pupil */}
      <mesh ref={meshRef} position={[0, 0, 0.02]}>
        <circleGeometry args={[0.42, 64]} />
        <meshBasicMaterial color="#010204" />
      </mesh>
      {/* Flat dark backing disc behind the iris (never occludes z > 0) */}
      <mesh position={[0, 0, -0.05]}>
        <circleGeometry args={[1.53, 64]} />
        <meshBasicMaterial color="#020408" />
      </mesh>
    </group>
  );
}
