import type { MithiAnchorCategory, MithiLandingAnchor, MithiPoint } from '../../types/mithi';
import { MithiFlight } from './MithiFlight';
import { MithiLandingAnchors } from './MithiLandingAnchors';

/**
 * Coordinates MITHI's free-roaming position across NETRA's viewport,
 * including perching, edge-walking, hopping, and resize adaptation.
 */
export class MithiRoaming {
  public readonly anchors = new MithiLandingAnchors();
  public readonly flight = new MithiFlight();

  public currentAnchor: MithiLandingAnchor | null = null;
  public pos: MithiPoint = { x: 420, y: 520 };
  public facingLeft = false;

  private walkTargetX: number | null = null;

  public initializePosition(): void {
    const initial =
      this.anchors.pickByCategory('command_bar') ||
      this.anchors.pickByCategory('eye_edge') ||
      this.anchors.pickRandom();
    this.currentAnchor = initial;
    this.pos = { x: initial.x, y: initial.y };
  }

  public flyToAnchor(anchor: MithiLandingAnchor, reducedMotion: boolean): void {
    this.walkTargetX = null;
    this.currentAnchor = anchor;
    this.flight.startFlight(this.pos, { x: anchor.x, y: anchor.y }, reducedMotion);
  }

  public flyToCategory(category: MithiAnchorCategory, reducedMotion: boolean): MithiLandingAnchor | null {
    const target = this.anchors.pickByCategory(category, this.currentAnchor?.id);
    if (!target) return null;
    this.flyToAnchor(target, reducedMotion);
    return target;
  }

  public flyToPoint(point: MithiPoint, reducedMotion: boolean): void {
    this.walkTargetX = null;
    this.currentAnchor = null;
    const vw = typeof window !== 'undefined' ? window.innerWidth : 1280;
    const vh = typeof window !== 'undefined' ? window.innerHeight : 720;
    const clamped = {
      x: Math.max(44, Math.min(vw - 44, point.x)),
      y: Math.max(54, Math.min(vh - 38, point.y)),
    };
    this.flight.startFlight(this.pos, clamped, reducedMotion);
  }

  public settleFromDrag(x: number, y: number, reducedMotion: boolean): void {
    this.pos = { x, y };
    const nearest = this.anchors.findNearest(x, y);
    const dist = Math.hypot(nearest.x - x, nearest.y - y);
    if (dist < 140) {
      this.flyToAnchor(nearest, reducedMotion);
    } else {
      this.currentAnchor = null;
    }
  }

  public startEdgeWalk(): boolean {
    const a = this.currentAnchor;
    if (!a || a.walkMinX === undefined || a.walkMaxX === undefined) return false;
    const span = a.walkMaxX - a.walkMinX;
    if (span < 40) return false;
    const nextX = a.walkMinX + Math.random() * span;
    if (Math.abs(nextX - this.pos.x) < 22) return false;
    this.walkTargetX = nextX;
    this.facingLeft = nextX < this.pos.x;
    return true;
  }

  public stepWalk(dt: number): boolean {
    if (this.walkTargetX === null) return false;
    const dx = this.walkTargetX - this.pos.x;
    const speed = 42;
    if (Math.abs(dx) <= speed * dt + 1) {
      this.pos.x = this.walkTargetX;
      this.walkTargetX = null;
      return false;
    }
    this.pos.x += Math.sign(dx) * speed * dt;
    this.facingLeft = dx < 0;
    return true;
  }

  public handleResize(): void {
    if (this.flight.isActive() || !this.currentAnchor) return;
    const refreshed = this.anchors.scan().find((a) => a.id === this.currentAnchor?.id);
    if (refreshed) {
      this.currentAnchor = refreshed;
      this.pos = { x: refreshed.x, y: refreshed.y };
    } else {
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      this.pos.x = Math.max(44, Math.min(vw - 44, this.pos.x));
      this.pos.y = Math.max(54, Math.min(vh - 38, this.pos.y));
    }
  }
}
