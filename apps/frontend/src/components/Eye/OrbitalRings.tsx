import { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';

const RING_VERT = `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

const SYNC_RING_FRAG = `
uniform float uTime;
uniform vec3 uPrimary;
uniform vec3 uAccent;
uniform float uIntensity;
uniform float uWaveIntensity;
uniform float uSpeed;
uniform float uReveal;

varying vec2 vUv;

float hashO(float n) {
  return fract(sin(n * 127.1 + 31.7) * 43758.5453123);
}

void main() {
  vec2 c = (vUv - 0.5) * 2.0;
  float r = length(c);
  float ang = atan(c.y, c.x) + 3.14159265;

  // Ring 1: Thin inner synchronization ring at r ~ 0.80 (world ~1.60)
  float ringBand = exp(-pow((r - 0.80) * 95.0, 2.0));
  float seg = smoothstep(-0.2, 0.5, sin(ang * 18.0 + uTime * 0.35 * uSpeed));
  float marker = exp(-pow(fract((ang / 6.2831853) * 3.0 - uTime * 0.18 * uSpeed) - 0.5, 2.0) * 60.0);
  float syncSector = smoothstep(0.3, 0.95, sin(ang * 4.0 - uTime * 0.9 + hashO(floor(ang * 4.0)) * 3.0));
  float pulse = (0.28 + 0.45 * seg + marker * 0.95 + syncSector * uWaveIntensity * 0.75) * (0.55 + uIntensity * 0.45);

  vec3 col = mix(uPrimary, uAccent, marker * 0.45 + syncSector * 0.25);
  float alpha = ringBand * pulse * 0.55 * uReveal;
  if (alpha < 0.005) discard;
  gl_FragColor = vec4(col * 1.25, alpha);
}
`;

export function OrbitalRings() {
  const syncMatRef = useRef<THREE.ShaderMaterial | null>(null);
  const middleRingRef = useRef<THREE.Mesh | null>(null);
  const outerRingRef = useRef<THREE.Mesh | null>(null);
  const arcARef = useRef<THREE.Mesh | null>(null);
  const arcBRef = useRef<THREE.Mesh | null>(null);
  const arcCRef = useRef<THREE.Mesh | null>(null);
  const nodesRef = useRef<THREE.InstancedMesh | null>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);

  const nodeCount = 24;
  const nodeAngles = useMemo(
    () => Array.from({ length: nodeCount }, (_, i) => (i / nodeCount) * Math.PI * 2),
    []
  );

  const syncUniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uPrimary: { value: new THREE.Color('#38bdf8') },
      uAccent: { value: new THREE.Color('#e2a84b') },
      uIntensity: { value: 0.4 },
      uWaveIntensity: { value: 0.0 },
      uSpeed: { value: 0.55 },
      uReveal: { value: 1.0 },
    }),
    []
  );

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    const eng = sharedAnimationEngine;
    const pSpeed = eng.current.particleSpeed;
    const nInt = eng.iris.neuralIntensity;
    const reveal = eng.startupProgress * (1 - eng.closingProgress);
    const activeWave = eng.waves[eng.waves.length - 1];
    const waveInt = activeWave ? activeWave.intensity * (1 - activeWave.progress) : 0;

    if (syncMatRef.current) {
      syncMatRef.current.uniforms.uTime.value = t;
      syncMatRef.current.uniforms.uPrimary.value.copy(eng.iris.primary);
      syncMatRef.current.uniforms.uAccent.value.copy(eng.iris.accent);
      syncMatRef.current.uniforms.uIntensity.value = nInt;
      syncMatRef.current.uniforms.uWaveIntensity.value = waveInt;
      syncMatRef.current.uniforms.uSpeed.value = eng.iris.impulseSpeed;
      syncMatRef.current.uniforms.uReveal.value = reveal;
    }

    // Ring 2: Middle neural tracking ring + synchronized instanced nodes
    const midRot = t * 0.08 * pSpeed;
    if (middleRingRef.current) {
      middleRingRef.current.rotation.z = midRot;
      const mat = middleRingRef.current.material as THREE.MeshBasicMaterial;
      mat.color.copy(eng.iris.primary);
      mat.opacity = (0.16 + nInt * 0.14) * reveal;
    }

    if (nodesRef.current) {
      const nMat = nodesRef.current.material as THREE.MeshBasicMaterial;
      nMat.color.copy(eng.iris.primary);
      nMat.opacity = (0.45 + nInt * 0.35 + waveInt * 0.2) * reveal;
      for (let i = 0; i < nodeCount; i++) {
        const ang = nodeAngles[i] + midRot;
        const r = 1.78;
        const sectorPulse = 0.5 + 0.5 * Math.sin(t * eng.iris.impulseSpeed * 1.8 + i * 1.37);
        const waveBoost = waveInt * (0.4 + 0.6 * Math.max(0, Math.cos(ang - t * 2.2)));
        const s = 0.011 + (sectorPulse * 0.008 + waveBoost * 0.012) * Math.min(1.4, 0.6 + nInt * 0.5);
        dummy.position.set(Math.cos(ang) * r, Math.sin(ang) * r, -0.06);
        dummy.scale.setScalar(s);
        dummy.updateMatrix();
        nodesRef.current.setMatrixAt(i, dummy.matrix);
      }
      nodesRef.current.instanceMatrix.needsUpdate = true;
    }

    // Ring 3: Outer orbital ring (slow counter-rotation + subtle breathing)
    if (outerRingRef.current) {
      outerRingRef.current.rotation.z = -t * 0.045 * pSpeed;
      const breath = 1.0 + Math.sin(t * 0.65) * 0.007 + waveInt * 0.012;
      outerRingRef.current.scale.setScalar(breath);
      const mat = outerRingRef.current.material as THREE.MeshBasicMaterial;
      mat.color.copy(eng.iris.accent);
      mat.opacity = (0.14 + nInt * 0.10) * reveal;
    }

    // Ring 4: Dynamic scanning arcs (independent speeds, directions & opacity)
    if (arcARef.current) {
      arcARef.current.rotation.z = t * (0.22 + nInt * 0.18);
      const mat = arcARef.current.material as THREE.MeshBasicMaterial;
      mat.color.copy(eng.iris.primary);
      mat.opacity = (0.14 + 0.16 * Math.sin(t * 0.9) + waveInt * 0.18) * reveal;
    }
    if (arcBRef.current) {
      arcBRef.current.rotation.z = -t * (0.15 + nInt * 0.12) + 2.1;
      const mat = arcBRef.current.material as THREE.MeshBasicMaterial;
      mat.color.copy(eng.iris.silver);
      mat.opacity = (0.10 + 0.12 * Math.cos(t * 0.7) + nInt * 0.10) * reveal;
    }
    if (arcCRef.current) {
      arcCRef.current.rotation.z = t * (0.11 + nInt * 0.08) + 4.3;
      const mat = arcCRef.current.material as THREE.MeshBasicMaterial;
      mat.color.copy(eng.iris.accent);
      mat.opacity = (0.10 + 0.10 * Math.sin(t * 1.1 + 1.4) + waveInt * 0.14) * reveal;
    }
  });

  return (
    <group>
      {/* Ring 1: Inner Synchronization Ring */}
      <mesh position={[0, 0, -0.03]}>
        <planeGeometry args={[4.0, 4.0]} />
        <shaderMaterial
          ref={syncMatRef}
          vertexShader={RING_VERT}
          fragmentShader={SYNC_RING_FRAG}
          uniforms={syncUniforms}
          transparent
          depthWrite={false}
          blending={THREE.AdditiveBlending}
        />
      </mesh>

      {/* Ring 2: Middle Neural Tracking Ring + 24 Synchronized Nodes */}
      <mesh ref={middleRingRef} position={[0, 0, -0.06]}>
        <ringGeometry args={[1.775, 1.785, 128]} />
        <meshBasicMaterial transparent opacity={0.22} side={THREE.DoubleSide} depthWrite={false} />
      </mesh>
      <instancedMesh ref={nodesRef} args={[undefined, undefined, nodeCount]}>
        <sphereGeometry args={[1, 8, 8]} />
        <meshBasicMaterial transparent opacity={0.55} blending={THREE.AdditiveBlending} depthWrite={false} />
      </instancedMesh>

      {/* Ring 3: Outer Orbital Ring */}
      <mesh ref={outerRingRef} position={[0, 0, -0.16]}>
        <ringGeometry args={[2.015, 2.025, 128]} />
        <meshBasicMaterial transparent opacity={0.16} side={THREE.DoubleSide} depthWrite={false} />
      </mesh>

      {/* Ring 4: Dynamic Scanning Arcs */}
      <mesh ref={arcARef} position={[0, 0, -0.10]}>
        <ringGeometry args={[1.87, 1.885, 64, 1, 0, Math.PI * 0.36]} />
        <meshBasicMaterial transparent opacity={0.22} side={THREE.DoubleSide} blending={THREE.AdditiveBlending} depthWrite={false} />
      </mesh>
      <mesh ref={arcBRef} position={[0, 0, -0.11]}>
        <ringGeometry args={[1.91, 1.922, 64, 1, 0, Math.PI * 0.24]} />
        <meshBasicMaterial transparent opacity={0.18} side={THREE.DoubleSide} blending={THREE.AdditiveBlending} depthWrite={false} />
      </mesh>
      <mesh ref={arcCRef} position={[0, 0, -0.13]}>
        <ringGeometry args={[1.65, 1.662, 64, 1, 0, Math.PI * 0.28]} />
        <meshBasicMaterial transparent opacity={0.16} side={THREE.DoubleSide} blending={THREE.AdditiveBlending} depthWrite={false} />
      </mesh>
    </group>
  );
}
