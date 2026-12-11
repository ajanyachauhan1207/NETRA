import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import starVert from '../../shaders/starfield.vert?raw';
import starFrag from '../../shaders/starfield.frag?raw';
import nebulaVert from '../../shaders/nebula.vert?raw';
import nebulaFrag from '../../shaders/nebula.frag?raw';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';
import { particleFieldController } from '../../engine/ParticleFieldController';

const _METEOR_ERR = new THREE.Color('#c24136');
const _METEOR_WHITE = new THREE.Color('#eef4ff');
const _METEOR_BLUE = new THREE.Color('#7aa6d6');
const _METEOR_INDIGO = new THREE.Color('#c7d2fe');

type MeteorSlot = {
  active: boolean;
  x0: number;
  y0: number;
  z: number;
  vx: number;
  vy: number;
  len: number;
  age: number;
  life: number;
  tone: number; // 0=warm-white, 1=pale-blue, 2=champagne/mode
};

function defaultStarCount(): number {
  if (typeof window === 'undefined') return 6000;
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return 900;
  const cores = typeof navigator !== 'undefined' ? navigator.hardwareConcurrency || 8 : 8;
  if (cores <= 4 || window.innerWidth < 768) return 4800;
  return 10000;
}

export function CosmicStarfield() {
  const pointsRef = useRef<THREE.Points | null>(null);
  const matRef = useRef<THREE.ShaderMaterial | null>(null);
  const nebFarRef = useRef<THREE.ShaderMaterial | null>(null);
  const nebMidRef = useRef<THREE.ShaderMaterial | null>(null);
  const nebNearRef = useRef<THREE.ShaderMaterial | null>(null);
  const meteorLineRef = useRef<THREE.LineSegments | null>(null);
  const count = useMemo(() => defaultStarCount(), []);

  const makeNebulaUniforms = (depth: number, parallax: number) => ({
    uTime: { value: 0 },
    uPointer: { value: new THREE.Vector2(0, 0) },
    uPointerActive: { value: 0 },
    uLayerDepth: { value: depth },
    uParallax: { value: parallax },
    uReducedMotion: { value: 0 },
    uReveal: { value: 1 },
    uLuminosity: { value: 1.0 },
    uErrorDisturb: { value: 0.0 },
  });

  const nebFarUniforms = useMemo(() => makeNebulaUniforms(0.0, 0.04), []);
  const nebMidUniforms = useMemo(() => makeNebulaUniforms(0.5, 0.08), []);
  const nebNearUniforms = useMemo(() => makeNebulaUniforms(1.0, 0.13), []);

  // Build 4-layer 3D starfield BufferGeometry with central eye clearance
  const geometry = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    const positions = new Float32Array(count * 3);
    const meta = new Float32Array(count * 4);
    const twinkle = new Float32Array(count * 4);

    for (let i = 0; i < count; i++) {
      const rRoll = i / count;
      // 0..0.55 Layer A (distant), 0.55..0.85 Layer B (mid), 0.85..0.95 Layer C (foreground), 0.95..1.0 Layer D (dust)
      const isDust = rRoll >= 0.95;
      const isFg = !isDust && rRoll >= 0.85;
      const isMid = !isDust && !isFg && rRoll >= 0.55;

      const layer = isDust ? 1.0 : isFg ? 0.7 : isMid ? 0.35 : 0.0;
      const z = isDust
        ? -7.5 - Math.random() * 5.0
        : isFg
          ? -1.2 - Math.random() * 2.8
          : isMid
            ? -4.0 - Math.random() * 6.0
            : -10.5 - Math.random() * 11.5;

      // Distribute 60% of distant/mid stars along the horizontal Milky Way band, 40% across full sky
      const inBand = !isFg && Math.random() < 0.62;
      const spreadX = isFg ? 6.5 : isMid ? 11.5 : 18.5;
      const spreadY = isFg ? 4.2 : isMid ? 7.0 : 12.0;
      let x = (Math.random() - 0.5) * 2.0 * spreadX;
      let y = inBand
        ? (Math.random() + Math.random() - 1.0) * 2.2 + x * 0.07
        : (Math.random() - 0.5) * 2.0 * spreadY;
      const r2 = Math.hypot(x, y);
      if ((isFg || isMid) && r2 < 2.2) {
        const ang = Math.atan2(y, x) || Math.random() * Math.PI * 2;
        const pushR = 2.25 + Math.random() * 2.4;
        x = Math.cos(ang) * pushR;
        y = Math.sin(ang) * pushR;
      }

      positions[i * 3] = x;
      positions[i * 3 + 1] = y;
      positions[i * 3 + 2] = z;

      const baseSize = isDust
        ? 22.0 + Math.random() * 18.0
        : isFg
          ? 2.8 + Math.random() * 2.2
          : isMid
            ? 1.4 + Math.random() * 1.3
            : 0.7 + Math.random() * 0.8;

      const brightness = isDust
        ? 0.5 + Math.random() * 0.4
        : isFg
          ? 0.72 + Math.random() * 0.28
          : isMid
            ? 0.45 + Math.random() * 0.42
            : 0.22 + Math.random() * 0.45;

      meta[i * 4] = baseSize;
      meta[i * 4 + 1] = layer;
      meta[i * 4 + 2] = brightness;
      meta[i * 4 + 3] = Math.random();

      const activeTwinkle = Math.random() < 0.28;
      twinkle[i * 4] = 0.45 + Math.random() * 1.65;
      twinkle[i * 4 + 1] = Math.random() * Math.PI * 2;
      twinkle[i * 4 + 2] = activeTwinkle ? 0.34 + Math.random() * 0.26 : 0.08 + Math.random() * 0.14;
      twinkle[i * 4 + 3] = Math.random();
    }

    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geo.setAttribute('aMeta', new THREE.BufferAttribute(meta, 4));
    geo.setAttribute('aTwinkle', new THREE.BufferAttribute(twinkle, 4));
    return geo;
  }, [count]);

  // Reusable meteor pool (4 slots, zero per-frame object allocation)
  const meteorCount = 4;
  const meteorsRef = useRef<{ slots: MeteorSlot[]; nextSpawn: number }>({
    slots: Array.from({ length: meteorCount }, () => ({
      active: false,
      x0: 0,
      y0: 0,
      z: -6,
      vx: 0,
      vy: 0,
      len: 0.9,
      age: 0,
      life: 1.0,
      tone: 0,
    })),
    nextSpawn: 2.5,
  });

  const meteorGeo = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    const pos = new Float32Array(meteorCount * 2 * 3);
    const col = new Float32Array(meteorCount * 2 * 3);
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
    return geo;
  }, []);

  useEffect(() => {
    return () => {
      geometry.dispose();
      meteorGeo.dispose();
    };
  }, [geometry, meteorGeo]);

  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uPixelRatio: { value: typeof window !== 'undefined' ? Math.min(2, window.devicePixelRatio || 1) : 1 },
      uSizeScale: { value: 1.0 },
      uPointer: { value: new THREE.Vector2(0, 0) },
      uPointerVel: { value: new THREE.Vector2(0, 0) },
      uPointerSpeed: { value: 0 },
      uPointerActive: { value: 0 },
      uInteractionRadius: { value: 1.85 },
      uNeuralIntensity: { value: 0.6 },
      uLuminosity: { value: 1.0 },
      uDriftSpeed: { value: 1.0 },
      uTrailStreak: { value: 0.0 },
      uSuccessWave: { value: 0.0 },
      uErrorDisturb: { value: 0.0 },
      uReducedMotion: { value: 0.0 },
      uReveal: { value: 1.0 },
    }),
    []
  );

  useFrame(({ clock }, dt) => {
    if (typeof document !== 'undefined' && document.hidden) return;
    const safeDt = Math.min(0.05, Math.max(0.001, dt));
    const ctrl = particleFieldController;
    ctrl.step(safeDt);

    const eng = sharedAnimationEngine;
    const reveal = eng.startupProgress * (1.0 - eng.closingProgress);
    const st = eng.currentState;
    const isProc = st === 'processing' || st === 'analyzing' || st === 'executing';
    const isResearch = st === 'listening';
    const isErr = st === 'error';
    const lum = isProc ? 1.18 : st === 'success' ? 1.24 : 0.94;
    const drift = isProc ? 1.8 : isResearch ? 1.4 : 1.0;

    const mat = matRef.current;
    if (mat) {
      mat.uniforms.uTime.value = clock.getElapsedTime();
      mat.uniforms.uPointer.value.set(ctrl.pointer.x, ctrl.pointer.y);
      mat.uniforms.uPointerVel.value.set(ctrl.pointer.vx, ctrl.pointer.vy);
      mat.uniforms.uPointerSpeed.value = ctrl.pointer.speed;
      mat.uniforms.uPointerActive.value = ctrl.pointer.active ? 1.0 : 0.0;
      mat.uniforms.uNeuralIntensity.value = eng.iris.neuralIntensity;
      mat.uniforms.uLuminosity.value = lum;
      mat.uniforms.uDriftSpeed.value = drift;
      mat.uniforms.uTrailStreak.value = isResearch ? 1.0 : 0.0;
      mat.uniforms.uSuccessWave.value = eng.syncAlign;
      mat.uniforms.uErrorDisturb.value = isErr ? 1.0 : 0.0;
      mat.uniforms.uReducedMotion.value = eng.reducedMotion ? 1.0 : 0.0;
      mat.uniforms.uReveal.value = reveal;
    }

    const elapsed = clock.getElapsedTime();
    for (const neb of [nebFarRef.current, nebMidRef.current, nebNearRef.current]) {
      if (!neb) continue;
      neb.uniforms.uTime.value = elapsed;
      neb.uniforms.uPointer.value.set(ctrl.pointer.x, ctrl.pointer.y);
      neb.uniforms.uPointerActive.value = ctrl.pointer.active ? 1.0 : 0.0;
      neb.uniforms.uReducedMotion.value = eng.reducedMotion ? 1.0 : 0.0;
      neb.uniforms.uReveal.value = reveal;
      neb.uniforms.uLuminosity.value = lum;
      neb.uniforms.uErrorDisturb.value = isErr ? 1.0 : 0.0;
    }

    // Update infrequent peripheral shooting stars (never crossing central eye)
    const mState = meteorLineRef.current;
    const mData = meteorsRef.current;
    if (mState && !eng.reducedMotion) {
      mData.nextSpawn -= safeDt;
      if (mData.nextSpawn <= 0) {
        mData.nextSpawn = 4.0 + Math.random() * 6.5;
        const slot = mData.slots.find((s) => !s.active);
        if (slot) {
          const topSide = Math.random() > 0.35;
          const leftSide = Math.random() > 0.5;
          slot.x0 = (leftSide ? -1 : 1) * (2.6 + Math.random() * 4.5);
          slot.y0 = topSide ? 2.3 + Math.random() * 1.8 : -(2.3 + Math.random() * 1.4);
          slot.z = -5.0 - Math.random() * 4.0;
          const speed = 3.8 + Math.random() * 3.2;
          const ang = (leftSide ? -0.35 : Math.PI + 0.35) + (topSide ? -0.25 : 0.25);
          slot.vx = Math.cos(ang) * speed;
          slot.vy = Math.sin(ang) * speed;
          slot.len = 0.65 + Math.random() * 0.75;
          slot.age = 0;
          slot.life = 0.75 + Math.random() * 0.55;
          slot.tone = Math.floor(Math.random() * 3);
          slot.active = true;
        }
      }

      const posAttr = meteorGeo.attributes.position as THREE.BufferAttribute;
      const colAttr = meteorGeo.attributes.color as THREE.BufferAttribute;
      const pArr = posAttr.array as Float32Array;
      const cArr = colAttr.array as Float32Array;

      for (let i = 0; i < meteorCount; i++) {
        const s = mData.slots[i];
        const base = i * 6;
        if (!s.active) {
          pArr[base] = pArr[base + 1] = pArr[base + 2] = 0;
          pArr[base + 3] = pArr[base + 4] = pArr[base + 5] = 0;
          cArr[base] = cArr[base + 1] = cArr[base + 2] = 0;
          cArr[base + 3] = cArr[base + 4] = cArr[base + 5] = 0;
          continue;
        }
        s.age += safeDt;
        if (s.age >= s.life) {
          s.active = false;
          continue;
        }
        const prog = s.age / s.life;
        const fade = Math.sin(prog * Math.PI) * reveal;
        const hx = s.x0 + s.vx * s.age;
        const hy = s.y0 + s.vy * s.age;
        const spd = Math.hypot(s.vx, s.vy) || 1;
        const tx = hx - (s.vx / spd) * s.len * (1.0 - prog * 0.35);
        const ty = hy - (s.vy / spd) * s.len * (1.0 - prog * 0.35);

        pArr[base] = hx;
        pArr[base + 1] = hy;
        pArr[base + 2] = s.z;
        pArr[base + 3] = tx;
        pArr[base + 4] = ty;
        pArr[base + 5] = s.z;

        // Pale blue, warm-white, or restrained red on error (zero per-frame allocation)
        const trailCol = isErr
          ? _METEOR_ERR
          : s.tone === 0
            ? _METEOR_WHITE
            : s.tone === 1
              ? _METEOR_BLUE
              : _METEOR_INDIGO;
        // Bright head, gradually fading tail
        cArr[base] = fade;
        cArr[base + 1] = fade * 0.98;
        cArr[base + 2] = fade * 0.95;
        cArr[base + 3] = trailCol.r * fade * 0.25;
        cArr[base + 4] = trailCol.g * fade * 0.25;
        cArr[base + 5] = trailCol.b * fade * 0.25;
      }
      posAttr.needsUpdate = true;
      colAttr.needsUpdate = true;
    }
  });

  return (
    <group>
      {/* 3-Layer Procedural Cosmic Nebula Backdrop */}
      <mesh position={[0, 0, -18]} frustumCulled={false}>
        <planeGeometry args={[38, 24]} />
        <shaderMaterial ref={nebFarRef} vertexShader={nebulaVert} fragmentShader={nebulaFrag} uniforms={nebFarUniforms} transparent depthWrite={false} />
      </mesh>
      <mesh position={[0, 0, -13]} frustumCulled={false}>
        <planeGeometry args={[30, 19]} />
        <shaderMaterial ref={nebMidRef} vertexShader={nebulaVert} fragmentShader={nebulaFrag} uniforms={nebMidUniforms} transparent depthWrite={false} blending={THREE.AdditiveBlending} />
      </mesh>
      <mesh position={[0, 0, -9]} frustumCulled={false}>
        <planeGeometry args={[24, 15]} />
        <shaderMaterial ref={nebNearRef} vertexShader={nebulaVert} fragmentShader={nebulaFrag} uniforms={nebNearUniforms} transparent depthWrite={false} blending={THREE.AdditiveBlending} />
      </mesh>

      <points ref={pointsRef} geometry={geometry} frustumCulled={false}>
        <shaderMaterial
          ref={matRef}
          vertexShader={starVert}
          fragmentShader={starFrag}
          uniforms={uniforms}
          transparent
          depthWrite={false}
          blending={THREE.AdditiveBlending}
        />
      </points>
      <lineSegments ref={meteorLineRef} geometry={meteorGeo} frustumCulled={false}>
        <lineBasicMaterial vertexColors transparent opacity={0.9} blending={THREE.AdditiveBlending} depthWrite={false} />
      </lineSegments>
    </group>
  );
}
