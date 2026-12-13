import type { MithiPoint } from '../../types/mithi';

export type FlightPhase = 'none' | 'flying' | 'gliding' | 'landing';

export interface FlightStepResult {
  x: number;
  y: number;
  facingLeft: boolean;
  tiltDeg: number;
  phase: FlightPhase;
  arrived: boolean;
}

/**
 * Computes smooth curved Bezier flight trajectories with natural takeoff,
 * flapping ascent, mid-air glide, deceleration, and landing flare.
 */
export class MithiFlight {
  private active = false;
  private start: MithiPoint = { x: 0, y: 0 };
  private control: MithiPoint = { x: 0, y: 0 };
  private target: MithiPoint = { x: 0, y: 0 };
  private elapsed = 0;
  private duration = 1.2;
  private landingTimer = 0;
  private facingLeft = false;

  public isActive(): boolean {
    return this.active || this.landingTimer > 0;
  }

  public isLanding(): boolean {
    return !this.active && this.landingTimer > 0;
  }

  public startFlight(from: MithiPoint, to: MithiPoint, reducedMotion = false): void {
    const dist = Math.hypot(to.x - from.x, to.y - from.y);
    if (dist < 18 || reducedMotion) {
      this.active = false;
      this.landingTimer = 0.22;
      this.target = { ...to };
      this.facingLeft = to.x < from.x;
      return;
    }

    this.start = { ...from };
    this.target = { ...to };
    this.elapsed = 0;
    this.landingTimer = 0;
    this.duration = Math.max(0.75, Math.min(2.3, dist / 360));
    this.facingLeft = to.x < from.x;

    // Arc upward naturally above the midpoint
    const arcLift = Math.min(130, 38 + dist * 0.22);
    this.control = {
      x: (from.x + to.x) * 0.5,
      y: Math.max(44, Math.min(from.y, to.y) - arcLift),
    };
    this.active = true;
  }

  public cancel(): void {
    this.active = false;
    this.landingTimer = 0;
  }

  public step(dt: number): FlightStepResult | null {
    if (this.active) {
      this.elapsed += Math.min(dt, 0.05);
      const rawT = Math.min(1, this.elapsed / this.duration);
      // Ease in-out cubic for natural takeoff acceleration & landing deceleration
      const t = rawT < 0.5 ? 4 * rawT * rawT * rawT : 1 - Math.pow(-2 * rawT + 2, 3) / 2;

      const inv = 1 - t;
      const x = inv * inv * this.start.x + 2 * inv * t * this.control.x + t * t * this.target.x;
      const y = inv * inv * this.start.y + 2 * inv * t * this.control.y + t * t * this.target.y;

      // Tangent slope for subtle banking tilt
      const dx = 2 * inv * (this.control.x - this.start.x) + 2 * t * (this.target.x - this.control.x);
      const dy = 2 * inv * (this.control.y - this.start.y) + 2 * t * (this.target.y - this.control.y);
      const slopeTilt = Math.max(-14, Math.min(14, (dy / (Math.abs(dx) + 80)) * 22));
      const tiltDeg = this.facingLeft ? -slopeTilt : slopeTilt;

      if (rawT >= 1) {
        this.active = false;
        this.landingTimer = 0.34;
        return {
          x: this.target.x,
          y: this.target.y,
          facingLeft: this.facingLeft,
          tiltDeg: 0,
          phase: 'landing',
          arrived: false,
        };
      }

      const phase: FlightPhase = rawT > 0.42 && rawT < 0.78 ? 'gliding' : 'flying';
      return { x, y, facingLeft: this.facingLeft, tiltDeg, phase, arrived: false };
    }

    if (this.landingTimer > 0) {
      this.landingTimer -= Math.min(dt, 0.05);
      if (this.landingTimer <= 0) {
        this.landingTimer = 0;
        return {
          x: this.target.x,
          y: this.target.y,
          facingLeft: this.facingLeft,
          tiltDeg: 0,
          phase: 'none',
          arrived: true,
        };
      }
      return {
        x: this.target.x,
        y: this.target.y,
        facingLeft: this.facingLeft,
        tiltDeg: 0,
        phase: 'landing',
        arrived: false,
      };
    }

    return null;
  }
}
