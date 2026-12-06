import { ColorController, type NetraAnimState } from './ColorController';
import { lerp, STATE_BEHAVIORS, type StateBehavior } from './StateManager';

export type ImpulseWave = {
  id: number;
  originRadius: number;
  progress: number;
  speed: number;
  intensity: number;
  direction: 1 | -1;
};

export class AnimationEngine {
  public colors = new ColorController();
  public currentState: NetraAnimState = 'idle';
  public current: StateBehavior = { ...STATE_BEHAVIORS.idle };
  public gaze = { x: 0, y: 0 };
  public targetGaze = { x: 0, y: 0 };
  public voiceAmplitude = 0;
  public startupProgress = 0; // 0 -> 1 during startup
  public closingProgress = 0; // 0 -> 1 during shutdown collapse
  public waves: ImpulseWave[] = [];
  private waveSeq = 1;
  private impulseAccum = 0;

  public setState(state: NetraAnimState, overrideHex?: string): void {
    this.currentState = state;
    this.colors.setState(state, overrideHex);
    if (state === 'processing' || state === 'analyzing' || state === 'success' || state === 'error') {
      this.triggerWave(state === 'success' ? 1.5 : 1.15, 1);
    }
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

    this.colors.tick(safeDt);

    const k = safeDt * 3.5;
    this.current.neuralIntensity = lerp(this.current.neuralIntensity, target.neuralIntensity, k);
    this.current.impulseFrequency = lerp(this.current.impulseFrequency, target.impulseFrequency, k);
    this.current.impulseSpeed = lerp(this.current.impulseSpeed, target.impulseSpeed, k);
    this.current.particleSpeed = lerp(this.current.particleSpeed, target.particleSpeed, k);
    this.current.pupilScale = lerp(
      this.current.pupilScale,
      target.pupilScale + this.voiceAmplitude * 0.16,
      k * 1.6
    );
    this.current.lightingIntensity = lerp(this.current.lightingIntensity, target.lightingIntensity, k);
    this.current.cameraZ = lerp(this.current.cameraZ, target.cameraZ, k);

    this.gaze.x = lerp(this.gaze.x, this.targetGaze.x, safeDt * 6.0);
    this.gaze.y = lerp(this.gaze.y, this.targetGaze.y, safeDt * 6.0);

    // Autonomous rhythmic impulses scaled by current state's impulseFrequency
    this.impulseAccum += safeDt * this.current.impulseFrequency;
    if (this.impulseAccum >= 1.2) {
      this.impulseAccum = 0;
      this.triggerWave(0.6 + this.current.neuralIntensity * 0.4, 1);
    }

    for (const w of this.waves) {
      w.progress += safeDt * w.speed;
    }
    this.waves = this.waves.filter((w) => w.progress < 1.0);
  }
}

export const sharedAnimationEngine = new AnimationEngine();
