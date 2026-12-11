import { Component, memo, type ReactNode, useEffect, useRef } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';
import { particleFieldController } from '../../engine/ParticleFieldController';
import { Cornea } from './Cornea';
import { EyeLighting } from './EyeLighting';
import { ImpulseSystem } from './ImpulseSystem';
import { Iris } from './Iris';
import { NeuralNetwork } from './NeuralNetwork';
import { Pupil } from './Pupil';

class WebGLErrorBoundary extends Component<{ children: ReactNode }, { hasError: boolean }> {
  state = { hasError: false };
  static getDerivedStateFromError() {
    return { hasError: true };
  }
  render() {
    if (this.state.hasError) {
      return (
        <div className="webgl-fallback" aria-label="NETRA Iris Fallback">
          <div className="fallback-iris-ring" />
          <div className="fallback-iris-core" />
          <div className="fallback-pupil" />
        </div>
      );
    }
    return this.props.children;
  }
}

type RigProps = {
  onClickEye?: () => void;
};

function EyeRig({ onClickEye }: RigProps) {
  const groupRef = useRef<THREE.Group | null>(null);

  useFrame(({ camera }, dt) => {
    const eng = sharedAnimationEngine;
    eng.step(dt);

    camera.position.z = THREE.MathUtils.lerp(camera.position.z, eng.current.cameraZ, Math.min(1, dt * 3));

    if (groupRef.current) {
      // Restrained central eye rotation; outer mechanical rings & particles carry stronger parallax
      groupRef.current.rotation.y = eng.gaze.x * 0.15;
      groupRef.current.rotation.x = -eng.gaze.y * 0.12;
      const scale = Math.max(0.05, eng.startupProgress * (1 - eng.closingProgress * 0.85));
      groupRef.current.scale.setScalar(scale);
    }
  });

  return (
    <group ref={groupRef} onClick={onClickEye}>
      <Pupil />
      <Iris />
      <NeuralNetwork />
      <Cornea />
      <ImpulseSystem />
    </group>
  );
}

type SceneProps = {
  onClickEye?: () => void;
};

function detectWebGL(): boolean {
  if (typeof document === 'undefined') return false;
  try {
    const probe = document.createElement('canvas');
    const gl = probe.getContext('webgl2') || probe.getContext('webgl');
    if (!gl) return false;
    (gl as WebGLRenderingContext).getExtension('WEBGL_lose_context')?.loseContext();
    return true;
  } catch {
    return false;
  }
}

const HAS_WEBGL = detectWebGL();

export const EyeScene = memo(function EyeScene({ onClickEye }: SceneProps) {
  const canWebGL = HAS_WEBGL;

  // Track cursor, touch, and localized clicks across the entire viewport without blocking HUD
  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      particleFieldController.updateScreenPointer(e.clientX, e.clientY);
      const nx = (e.clientX / window.innerWidth - 0.5) * 2;
      const ny = (e.clientY / window.innerHeight - 0.5) * 2;
      sharedAnimationEngine.targetGaze.x = nx * 0.65;
      sharedAnimationEngine.targetGaze.y = -ny * 0.55;
    };
    const onDown = (e: PointerEvent) => {
      particleFieldController.emitPulseScreen(e.clientX, e.clientY, 'radial', 1.0);
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    window.addEventListener('pointerdown', onDown, { passive: true });
    return () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerdown', onDown);
    };
  }, []);

  return (
    <div className="eye-canvas-container">
      {canWebGL ? (
        <WebGLErrorBoundary>
          <Canvas
            dpr={[1, 1.75]}
            camera={{ position: [0, 0, 5.2], fov: 42 }}
            gl={{ antialias: true, alpha: true, powerPreference: 'high-performance' }}
            onCreated={({ gl }) => {
              gl.domElement.addEventListener('webglcontextlost', (e) => {
                e.preventDefault();
              });
            }}
          >
            <EyeLighting />
            <EyeRig onClickEye={onClickEye} />
          </Canvas>
        </WebGLErrorBoundary>
      ) : (
        <div className="webgl-fallback" aria-label="NETRA Iris Fallback">
          <div className="fallback-iris-ring" />
          <div className="fallback-iris-core" />
          <div className="fallback-pupil" />
        </div>
      )}
    </div>
  );
});
