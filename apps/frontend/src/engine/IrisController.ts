import * as THREE from 'three';
import type { NetraAnimState } from './ColorController';

export type IrisDesignId = 'aether' | 'volt' | 'oracle' | 'aurora' | 'ragnar' | 'nexus';

export type IrisDesignSpec = {
  id: IrisDesignId;
  name: string;
  stateLabel: string;
  tagline: string;
  primary: string;
  secondary: string;
  deepTrough: string;
  accent: string;
  silver: string;
  neuralIntensity: number;
  impulseSpeed: number;
  particleDensity: number; // 0..1 fraction of instanced particles active
  pupilSize: number;
  lightingIntensity: number;
  nexusMix: number; // 0 for mono/bi-color, 1 for NEXUS multicolour adaptive iris
};

export const MODE_PALETTES: Record<IrisDesignId, IrisDesignSpec> = {
  aether: {
    id: 'aether',
    name: 'AETHER',
    stateLabel: 'IDLE / STANDBY',
    tagline: 'Calm. Observant. Always Awake.',
    primary: '#168C9A',
    secondary: '#07565A',
    deepTrough: '#091B26',
    accent: '#D99B55',
    silver: '#D8CEF0',
    neuralIntensity: 0.84,
    impulseSpeed: 0.72,
    particleDensity: 0.76,
    pupilSize: 1.04,
    lightingIntensity: 1.24,
    nexusMix: 0.0,
  },
  volt: {
    id: 'volt',
    name: 'VOLT',
    stateLabel: 'PROCESSING',
    tagline: 'Thinking… Analyzing…',
    primary: '#ea580c',
    secondary: '#431407',
    deepTrough: '#280d04',
    accent: '#f59e0b',
    silver: '#fef3c7',
    neuralIntensity: 1.28,
    impulseSpeed: 1.9,
    particleDensity: 0.90,
    pupilSize: 0.72,
    lightingIntensity: 1.55,
    nexusMix: 0.0,
  },
  oracle: {
    id: 'oracle',
    name: 'ORACLE',
    stateLabel: 'DEEP ANALYSIS',
    tagline: 'Exploring Deeper. Finding More.',
    primary: '#9333ea',
    secondary: '#2e1065',
    deepTrough: '#1a083b',
    accent: '#e89b93',
    silver: '#fae8ff',
    neuralIntensity: 1.40,
    impulseSpeed: 2.2,
    particleDensity: 0.98,
    pupilSize: 0.64,
    lightingIntensity: 1.68,
    nexusMix: 0.0,
  },
  aurora: {
    id: 'aurora',
    name: 'AURORA',
    stateLabel: 'SUCCESS',
    tagline: 'Task Complete. Advancement.',
    primary: '#10b981',
    secondary: '#064e3b',
    deepTrough: '#04261c',
    accent: '#fbbf24',
    silver: '#fef9c3',
    neuralIntensity: 1.45,
    impulseSpeed: 1.65,
    particleDensity: 0.85,
    pupilSize: 1.14,
    lightingIntensity: 1.78,
    nexusMix: 0.0,
  },
  ragnar: {
    id: 'ragnar',
    name: 'RAGNAR',
    stateLabel: 'ERROR',
    tagline: 'Alert. Exception. Investigate.',
    primary: '#dc2626',
    secondary: '#450a0a',
    deepTrough: '#240507',
    accent: '#ea580c',
    silver: '#fee2e2',
    neuralIntensity: 1.10,
    impulseSpeed: 1.30,
    particleDensity: 0.75,
    pupilSize: 0.68,
    lightingIntensity: 1.28,
    nexusMix: 0.0,
  },
  nexus: {
    id: 'nexus',
    name: 'NEXUS',
    stateLabel: 'ADAPTIVE',
    tagline: 'Dynamic. Responsive.',
    primary: '#14b8a6',
    secondary: '#083344',
    deepTrough: '#041d26',
    accent: '#34d399',
    silver: '#f5efe6',
    neuralIntensity: 1.35,
    impulseSpeed: 2.0,
    particleDensity: 1.0,
    pupilSize: 1.26,
    lightingIntensity: 1.72,
    nexusMix: 0.20,
  },
};

export const IRIS_DESIGNS = MODE_PALETTES;

export function stateToDesign(state: NetraAnimState): IrisDesignId {
  switch (state) {
    case 'processing':
      return 'volt';
    case 'analyzing':
      return 'oracle';
    case 'executing':
      return 'nexus';
    case 'success':
      return 'aurora';
    case 'error':
      return 'ragnar';
    case 'listening':
      return 'volt';
    default:
      return 'aether';
  }
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * Math.min(1, Math.max(0, t));
}

