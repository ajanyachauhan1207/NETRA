import { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import irisVert from '../../shaders/iris.vert?raw';
import irisFrag from '../../shaders/iris.frag?raw';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';

export function Iris() {
  const matRef = useRef<THREE.ShaderMaterial | null>(null);

  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uPrimary: { value: new THREE.Color('#38bdf8') },
      uSecondary: { value: new THREE.Color('#1e3a5f') },
      uAccent: { value: new THREE.Color('#d9a441') },
      uIntensity: { value: 0.45 },
      uWaveProgress: { value: -1.0 },
      uWaveIntensity: { value: 0.0 },
      uPupilRadius: { value: 0.27 },
      uErrorMode: { value: 0.0 },
      uReveal: { value: 1.0 },
    }),
    []
  );

  // Subtle concave anatomical iris dish geometry
  const geometry = useMemo(() => {
    const geo = new THREE.CircleGeometry(1.48, 128);
    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      const y = pos.getY(i);
      const r = Math.hypot(x, y) / 1.48;
      // Slightly concave toward the pupil like real iris anatomy
      pos.setZ(i, (r * r - 0.35) * 0.14);
    }
    geo.computeVertexNormals();
    return geo;
  }, []);

  useFrame(({ clock }) => {
    const mat = matRef.current;
    if (!mat) return;
    const eng = sharedAnimationEngine;
    mat.uniforms.uTime.value = clock.getElapsedTime();
    mat.uniforms.uPrimary.value.copy(eng.colors.primary);
    mat.uniforms.uSecondary.value.copy(eng.colors.secondary);
    mat.uniforms.uAccent.value.copy(eng.colors.accent);
    mat.uniforms.uIntensity.value = eng.current.neuralIntensity;
    mat.uniforms.uPupilRadius.value = 0.265 * eng.current.pupilScale;
    mat.uniforms.uErrorMode.value = eng.currentState === 'error' ? 1.0 : 0.0;
    mat.uniforms.uReveal.value = eng.startupProgress * (1.0 - eng.closingProgress);

    const activeWave = eng.waves[eng.waves.length - 1];
    if (activeWave) {
      mat.uniforms.uWaveProgress.value = activeWave.progress;
      mat.uniforms.uWaveIntensity.value = activeWave.intensity * (1.0 - activeWave.progress);
    } else {
      mat.uniforms.uWaveProgress.value = -1.0;
      mat.uniforms.uWaveIntensity.value = 0.0;
    }
  });

  return (
    <mesh geometry={geometry} position={[0, 0, 0.04]}>
      <shaderMaterial
        ref={matRef}
        vertexShader={irisVert}
        fragmentShader={irisFrag}
        uniforms={uniforms}
        transparent
        depthWrite={false}
      />
    </mesh>
  );
}
