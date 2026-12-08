import { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';
import pupilFrag from '../../shaders/pupil.frag?raw';

const PUPIL_VERT = `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

export function Pupil() {
  const meshRef = useRef<THREE.Mesh | null>(null);
  const matRef = useRef<THREE.ShaderMaterial | null>(null);

  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uPrimary: { value: new THREE.Color('#38bdf8') },
      uAccent: { value: new THREE.Color('#e2a84b') },
      uIntensity: { value: 0.4 },
      uGaze: { value: new THREE.Vector2(0, 0) },
    }),
    []
  );

  useFrame(({ clock }) => {
    const mesh = meshRef.current;
    const eng = sharedAnimationEngine;
    if (mesh) {
      const scale = eng.iris.pupilSize;
      const collapse = 1.0 - eng.closingProgress * 0.7;
      mesh.scale.set(scale * collapse, scale * collapse, 1);
    }
    if (matRef.current) {
      matRef.current.uniforms.uTime.value = clock.getElapsedTime();
      matRef.current.uniforms.uPrimary.value.copy(eng.iris.primary);
      matRef.current.uniforms.uAccent.value.copy(eng.iris.accent);
      matRef.current.uniforms.uIntensity.value = eng.iris.neuralIntensity;
      matRef.current.uniforms.uGaze.value.set(eng.gaze.x, eng.gaze.y);
    }
  });

  return (
    <group>
      {/* 3-layer recessed optical pupil aperture */}
      <mesh ref={meshRef} position={[0, 0, -0.015]}>
        <circleGeometry args={[0.425, 64]} />
        <shaderMaterial
          ref={matRef}
          vertexShader={PUPIL_VERT}
          fragmentShader={pupilFrag}
          uniforms={uniforms}
        />
      </mesh>
      {/* Deep dark backing disc behind the iris stroma */}
      <mesh position={[0, 0, -0.08]}>
        <circleGeometry args={[1.53, 64]} />
        <meshBasicMaterial color="#020408" />
      </mesh>
    </group>
  );
}
