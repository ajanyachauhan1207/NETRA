import { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import irisVert from '../../shaders/iris.vert?raw';
import neuralFrag from '../../shaders/neural.frag?raw';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';

export function NeuralNetwork() {
  const matRef = useRef<THREE.ShaderMaterial | null>(null);
  const groupRef = useRef<THREE.Group | null>(null);
  const nodesRef = useRef<THREE.InstancedMesh | null>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);

  // Build organic 3D branching dendrite pathways + junction nodes embedded inside the iris stroma
  const { geometry, junctions } = useMemo(() => {
    const positions: number[] = [];
    const uvs: number[] = [];
    const juncs: Array<{ x: number; y: number; z: number; phase: number }> = [];

    const trunks = 36;
    for (let t = 0; t < trunks; t++) {
      const baseAngle = (t / trunks) * Math.PI * 2 + Math.sin(t * 2.13) * 0.08;
      const segments = 14;
      let prevX = Math.cos(baseAngle) * 0.42;
      let prevY = Math.sin(baseAngle) * 0.42;
      let prevZ = 0.032;

      for (let s = 1; s <= segments; s++) {
        const u = s / segments;
        const r = 0.42 + u * 0.98;
        const wave = Math.sin(u * 8.0 + t * 1.7) * 0.14 * u + Math.cos(u * 15.0 - t) * 0.06 * u;
        const a = baseAngle + wave;
        const x = Math.cos(a) * r;
        const y = Math.sin(a) * r;
        const rn = r / 1.48;
        // Weave slightly into and out of the anterior stroma curvature for embedded 3D depth
        const weave = Math.sin(s * 1.4 + t * 0.9) * 0.014;
        const z = (rn * rn - 0.35) * 0.14 + 0.043 + weave;

        positions.push(prevX, prevY, prevZ, x, y, z);
        uvs.push((s - 1) / segments, t / trunks, u, t / trunks);

        if (s === 6 || s === 11) {
          juncs.push({ x, y, z: z + 0.004, phase: t * 0.7 + s });
        }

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
            const nz = (brn * brn - 0.35) * 0.14 + 0.048;
            positions.push(bx, by, bz, nx, ny, nz);
            uvs.push(0.4 + ((bs - 1) / 6) * 0.6, (t + 0.5) / trunks, 0.4 + bu * 0.6, (t + 0.5) / trunks);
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
    return { geometry: geo, junctions: juncs };
  }, []);

  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uPrimary: { value: new THREE.Color('#7dd3fc') },
      uAccent: { value: new THREE.Color('#e2a84b') },
      uIntensity: { value: 0.42 },
      uSpeed: { value: 0.55 },
      uWaveProgress: { value: -1.0 },
      uWaveIntensity: { value: 0.0 },
      uWaveDirection: { value: 1.0 },
      uNexusMix: { value: 0.0 },
      uNeuralMix: { value: 1.0 },
    }),
    []
  );

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    const eng = sharedAnimationEngine;

    if (matRef.current) {
      matRef.current.uniforms.uTime.value = t;
      matRef.current.uniforms.uPrimary.value.copy(eng.iris.primary);
      matRef.current.uniforms.uAccent.value.copy(eng.iris.accent);
      matRef.current.uniforms.uIntensity.value = eng.iris.neuralIntensity;
      matRef.current.uniforms.uSpeed.value = eng.iris.impulseSpeed;
      matRef.current.uniforms.uNexusMix.value = eng.iris.nexusMix;
      matRef.current.uniforms.uNeuralMix.value = eng.iris.neuralMix;

      const wave = eng.waves[eng.waves.length - 1];
      if (wave) {
        matRef.current.uniforms.uWaveProgress.value = wave.progress;
        matRef.current.uniforms.uWaveIntensity.value = wave.intensity * (1.0 - wave.progress);
        matRef.current.uniforms.uWaveDirection.value = wave.direction;
      } else {
        matRef.current.uniforms.uWaveProgress.value = -1.0;
        matRef.current.uniforms.uWaveIntensity.value = 0.0;
      }
    }

    // Illuminated synaptic junction nodes inside the iris
    if (nodesRef.current) {
      const nMat = nodesRef.current.material as THREE.MeshBasicMaterial;
      nMat.color.copy(eng.iris.accent);
      nMat.opacity = (0.3 + eng.iris.neuralIntensity * 0.45) * eng.iris.neuralMix;
      for (let i = 0; i < junctions.length; i++) {
        const j = junctions[i];
        const pulse = 0.7 + 0.55 * Math.sin(t * eng.iris.impulseSpeed * 2.2 + j.phase);
        dummy.position.set(j.x, j.y, j.z);
        dummy.scale.setScalar(0.011 * pulse * eng.iris.neuralMix);
        dummy.updateMatrix();
        nodesRef.current.setMatrixAt(i, dummy.matrix);
      }
      nodesRef.current.instanceMatrix.needsUpdate = true;
    }

    if (groupRef.current) {
      groupRef.current.rotation.z = Math.sin(t * 0.12) * 0.035;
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
      <instancedMesh ref={nodesRef} args={[undefined, undefined, junctions.length]}>
        <sphereGeometry args={[1, 8, 8]} />
        <meshBasicMaterial transparent opacity={0.65} blending={THREE.AdditiveBlending} depthWrite={false} />
      </instancedMesh>
    </group>
  );
}
