import { useRef } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { sharedAnimationEngine } from '../../engine/AnimationEngine';
import { Cornea } from './Cornea';
import { EyeLighting } from './EyeLighting';
import { ImpulseSystem } from './ImpulseSystem';
import { Iris } from './Iris';
import { NeuralNetwork } from './NeuralNetwork';
import { Pupil } from './Pupil';

type RigProps = {
  onClickEye?: () => void;
};

function EyeRig({ onClickEye }: RigProps) {
  const groupRef = useRef<THREE.Group | null>(null);

  useFrame(({ camera }, dt) => {
    const eng = sharedAnimationEngine;
    eng.step(dt);

    // Smooth camera depth tracking per animation state
    camera.position.z = THREE.MathUtils.lerp(camera.position.z, eng.current.cameraZ, Math.min(1, dt * 3));

    if (groupRef.current) {
      groupRef.current.rotation.y = eng.gaze.x * 0.28;
      groupRef.current.rotation.x = -eng.gaze.y * 0.22;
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

export function EyeScene({ onClickEye }: SceneProps) {
  return (
    <div
      className="eye-canvas-container"
      onPointerMove={(e) => {
        const nx = (e.clientX / window.innerWidth - 0.5) * 2;
        const ny = (e.clientY / window.innerHeight - 0.5) * 2;
        sharedAnimationEngine.targetGaze.x = nx * 0.65;
        sharedAnimationEngine.targetGaze.y = -ny * 0.55;
      }}
    >
      <Canvas
        dpr={[1, 1.75]}
        camera={{ position: [0, 0, 5.2], fov: 42 }}
        gl={{ antialias: true, alpha: true, powerPreference: 'high-performance' }}
      >
        <EyeLighting />
        <EyeRig onClickEye={onClickEye} />
      </Canvas>
    </div>
  );
}
