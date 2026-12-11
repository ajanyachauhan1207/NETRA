import { type NetraAnimState } from './ColorController';
import { IrisController, stateToDesign, type IrisDesignId } from './IrisController';
import { lerp, STATE_BEHAVIORS, type StateBehavior } from './StateManager';

export type ImpulseWave = {
  id: number;
  originRadius: number;
  progress: number;
  speed: number;
  intensity: number;
  direction: 1 | -1;
};

export type EyeStateName =
  | NetraAnimState
  | 'deep_analysis'
  | 'research'
  | 'generating';

const EYE_TO_ANIM_STATE: Record<EyeStateName, NetraAnimState> = {
  idle: 'idle',
  listening: 'listening',
  processing: 'processing',
  analyzing: 'analyzing',
  deep_analysis: 'analyzing',
  research: 'listening',
  executing: 'executing',
  generating: 'executing',
  success: 'success',
  error: 'error',
  offline: 'offline',
};

export class AnimationEngine {
  public iris = new IrisController();
  public currentState: NetraAnimState = 'idle';
  public current: StateBehavior = { ...STATE_BEHAVIORS.idle };
  public gaze = { x: 0, y: 0 };
  public targetGaze = { x: 0, y: 0 };
  public voiceAmplitude = 0;
  public startupProgress = 0;
  public closingProgress = 0;
  public reducedMotion =
    typeof window !== 'undefined' && Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
  public performanceMode = false;
  public ringSpeed = 1.0;
  public ringDirection = 1.0;
  public outwardFlow = 0.0;
  public syncAlign = 0.0;
  public waves: ImpulseWave[] = [];
  private waveSeq = 1;
  private impulseAccum = 0;

  public get colors() {
    return this.iris;
  }

  public setEyeState(eyeState: EyeStateName, overrideHex?: string): void {
    this.setState(EYE_TO_ANIM_STATE[eyeState] ?? 'idle', overrideHex);
  }

  public setState(state: NetraAnimState, overrideHex?: string): void {
    this.currentState = state;
    this.iris.setDesign(stateToDesign(state), overrideHex);
    if (state === 'processing' || state === 'analyzing' || state === 'executing' || state === 'success' || state === 'error') {
      this.triggerWave(state === 'success' ? 1.45 : 1.15, state === 'processing' ? -1 : 1);
    }
    if (state === 'success') {
      this.syncAlign = 1.0;
    }
  }

  public setIrisDesign(design: IrisDesignId, overrideHex?: string): void {
    this.iris.setDesign(design, overrideHex);
    this.triggerWave(1.25, 1);
  }

  public triggerWave(intensity = 1.0, direction: 1 | -1 = 1): void {
    this.waves.push({
      id: this.waveSeq++,
      originRadius: direction === 1 ? 0.18 : 1.0,
      progress: 0,
      speed: 0.7 + intensity * 0.45,
      intensity,
      direction,
    });
    if (this.waves.length > 6) {
      this.waves.shift();
    }
  }

  public step(dt: number): void {
    const safeDt = Math.min(0.05, Math.max(0.001, dt));
    const target = STATE_BEHAVIORS[this.currentState] ?? STATE_BEHAVIORS.idle;

    this.iris.tick(safeDt, this.voiceAmplitude, this.reducedMotion);

    const k = safeDt * 3.0;
    this.current.neuralIntensity = this.iris.neuralIntensity;
    this.current.impulseSpeed = this.iris.impulseSpeed;
    this.current.pupilScale = this.iris.pupilSize;
    this.current.lightingIntensity = this.iris.lightingIntensity;
    this.current.impulseFrequency = lerp(this.current.impulseFrequency, target.impulseFrequency, k);
    this.current.particleSpeed = lerp(this.current.particleSpeed, target.particleSpeed, k);
    this.current.cameraZ = lerp(this.current.cameraZ, target.cameraZ, k);

    // Mechanical inertia: rings accelerate smoothly on task start and coast down gradually on completion
    const targetRingSpeed = this.reducedMotion
      ? 0.18
      : this.currentState === 'idle' || this.currentState === 'offline'
        ? 0.32
        : this.currentState === 'error'
          ? 0.42
          : this.currentState === 'analyzing'
            ? 2.85
            : this.currentState === 'processing' || this.currentState === 'executing'
              ? 2.15
              : this.currentState === 'listening'
                ? 1.45
                : 0.75;
    const targetRingDir = this.currentState === 'listening' ? -1.0 : 1.0;
    const targetOutward = this.currentState === 'executing' || this.currentState === 'success' ? 1.0 : 0.0;
    const accelRate = targetRingSpeed > this.ringSpeed ? safeDt * 1.65 : safeDt * 0.95; // slower mechanical coast-down
    this.ringSpeed = lerp(this.ringSpeed, targetRingSpeed, accelRate);
    this.ringDirection = lerp(this.ringDirection, targetRingDir, safeDt * 2.0);
    this.outwardFlow = lerp(this.outwardFlow, targetOutward, k);
    this.syncAlign = Math.max(0, this.syncAlign - safeDt * 0.55);

    this.gaze.x = lerp(this.gaze.x, this.targetGaze.x, safeDt * 6.0);
    this.gaze.y = lerp(this.gaze.y, this.targetGaze.y, safeDt * 6.0);

    this.impulseAccum += safeDt * this.current.impulseFrequency;
    if (this.impulseAccum >= 1.2) {
      this.impulseAccum = 0;
      this.triggerWave(0.55 + this.iris.neuralIntensity * 0.35, 1);
    }

    for (const w of this.waves) {
      w.progress += safeDt * w.speed;
    }
    this.waves = this.waves.filter((w) => w.progress < 1.0);
  }
}

export const sharedAnimationEngine = new AnimationEngine();
