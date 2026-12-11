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
  const innerFrameRef = useRef<THREE.Group | null>(null);
  const primaryAssemblyRef = useRef<THREE.Group | null>(null);
  const outerTechRef = useRef<THREE.Group | null>(null);
  const middleRingRef = useRef<THREE.Mesh | null>(null);
  const secondaryTechRef = useRef<THREE.Mesh | null>(null);
  const outerRingRef = useRef<THREE.Mesh | null>(null);
  const arcARef = useRef<THREE.Mesh | null>(null);
  const arcBRef = useRef<THREE.Mesh | null>(null);
  const arcCRef = useRef<THREE.Mesh | null>(null);
  const nodesRef = useRef<THREE.InstancedMesh | null>(null);
  const indicatorsRef = useRef<THREE.InstancedMesh | null>(null);
  const ticksRef = useRef<THREE.InstancedMesh | null>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const rotAngles = useRef({ mid: 0, tech: 0, outer: 0, ind: 0, ticks: 0, arcA: 0, arcB: 2.1, arcC: 4.3 });

  const nodeCount = 24;
  const indicatorCount = 36;
  const tickCount = 48;
  const nodeAngles = useMemo(
    () => Array.from({ length: nodeCount }, (_, i) => (i / nodeCount) * Math.PI * 2),
    []
  );
  const indicatorAngles = useMemo(
    () => Array.from({ length: indicatorCount }, (_, i) => (i / indicatorCount) * Math.PI * 2),
    []
  );
  const tickAngles = useMemo(
    () => Array.from({ length: tickCount }, (_, i) => (i / tickCount) * Math.PI * 2),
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

  useFrame(({ clock }, dt) => {
    const t = clock.getElapsedTime();
    const safeDt = Math.min(0.05, Math.max(0.001, dt));
    const eng = sharedAnimationEngine;
    const rSpeed = eng.ringSpeed;
    const rDir = eng.ringDirection;
    const nInt = eng.iris.neuralIntensity;
    const reveal = eng.startupProgress * (1 - eng.closingProgress);
    const activeWave = eng.waves[eng.waves.length - 1];
    const waveInt = activeWave ? activeWave.intensity * (1 - activeWave.progress) : 0;

    // Smoothly accumulate angles with different rates & directions (mechanical inertia)
    const ra = rotAngles.current;
    ra.mid += safeDt * 0.095 * rSpeed * rDir;
    ra.tech -= safeDt * 0.072 * rSpeed * rDir;
    ra.outer -= safeDt * 0.045 * rSpeed;
    ra.ind += safeDt * 0.15 * rSpeed * -rDir;
    ra.ticks += safeDt * 0.055 * rSpeed;
    ra.arcA += safeDt * (0.20 + nInt * 0.18) * rSpeed * rDir;
    ra.arcB -= safeDt * (0.14 + nInt * 0.12) * rSpeed;
    ra.arcC += safeDt * (0.10 + nInt * 0.09) * rSpeed * -rDir;

    // Subtle depth-separated 3D parallax (outer layers shift more than inner iris)
    if (innerFrameRef.current) {
      innerFrameRef.current.position.set(-eng.gaze.x * 0.03, -eng.gaze.y * 0.03, 0);
    }
    if (primaryAssemblyRef.current) {
      primaryAssemblyRef.current.position.set(-eng.gaze.x * 0.065, -eng.gaze.y * 0.065, 0);
    }
    if (outerTechRef.current) {
      outerTechRef.current.position.set(-eng.gaze.x * 0.105, -eng.gaze.y * 0.105, 0);
    }

    if (eng.syncAlign > 0.01) {
      const kAlign = Math.min(1, safeDt * 4.5 * eng.syncAlign);
      ra.arcA = THREE.MathUtils.lerp(ra.arcA, Math.round(ra.arcA / (Math.PI * 2)) * Math.PI * 2, kAlign);
      ra.arcB = THREE.MathUtils.lerp(ra.arcB, Math.round(ra.arcB / (Math.PI * 2)) * Math.PI * 2, kAlign);
    }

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
    if (middleRingRef.current) {
      middleRingRef.current.rotation.z = ra.mid;
      const mat = middleRingRef.current.material as THREE.MeshBasicMaterial;
      mat.color.copy(eng.iris.primary);
      mat.opacity = (0.18 + nInt * 0.14) * reveal;
    }

    if (secondaryTechRef.current) {
      secondaryTechRef.current.rotation.z = ra.tech;
      const mat = secondaryTechRef.current.material as THREE.MeshBasicMaterial;
      mat.color.copy(eng.iris.silver);
      mat.opacity = (0.12 + nInt * 0.10) * reveal;
    }

    if (nodesRef.current) {
      const nMat = nodesRef.current.material as THREE.MeshBasicMaterial;
      nMat.color.copy(eng.iris.primary);
      nMat.opacity = (0.48 + nInt * 0.35 + waveInt * 0.2) * reveal;
      for (let i = 0; i < nodeCount; i++) {
        const ang = nodeAngles[i] + ra.mid;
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

    if (indicatorsRef.current) {
      const iMat = indicatorsRef.current.material as THREE.MeshBasicMaterial;
      iMat.color.copy(eng.iris.accent);
      iMat.opacity = (0.38 + nInt * 0.32) * reveal;
      for (let i = 0; i < indicatorCount; i++) {
        const ang = indicatorAngles[i] + ra.ind;
        const r = 1.95 + Math.sin(i * 2.1 + t * 0.7) * 0.015;
        const s = i % 3 === 0 ? 0.010 : 0.0055;
        dummy.position.set(Math.cos(ang) * r, Math.sin(ang) * r, -0.14);
        dummy.scale.setScalar(s);
        dummy.updateMatrix();
        indicatorsRef.current.setMatrixAt(i, dummy.matrix);
      }
      indicatorsRef.current.instanceMatrix.needsUpdate = true;
    }

    if (ticksRef.current) {
      const tMat = ticksRef.current.material as THREE.MeshStandardMaterial;
      tMat.color.copy(eng.iris.silver);
      tMat.opacity = (0.36 + nInt * 0.25) * reveal;
      for (let i = 0; i < tickCount; i++) {
        const ang = tickAngles[i] + ra.ticks;
        const r = 1.69;
        dummy.position.set(Math.cos(ang) * r, Math.sin(ang) * r, -0.04);
        dummy.rotation.set(0, 0, ang);
        dummy.scale.set(i % 4 === 0 ? 0.042 : 0.022, 0.007, 0.028);
        dummy.updateMatrix();
        ticksRef.current.setMatrixAt(i, dummy.matrix);
      }
      ticksRef.current.instanceMatrix.needsUpdate = true;
      dummy.rotation.set(0, 0, 0);
    }

    // Ring 3: Outer orbital ring (slow counter-rotation + subtle breathing)
    if (outerRingRef.current) {
      outerRingRef.current.rotation.z = ra.outer;
      const breath = 1.0 + Math.sin(t * 0.65) * 0.007 + waveInt * 0.012;
      outerRingRef.current.scale.setScalar(breath);
      const mat = outerRingRef.current.material as THREE.MeshBasicMaterial;
      mat.color.copy(eng.iris.accent);
      mat.opacity = (0.16 + nInt * 0.10) * reveal;
    }

    // Ring 4: Dynamic scanning arcs (independent speeds, directions & opacity)
    if (arcARef.current) {
      arcARef.current.rotation.z = ra.arcA;
      const mat = arcARef.current.material as THREE.MeshBasicMaterial;
      mat.color.copy(eng.iris.primary);
      mat.opacity = (0.15 + 0.16 * Math.sin(t * 0.9) + waveInt * 0.18) * reveal;
    }
    if (arcBRef.current) {
      arcBRef.current.rotation.z = ra.arcB;
      const mat = arcBRef.current.material as THREE.MeshBasicMaterial;
      mat.color.copy(eng.iris.silver);
      mat.opacity = (0.11 + 0.12 * Math.cos(t * 0.7) + nInt * 0.10) * reveal;
    }
    if (arcCRef.current) {
      arcCRef.current.rotation.z = ra.arcC;
      const mat = arcCRef.current.material as THREE.MeshBasicMaterial;
      mat.color.copy(eng.iris.accent);
      mat.opacity = (0.11 + 0.10 * Math.sin(t * 1.1 + 1.4) + waveInt * 0.14) * reveal;
    }
  });

  return (
    <group>
      {/* LAYER 3: Inner Mechanical Frame (z = -0.03..-0.05, precision titanium ticks + sync ring) */}
      <group ref={innerFrameRef}>
        <mesh position={[0, 0, -0.025]}>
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
        <instancedMesh ref={ticksRef} args={[undefined, undefined, tickCount]}>
          <boxGeometry args={[1, 1, 1]} />
          <meshStandardMaterial metalness={0.85} roughness={0.25} transparent opacity={0.45} depthWrite={false} />
        </instancedMesh>
      </group>

      {/* LAYER 4: Primary Orbital Assembly (z = -0.09..-0.14, brushed metallic rings + 24 nodes) */}
      <group ref={primaryAssemblyRef}>
        <mesh ref={middleRingRef} position={[0, 0, -0.09]}>
          <torusGeometry args={[1.78, 0.011, 12, 128]} />
          <meshStandardMaterial metalness={0.82} roughness={0.28} transparent opacity={0.42} depthWrite={false} />
        </mesh>
        <instancedMesh ref={nodesRef} args={[undefined, undefined, nodeCount]}>
          <sphereGeometry args={[1, 8, 8]} />
          <meshBasicMaterial transparent opacity={0.62} blending={THREE.AdditiveBlending} depthWrite={false} />
        </instancedMesh>
        <mesh ref={arcARef} position={[0, 0, -0.12]}>
          <ringGeometry args={[1.865, 1.89, 64, 1, 0, Math.PI * 0.36]} />
          <meshBasicMaterial transparent opacity={0.26} side={THREE.DoubleSide} blending={THREE.AdditiveBlending} depthWrite={false} />
        </mesh>
        <mesh ref={arcCRef} position={[0, 0, -0.14]}>
          <ringGeometry args={[1.64, 1.662, 64, 1, 0, Math.PI * 0.28]} />
          <meshBasicMaterial transparent opacity={0.20} side={THREE.DoubleSide} blending={THREE.AdditiveBlending} depthWrite={false} />
        </mesh>
      </group>

      {/* LAYER 5: Outer Technical Assembly (z = -0.19..-0.28, anodized outer track + indicators + scanning arc) */}
      <group ref={outerTechRef}>
        <mesh ref={secondaryTechRef} position={[0, 0, -0.19]}>
          <torusGeometry args={[1.83, 0.006, 8, 128]} />
          <meshStandardMaterial metalness={0.9} roughness={0.22} transparent opacity={0.28} depthWrite={false} />
        </mesh>
        <instancedMesh ref={indicatorsRef} args={[undefined, undefined, indicatorCount]}>
          <sphereGeometry args={[1, 6, 6]} />
          <meshBasicMaterial transparent opacity={0.5} blending={THREE.AdditiveBlending} depthWrite={false} />
        </instancedMesh>
        <mesh ref={outerRingRef} position={[0, 0, -0.26]}>
          <torusGeometry args={[2.02, 0.014, 12, 128]} />
          <meshStandardMaterial metalness={0.85} roughness={0.32} transparent opacity={0.32} depthWrite={false} />
        </mesh>
        <mesh ref={arcBRef} position={[0, 0, -0.23]}>
          <ringGeometry args={[1.91, 1.928, 64, 1, 0, Math.PI * 0.24]} />
          <meshBasicMaterial transparent opacity={0.22} side={THREE.DoubleSide} blending={THREE.AdditiveBlending} depthWrite={false} />
        </mesh>
      </group>
    </group>
  );
}
