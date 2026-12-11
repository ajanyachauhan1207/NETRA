export type ParticlePulseKind = 'radial' | 'attract' | 'stream' | 'sync' | 'error';

export type ParticlePulse = {
  x: number;
  y: number;
  progress: number;
  kind: number; // 0=radial, 1=attract, 2=stream->iris, 3=sync, 4=error
  strength: number;
};

export type FluidParticleConfig = {
  particleCount: number;
  particleSize: number;
  interactionRadius: number;
  attractionStrength: number;
  repulsionStrength: number;
  flowIntensity: number;
  turbulence: number;
  vortexStrength: number;
  damping: number;
  persistence: number;
  depthSpread: number;
  glowIntensity: number;
};

const KIND_CODE: Record<ParticlePulseKind, number> = {
  radial: 0,
  attract: 1,
  stream: 2,
  sync: 3,
  error: 4,
};

function defaultParticleCount(): number {
  if (typeof window === 'undefined') return 9000;
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return 800;
  const cores = typeof navigator !== 'undefined' ? navigator.hardwareConcurrency || 8 : 8;
  if (cores <= 4 || window.innerWidth < 768) return 5500;
  return 14000;
}

export class ParticleFieldController {
  public config: FluidParticleConfig = {
    particleCount: defaultParticleCount(),
    particleSize: 1.0,
    interactionRadius: 1.75,
    attractionStrength: 0.48,
    repulsionStrength: 1.1,
    flowIntensity: 0.44,
    turbulence: 0.24,
    vortexStrength: 0.28,
    damping: 0.92,
    persistence: 0.95,
    depthSpread: 3.6,
    glowIntensity: 0.82,
  };

  // Pointer in world coordinates [-aspect*3..+aspect*3, -3..+3]
  public pointer = { x: 0, y: 0, vx: 0, vy: 0, speed: 0, active: false };
  private targetPointer = { x: 0, y: 0 };
  public pulses: ParticlePulse[] = [];

  public updateScreenPointer(clientX: number, clientY: number): void {
    if (typeof window === 'undefined') return;
    const aspect = window.innerWidth / Math.max(1, window.innerHeight);
    // Approximate world-plane bounds at z=0 for camera z~5.2, fov=42
    const halfH = 2.05;
    const halfW = halfH * aspect;
    const wx = ((clientX / window.innerWidth) - 0.5) * 2 * halfW;
    const wy = -((clientY / window.innerHeight) - 0.5) * 2 * halfH;
    this.targetPointer.x = wx;
    this.targetPointer.y = wy;
    this.pointer.active = true;
  }

  public emitPulseScreen(clientX: number, clientY: number, kind: ParticlePulseKind = 'radial', strength = 1.0): void {
    if (typeof window === 'undefined') return;
    const aspect = window.innerWidth / Math.max(1, window.innerHeight);
    const halfH = 2.05;
    const halfW = halfH * aspect;
    const wx = ((clientX / window.innerWidth) - 0.5) * 2 * halfW;
    const wy = -((clientY / window.innerHeight) - 0.5) * 2 * halfH;
    this.emitPulseWorld(wx, wy, kind, strength);
  }

  public emitPulseWorld(wx: number, wy: number, kind: ParticlePulseKind = 'radial', strength = 1.0): void {
    this.pulses.push({
      x: wx,
      y: wy,
      progress: 0,
      kind: KIND_CODE[kind],
      strength,
    });
    if (this.pulses.length > 6) {
      this.pulses.shift();
    }
  }

  public step(dt: number): void {
    const safeDt = Math.min(0.05, Math.max(0.001, dt));
    const dx = this.targetPointer.x - this.pointer.x;
    const dy = this.targetPointer.y - this.pointer.y;
    const follow = Math.min(1, safeDt * 14);
    const nextVx = (dx * follow) / safeDt;
    const nextVy = (dy * follow) / safeDt;

    this.pointer.vx = this.pointer.vx * this.config.damping + nextVx * (1 - this.config.damping);
    this.pointer.vy = this.pointer.vy * this.config.damping + nextVy * (1 - this.config.damping);
    this.pointer.x += dx * follow;
    this.pointer.y += dy * follow;
    this.pointer.speed = Math.min(12, Math.hypot(this.pointer.vx, this.pointer.vy));

    for (const p of this.pulses) {
      p.progress += safeDt * 0.85;
    }
    this.pulses = this.pulses.filter((p) => p.progress < 1.0);
  }
}

export const particleFieldController = new ParticleFieldController();