export const MIN_PUPIL_RADIUS = 0.58;
export const MAX_PUPIL_RADIUS = 1.42;

function clamp(v: number, lo: number, hi: number): number {
  return Math.min(hi, Math.max(lo, v));
}

export class IrisController {
  public activeDesign: IrisDesignId = 'aether';
  public neuralEnabled = true;

  public primary = new THREE.Color(IRIS_DESIGNS.aether.primary);
  public secondary = new THREE.Color(IRIS_DESIGNS.aether.secondary);
  public deepTrough = new THREE.Color(IRIS_DESIGNS.aether.deepTrough);
  public accent = new THREE.Color(IRIS_DESIGNS.aether.accent);
  public silver = new THREE.Color(IRIS_DESIGNS.aether.silver);

  private targetPrimary = new THREE.Color(IRIS_DESIGNS.aether.primary);
  private targetSecondary = new THREE.Color(IRIS_DESIGNS.aether.secondary);
  private targetDeepTrough = new THREE.Color(IRIS_DESIGNS.aether.deepTrough);
  private targetAccent = new THREE.Color(IRIS_DESIGNS.aether.accent);
  private targetSilver = new THREE.Color(IRIS_DESIGNS.aether.silver);

  public neuralIntensity = IRIS_DESIGNS.aether.neuralIntensity;
  public impulseSpeed = IRIS_DESIGNS.aether.impulseSpeed;
  public particleDensity = IRIS_DESIGNS.aether.particleDensity;
  public pupilSize = IRIS_DESIGNS.aether.pupilSize;
  public lightingIntensity = IRIS_DESIGNS.aether.lightingIntensity;
  public nexusMix = IRIS_DESIGNS.aether.nexusMix;
  public nebulaMix = 1.0;
  public neuralMix = 1.0;
  private elapsed = 0;

  public setDesign(id: IrisDesignId, overridePrimary?: string): void {
    this.activeDesign = id;
    const spec = IRIS_DESIGNS[id];
    this.targetPrimary.set(overridePrimary || spec.primary);
    this.targetSecondary.set(spec.secondary);
    this.targetDeepTrough.set(spec.deepTrough);
    this.targetAccent.set(spec.accent);
    this.targetSilver.set(spec.silver);
  }

  public tick(dt: number, voiceAmplitude = 0, reducedMotion = false): void {
    this.elapsed += dt;
    const spec = IRIS_DESIGNS[this.activeDesign];
    const k = Math.min(1, dt * 3.0);

    this.primary.lerp(this.targetPrimary, k);
    this.secondary.lerp(this.targetSecondary, k);
    this.deepTrough.lerp(this.targetDeepTrough, k);
    this.accent.lerp(this.targetAccent, k);
    this.silver.lerp(this.targetSilver, k);

    this.neuralIntensity = lerp(this.neuralIntensity, spec.neuralIntensity, k);
    this.impulseSpeed = lerp(this.impulseSpeed, spec.impulseSpeed, k);
    this.particleDensity = lerp(this.particleDensity, spec.particleDensity, k);

    // Noticeable organic biological pupil breathing + state-dependent dilation/contraction
    const t = this.elapsed;
    const breathAmp = this.activeDesign === 'aether' ? 0.095 : this.activeDesign === 'oracle' ? 0.11 : 0.045;
    const organicBreath = reducedMotion
      ? 0
      : Math.sin(t * 0.48) * breathAmp + Math.sin(t * 1.13 + 0.7) * (breathAmp * 0.42) + Math.cos(t * 2.07 + 1.9) * 0.012;
    const targetPupil = clamp(spec.pupilSize + organicBreath + voiceAmplitude * 0.22, MIN_PUPIL_RADIUS, MAX_PUPIL_RADIUS);
    this.pupilSize = lerp(this.pupilSize, targetPupil, Math.min(1, dt * 2.2));

    this.lightingIntensity = lerp(this.lightingIntensity, spec.lightingIntensity, k);
    this.nexusMix = lerp(this.nexusMix, spec.nexusMix, k);
    this.nebulaMix = lerp(this.nebulaMix, this.activeDesign === 'aether' ? 1.0 : 0.0, k);
    this.neuralMix = lerp(this.neuralMix, this.neuralEnabled ? 1.0 : 0.0, k * 1.6);
  }
}
