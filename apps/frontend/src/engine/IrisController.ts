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
  accent: string;
  silver: string;
  neuralIntensity: number;
  impulseSpeed: number;
  particleDensity: number; // 0..1 fraction of instanced particles active
  pupilSize: number;
  lightingIntensity: number;
  nexusMix: number; // 0 for mono/bi-color, 1 for NEXUS multicolour adaptive iris
};

export const IRIS_DESIGNS: Record<IrisDesignId, IrisDesignSpec> = {
  aether: {
    id: 'aether',
    name: 'AETHER',
    stateLabel: 'IDLE / STANDBY',
    tagline: 'Calm. Observant. Always Awake.',
    primary: '#7dd3fc',
    secondary: '#1b3654',
    accent: '#e2a84b',
    silver: '#dbeafe',
    neuralIntensity: 0.42,
    impulseSpeed: 0.55,
    particleDensity: 0.45,
    pupilSize: 1.0,
    lightingIntensity: 0.9,
    nexusMix: 0.0,
  },
  volt: {
    id: 'volt',
    name: 'VOLT',
    stateLabel: 'PROCESSING',
    tagline: 'Thinking… Analyzing…',
    primary: '#00e5ff',
    secondary: '#0353a4',
    accent: '#bae6fd',
    silver: '#e0f2fe',
    neuralIntensity: 1.15,
    impulseSpeed: 1.85,
    particleDensity: 0.85,
    pupilSize: 0.87,
    lightingIntensity: 1.45,
    nexusMix: 0.0,
  },
  oracle: {
    id: 'oracle',
    name: 'ORACLE',
    stateLabel: 'DEEP ANALYSIS',
    tagline: 'Exploring Deeper. Finding More.',
    primary: '#a855f7',
    secondary: '#3b0764',
    accent: '#f0abfc',
    silver: '#e9d5ff',
    neuralIntensity: 1.28,
    impulseSpeed: 2.15,
    particleDensity: 0.95,
    pupilSize: 0.83,
    lightingIntensity: 1.6,
    nexusMix: 0.0,
  },
  aurora: {
    id: 'aurora',
    name: 'AURORA',
    stateLabel: 'SUCCESS',
    tagline: 'Task Complete. Advancement.',
    primary: '#22c55e',
    secondary: '#064e3b',
    accent: '#fbbf24',
    silver: '#dcfce7',
    neuralIntensity: 1.38,
    impulseSpeed: 1.6,
    particleDensity: 0.78,
    pupilSize: 1.06,
    lightingIntensity: 1.75,
    nexusMix: 0.0,
  },
  ragnar: {
    id: 'ragnar',
    name: 'RAGNAR',
    stateLabel: 'ERROR',
    tagline: 'Alert. Exception. Investigate.',
    primary: '#ef4444',
    secondary: '#7f1d1d',
    accent: '#fb923c',
    silver: '#fecaca',
    neuralIntensity: 1.32,
    impulseSpeed: 2.55,
    particleDensity: 0.92,
    pupilSize: 0.78,
    lightingIntensity: 1.6,
    nexusMix: 0.0,
  },
  nexus: {
    id: 'nexus',
    name: 'NEXUS',
    stateLabel: 'ADAPTIVE',
    tagline: 'Dynamic. Responsive.',
    primary: '#38bdf8',
    secondary: '#4c1d95',
    accent: '#f59e0b',
    silver: '#f1f5f9',
    neuralIntensity: 1.25,
    impulseSpeed: 1.9,
    particleDensity: 1.0,
    pupilSize: 0.95,
    lightingIntensity: 1.65,
    nexusMix: 1.0,
  },
};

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

export class IrisController {
  public activeDesign: IrisDesignId = 'aether';
  public neuralEnabled = true;

  public primary = new THREE.Color(IRIS_DESIGNS.aether.primary);
  public secondary = new THREE.Color(IRIS_DESIGNS.aether.secondary);
  public accent = new THREE.Color(IRIS_DESIGNS.aether.accent);
  public silver = new THREE.Color(IRIS_DESIGNS.aether.silver);

  private targetPrimary = new THREE.Color(IRIS_DESIGNS.aether.primary);
  private targetSecondary = new THREE.Color(IRIS_DESIGNS.aether.secondary);
  private targetAccent = new THREE.Color(IRIS_DESIGNS.aether.accent);
  private targetSilver = new THREE.Color(IRIS_DESIGNS.aether.silver);

  public neuralIntensity = IRIS_DESIGNS.aether.neuralIntensity;
  public impulseSpeed = IRIS_DESIGNS.aether.impulseSpeed;
  public particleDensity = IRIS_DESIGNS.aether.particleDensity;
  public pupilSize = IRIS_DESIGNS.aether.pupilSize;
  public lightingIntensity = IRIS_DESIGNS.aether.lightingIntensity;
  public nexusMix = IRIS_DESIGNS.aether.nexusMix;
  public neuralMix = 1.0;

  public setDesign(id: IrisDesignId, overridePrimary?: string): void {
    this.activeDesign = id;
    const spec = IRIS_DESIGNS[id];
    this.targetPrimary.set(overridePrimary || spec.primary);
    this.targetSecondary.set(spec.secondary);
    this.targetAccent.set(spec.accent);
    this.targetSilver.set(spec.silver);
  }

  public tick(dt: number, voiceAmplitude = 0): void {
    const spec = IRIS_DESIGNS[this.activeDesign];
    const k = Math.min(1, dt * 3.4);

    this.primary.lerp(this.targetPrimary, k);
    this.secondary.lerp(this.targetSecondary, k);
    this.accent.lerp(this.targetAccent, k);
    this.silver.lerp(this.targetSilver, k);

    this.neuralIntensity = lerp(this.neuralIntensity, spec.neuralIntensity, k);
    this.impulseSpeed = lerp(this.impulseSpeed, spec.impulseSpeed, k);
    this.particleDensity = lerp(this.particleDensity, spec.particleDensity, k);
    this.pupilSize = lerp(this.pupilSize, spec.pupilSize + voiceAmplitude * 0.14, k * 1.4);
    this.lightingIntensity = lerp(this.lightingIntensity, spec.lightingIntensity, k);
    this.nexusMix = lerp(this.nexusMix, spec.nexusMix, k);
    this.neuralMix = lerp(this.neuralMix, this.neuralEnabled ? 1.0 : 0.0, k * 1.6);
  }
}
