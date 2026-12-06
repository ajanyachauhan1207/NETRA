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
  idle: { primary: '#38bdf8', secondary: '#1e3a5f', accent: '#d9a441', glow: 0.48 },
  listening: { primary: '#2dd4bf', secondary: '#0f4c5c', accent: '#67e8f9', glow: 0.78 },
  processing: { primary: '#00d9ff', secondary: '#0284c7', accent: '#7dd3fc', glow: 1.05 },
  analyzing: { primary: '#a855f7', secondary: '#4c1d95', accent: '#f0abfc', glow: 1.15 },
  executing: { primary: '#38bdf8', secondary: '#6366f1', accent: '#fbbf24', glow: 1.2 },
  success: { primary: '#10b981', secondary: '#065f46', accent: '#fbbf24', glow: 1.35 },
  error: { primary: '#ef4444', secondary: '#7f1d1d', accent: '#f97316', glow: 1.25 },
  offline: { primary: '#475569', secondary: '#1e293b', accent: '#64748b', glow: 0.2 },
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
