import { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';

export function Pupil() {
  const meshRef = useRef<THREE.Mesh | null>(null);

  useFrame(() => {
    const mesh = meshRef.current;
    if (!mesh) return;
    const scale = sharedAnimationEngine.current.pupilScale;
    const collapse = 1.0 - sharedAnimationEngine.closingProgress * 0.7;
    mesh.scale.set(scale * collapse, scale * collapse, 1);
  });

  return (
    <group>
      {/* Deep recessed obsidian pupil */}
      <mesh ref={meshRef} position={[0, 0, -0.02]}>
        <circleGeometry args={[0.41, 64]} />
        <meshStandardMaterial color="#010204" roughness={0.18} metalness={0.25} />
      </mesh>
      {/* Subtle dark sclera / limbal housing behind iris */}
      <mesh position={[0, 0, -0.08]}>
        <sphereGeometry args={[1.55, 64, 64]} />
        <meshStandardMaterial color="#03060b" roughness={0.55} metalness={0.15} />
      </mesh>
    </group>
  );
}
