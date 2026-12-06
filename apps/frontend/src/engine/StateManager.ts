import type { NetraAnimState } from './ColorController';

export type ModuleId =
  | 'chat'
  | 'knowledge'
  | 'analysis'
  | 'automation'
  | 'vision'
  | 'code'
  | 'research'
  | 'memory'
  | 'system';

export type StateBehavior = {
  state: NetraAnimState;
  neuralIntensity: number;
  impulseFrequency: number;
  impulseSpeed: number;
  particleSpeed: number;
  pupilScale: number;
  lightingIntensity: number;
  cameraZ: number;
};

export const STATE_BEHAVIORS: Record<NetraAnimState, StateBehavior> = {
  idle: {
    state: 'idle',
    neuralIntensity: 0.35,
    impulseFrequency: 0.4,
    impulseSpeed: 0.55,
    particleSpeed: 0.35,
    pupilScale: 1.0,
    lightingIntensity: 0.8,
    cameraZ: 5.2,
  },
  listening: {
    state: 'listening',
    neuralIntensity: 0.7,
    impulseFrequency: 1.1,
    impulseSpeed: 1.0,
    particleSpeed: 0.75,
    pupilScale: 1.16,
    lightingIntensity: 1.15,
    cameraZ: 4.95,
  },
  processing: {
    state: 'processing',
    neuralIntensity: 1.1,
    impulseFrequency: 2.2,
    impulseSpeed: 1.8,
    particleSpeed: 1.5,
    pupilScale: 0.86,
    lightingIntensity: 1.45,
    cameraZ: 4.75,
  },
  analyzing: {
    state: 'analyzing',
    neuralIntensity: 1.25,
    impulseFrequency: 2.6,
    impulseSpeed: 2.1,
    particleSpeed: 1.75,
    pupilScale: 0.82,
    lightingIntensity: 1.6,
    cameraZ: 4.65,
  },
  executing: {
    state: 'executing',
    neuralIntensity: 1.35,
    impulseFrequency: 3.0,
    impulseSpeed: 2.4,
    particleSpeed: 2.0,
    pupilScale: 0.88,
    lightingIntensity: 1.7,
    cameraZ: 4.7,
  },
  success: {
    state: 'success',
    neuralIntensity: 1.45,
    impulseFrequency: 1.8,
    impulseSpeed: 1.6,
    particleSpeed: 1.1,
    pupilScale: 1.08,
    lightingIntensity: 1.85,
    cameraZ: 5.0,
  },
  error: {
    state: 'error',
    neuralIntensity: 1.3,
    impulseFrequency: 3.2,
    impulseSpeed: 2.5,
    particleSpeed: 1.9,
    pupilScale: 0.76,
    lightingIntensity: 1.6,
    cameraZ: 4.85,
  },
  offline: {
    state: 'offline',
    neuralIntensity: 0.1,
    impulseFrequency: 0.1,
    impulseSpeed: 0.2,
    particleSpeed: 0.12,
    pupilScale: 1.12,
    lightingIntensity: 0.35,
    cameraZ: 5.4,
  },
};

export function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * Math.min(1, Math.max(0, t));
}
