import * as THREE from 'three';

export type NetraAnimState =
  | 'idle'
  | 'listening'
  | 'processing'
  | 'analyzing'
  | 'executing'
  | 'success'
  | 'error'
  | 'offline';

export type StateColorProfile = {
  primary: string;
  secondary: string;
  accent: string;
  glow: number;
};

export const STATE_COLORS: Record<NetraAnimState, StateColorProfile> = {
  idle: { primary: '#168C9A', secondary: '#07565A', accent: '#D99B55', glow: 0.85 },
  listening: { primary: '#14b8a6', secondary: '#083344', accent: '#f5efe6', glow: 0.92 },
  processing: { primary: '#ea580c', secondary: '#431407', accent: '#f59e0b', glow: 1.18 },
  analyzing: { primary: '#9333ea', secondary: '#2e1065', accent: '#e89b93', glow: 1.28 },
  executing: { primary: '#14b8a6', secondary: '#083344', accent: '#34d399', glow: 1.32 },
  success: { primary: '#10b981', secondary: '#064e3b', accent: '#fbbf24', glow: 1.42 },
  error: { primary: '#dc2626', secondary: '#450a0a', accent: '#ea580c', glow: 1.05 },
  offline: { primary: '#475569', secondary: '#1e293b', accent: '#785a3a', glow: 0.25 },
};

export class ColorController {
  public primary = new THREE.Color(STATE_COLORS.idle.primary);
  public secondary = new THREE.Color(STATE_COLORS.idle.secondary);
  public accent = new THREE.Color(STATE_COLORS.idle.accent);

  private targetPrimary = new THREE.Color(STATE_COLORS.idle.primary);
  private targetSecondary = new THREE.Color(STATE_COLORS.idle.secondary);
  private targetAccent = new THREE.Color(STATE_COLORS.idle.accent);

  public setState(state: NetraAnimState, overrideHex?: string): void {
    const profile = STATE_COLORS[state] ?? STATE_COLORS.idle;
    this.targetPrimary.set(overrideHex || profile.primary);
    this.targetSecondary.set(profile.secondary);
    this.targetAccent.set(profile.accent);
  }

  public tick(dt: number): void {
    const alpha = Math.min(1, dt * 3.2);
    this.primary.lerp(this.targetPrimary, alpha);
    this.secondary.lerp(this.targetSecondary, alpha);
    this.accent.lerp(this.targetAccent, alpha);
  }
}
