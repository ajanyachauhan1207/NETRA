import { useMemo } from 'react';
import * as THREE from 'three';

export function Cornea() {
  // Subtle curved transparent glass cornea cap sitting in front of the iris (z ~ 0.04 -> 0.42)
  const domeGeo = useMemo(() => {
    return new THREE.SphereGeometry(2.1, 64, 32, 0, Math.PI * 2, 0, Math.PI * 0.25);
  }, []);

  return (
    <group>
      <mesh geometry={domeGeo} rotation={[Math.PI / 2, 0, 0]} position={[0, 0, -1.45]}>
        <meshPhysicalMaterial
          color="#d8f4ff"
          transparent
          opacity={0.14}
          roughness={0.05}
          metalness={0.05}
          clearcoat={1.0}
          clearcoatRoughness={0.03}
          ior={1.38}
          reflectivity={0.9}
          depthWrite={false}
        />
      </mesh>
    </group>
  );
}
