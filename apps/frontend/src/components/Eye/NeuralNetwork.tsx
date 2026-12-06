import { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import irisVert from '../../shaders/iris.vert?raw';
import neuralFrag from '../../shaders/neural.frag?raw';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';

export function NeuralNetwork() {
  const matRef = useRef<THREE.ShaderMaterial | null>(null);
  const groupRef = useRef<THREE.Group | null>(null);

  // Build organic 3D branching dendrite pathways embedded inside the iris volume
  const geometry = useMemo(() => {
    const positions: number[] = [];
    const uvs: number[] = [];

    const trunks = 36;
    for (let t = 0; t < trunks; t++) {
      const baseAngle = (t / trunks) * Math.PI * 2 + Math.sin(t * 2.13) * 0.08;
      const segments = 14;
      let prevX = Math.cos(baseAngle) * 0.42;
      let prevY = Math.sin(baseAngle) * 0.42;
      let prevZ = 0.045;

      for (let s = 1; s <= segments; s++) {
        const u = s / segments;
        const r = 0.42 + u * 0.98;
        const wave = Math.sin(u * 8.0 + t * 1.7) * 0.14 * u + Math.cos(u * 15.0 - t) * 0.06 * u;
        const a = baseAngle + wave;
        const x = Math.cos(a) * r;
        const y = Math.sin(a) * r;
        const rn = r / 1.48;
        const z = (rn * rn - 0.35) * 0.14 + 0.065;

        positions.push(prevX, prevY, prevZ, x, y, z);
        uvs.push((s - 1) / segments, 0.5, u, 0.5);

        // Organic secondary fork halfway out
        if (s === 6 && t % 2 === 0) {
          let bx = x;
          let by = y;
          let bz = z;
          const branchDir = t % 4 === 0 ? 0.22 : -0.22;
          for (let bs = 1; bs <= 6; bs++) {
            const bu = bs / 6;
            const br = r + bu * 0.52;
            const ba = a + branchDir * bu + Math.sin(bu * 6 + t) * 0.06;
            const nx = Math.cos(ba) * br;
            const ny = Math.sin(ba) * br;
            const brn = br / 1.48;
            const nz = (brn * brn - 0.35) * 0.14 + 0.068;
            positions.push(bx, by, bz, nx, ny, nz);
            uvs.push(0.4 + ((bs - 1) / 6) * 0.6, 0.5, 0.4 + bu * 0.6, 0.5);
            bx = nx;
            by = ny;
            bz = nz;
          }
        }

        prevX = x;
        prevY = y;
        prevZ = z;
      }
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
    return geo;
  }, []);

  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uPrimary: { value: new THREE.Color('#38bdf8') },
      uAccent: { value: new THREE.Color('#fbbf24') },
      uIntensity: { value: 0.45 },
      uSpeed: { value: 0.8 },
      uWaveProgress: { value: -1.0 },
      uWaveIntensity: { value: 0.0 },
    }),
    []
  );

  useFrame(({ clock }) => {
    const mat = matRef.current;
    if (!mat) return;
    const eng = sharedAnimationEngine;
    mat.uniforms.uTime.value = clock.getElapsedTime();
    mat.uniforms.uPrimary.value.copy(eng.colors.primary);
    mat.uniforms.uAccent.value.copy(eng.colors.accent);
    mat.uniforms.uIntensity.value = eng.current.neuralIntensity;
    mat.uniforms.uSpeed.value = eng.current.impulseSpeed;

    const wave = eng.waves[eng.waves.length - 1];
    if (wave) {
      mat.uniforms.uWaveProgress.value = wave.progress;
      mat.uniforms.uWaveIntensity.value = wave.intensity * (1.0 - wave.progress);
    } else {
      mat.uniforms.uWaveProgress.value = -1.0;
      mat.uniforms.uWaveIntensity.value = 0.0;
    }

    if (groupRef.current) {
      groupRef.current.rotation.z = Math.sin(clock.getElapsedTime() * 0.12) * 0.04;
    }
  });

  return (
    <group ref={groupRef}>
      <lineSegments geometry={geometry}>
        <shaderMaterial
          ref={matRef}
          vertexShader={irisVert}
          fragmentShader={neuralFrag}
          uniforms={uniforms}
          transparent
          depthWrite={false}
          blending={THREE.AdditiveBlending}
        />
      </lineSegments>
    </group>
  );
}
