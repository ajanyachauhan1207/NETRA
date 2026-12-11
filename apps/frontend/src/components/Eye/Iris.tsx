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
      uPrimary: { value: new THREE.Color('#1e66ff') },
      uSecondary: { value: new THREE.Color('#071633') },
      uDeepTrough: { value: new THREE.Color('#051230') },
      uAccent: { value: new THREE.Color('#e69d2c') },
      uSilver: { value: new THREE.Color('#dbeafe') },
      uIntensity: { value: 0.42 },
      uSpeed: { value: 0.55 },
      uDisplacement: { value: 1.0 },
      uWaveProgress: { value: -1.0 },
      uWaveIntensity: { value: 0.0 },
      uWaveDirection: { value: 1.0 },
      uPupilRadius: { value: 0.27 },
      uErrorMode: { value: 0.0 },
      uNexusMix: { value: 0.0 },
      uNebulaMix: { value: 1.0 },
      uNeuralMix: { value: 1.0 },
      uReveal: { value: 1.0 },
    }),
    []
  );

  // Multi-ring 3D iris dish geometry (32 radial rings for vertex displacement relief)
  const geometry = useMemo(() => {
    const geo = new THREE.RingGeometry(0.22, 1.48, 128, 32);
    const pos = geo.attributes.position;
    const uv = geo.attributes.uv;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      const y = pos.getY(i);
      const r = Math.hypot(x, y) / 1.48;
      // Map UVs cleanly across [-1, 1] -> [0, 1]
      uv.setXY(i, x / 2.96 + 0.5, y / 2.96 + 0.5);
      // Anatomical concave iris dish curvature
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
    mat.uniforms.uPrimary.value.copy(eng.iris.primary);
    mat.uniforms.uSecondary.value.copy(eng.iris.secondary);
    mat.uniforms.uDeepTrough.value.copy(eng.iris.deepTrough);
    mat.uniforms.uAccent.value.copy(eng.iris.accent);
    mat.uniforms.uSilver.value.copy(eng.iris.silver);
    mat.uniforms.uIntensity.value = eng.iris.neuralIntensity;
    mat.uniforms.uSpeed.value = eng.iris.impulseSpeed;
    mat.uniforms.uPupilRadius.value = 0.265 * eng.iris.pupilSize;
    mat.uniforms.uErrorMode.value = eng.iris.activeDesign === 'ragnar' || eng.currentState === 'error' ? 1.0 : 0.0;
    mat.uniforms.uNexusMix.value = eng.iris.nexusMix;
    mat.uniforms.uNebulaMix.value = eng.iris.nebulaMix;
    mat.uniforms.uNeuralMix.value = eng.iris.neuralMix;
    mat.uniforms.uReveal.value = eng.startupProgress * (1.0 - eng.closingProgress);

    const activeWave = eng.waves[eng.waves.length - 1];
    if (activeWave) {
      mat.uniforms.uWaveProgress.value = activeWave.progress;
      mat.uniforms.uWaveIntensity.value = activeWave.intensity * (1.0 - activeWave.progress);
      mat.uniforms.uWaveDirection.value = activeWave.direction;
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
