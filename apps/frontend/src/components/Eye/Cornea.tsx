import { useMemo } from 'react';
import * as THREE from 'three';

export function Cornea() {
  // Front spherical cap representing the transparent refractive cornea dome
  const domeGeo = useMemo(() => {
    return new THREE.SphereGeometry(1.52, 64, 48, 0, Math.PI * 2, 0, Math.PI * 0.48);
  }, []);

  return (
    <group>
      <mesh geometry={domeGeo} rotation={[Math.PI / 2, 0, 0]} position={[0, 0, 0.06]}>
        <meshPhysicalMaterial
          color="#e6f7ff"
          transparent
          opacity={0.22}
          roughness={0.04}
          metalness={0.05}
          clearcoat={1.0}
          clearcoatRoughness={0.03}
          ior={1.38}
          reflectivity={0.95}
          depthWrite={false}
        />
      </mesh>
      {/* Subtle corneal specular glint */}
      <mesh position={[-0.46, 0.48, 1.38]}>
        <sphereGeometry args={[0.075, 24, 24]} />
        <meshBasicMaterial color="#ffffff" transparent opacity={0.42} />
      </mesh>
      <mesh position={[0.36, -0.34, 1.41]}>
        <sphereGeometry args={[0.032, 16, 16]} />
        <meshBasicMaterial color="#b9f2ff" transparent opacity={0.28} />
      </mesh>
    </group>
  );
}
