import { MithiSoundController } from '../../engine/mithi/SoundController';
import type { MithiAnimState, MithiPrefs, MithiSpriteFrameView } from '../../types/mithi';
import { MithiAnimator } from './MithiAnimator';
import { MithiInteraction, type MithiInteractionCallbacks } from './MithiInteraction';
import { MithiRoaming } from './MithiRoaming';

const PREFS_KEY = 'netra_mithi_prefs_v2';

const DEFAULT_PREFS: MithiPrefs = {
  enabled: true,
  muted: false,
  volume: 0.45,
  reducedMotion: false,
  autonomousRoaming: true,
};

function loadPrefs(): MithiPrefs {
  if (typeof window === 'undefined') return { ...DEFAULT_PREFS };
  try {
    const raw = window.localStorage.getItem(PREFS_KEY);
    if (!raw) return { ...DEFAULT_PREFS };
    return { ...DEFAULT_PREFS, ...JSON.parse(raw) };
  } catch {
    return { ...DEFAULT_PREFS };
  }
}

export type PrefsListener = (prefs: MithiPrefs) => void;

export class MithiBehaviourEngine {
  public readonly animator = new MithiAnimator();
  public readonly roaming = new MithiRoaming();
  public readonly interaction = new MithiInteraction();
  public readonly sound = new MithiSoundController();

  private prefs: MithiPrefs = loadPrefs();
  private prefsListeners = new Set<PrefsListener>();

  private state: MithiAnimState = 'PERCHING';
  private stateEnteredAt = performance.now();
  private stateUntil = 0;
  private nextAutonomousAt = performance.now() + 6500;
  private nextFlightAllowedAt = performance.now() + 8000;

  private bubbleText: string | null = null;
  private bubbleUntil = 0;
  private expressionBadge: MithiSpriteFrameView['expressionBadge'] = null;
  private tiltDeg = 0;
  private lastCursorPos = { x: 640, y: 360 };
  private sessionStartedAt = performance.now();
  private breakSuggested = false;

  public readonly interactionCallbacks: MithiInteractionCallbacks = {
    onClick: () => {
      this.setState('HAPPY', 1600);
      this.sound.play('happy');
      this.showBubble('Chirp! ♪', 1700);
    },
    onPetStart: () => {
      this.roaming.flight.cancel();
      this.setState('PETTING', 6000);
      this.expressionBadge = 'heart';
      this.sound.play('affection');
    },
    onPetStroke: () => {
      this.setState('PETTING', 3000);
      this.expressionBadge = 'heart';
      this.tiltDeg = Math.sin(performance.now() * 0.01) * 5;
      this.sound.play('affection');
    },
    onPetEnd: () => {
      this.tiltDeg = 0;
      this.setState('HAPPY', 1200);
      this.expressionBadge = 'heart';
    },
    onDragStart: () => {
      this.roaming.flight.cancel();
      this.setState('FLYING', 6000);
      this.expressionBadge = null;
      this.sound.play('flutter');
    },
    onDragMove: (x, y) => {
      this.roaming.facingLeft = x < this.roaming.pos.x;
      this.roaming.pos.x = x;
      this.roaming.pos.y = y;
    },
    onDragEnd: (x, y) => {
      this.roaming.settleFromDrag(x, y, this.prefs.reducedMotion);
      if (this.roaming.flight.isActive()) {
        this.setState('FLYING', 2500);
      } else {
        this.setState('PERCHING', 4000);
      }
    },
  };

  constructor() {
    this.sound.setMuted(this.prefs.muted);
    this.sound.setVolume(this.prefs.volume);
  }

  public init(): void {
    void this.animator.loadManifest();
    this.roaming.initializePosition();
  }

  public getPrefs(): MithiPrefs {
    return { ...this.prefs };
  }

  public subscribePrefs(fn: PrefsListener): () => void {
    this.prefsListeners.add(fn);
    fn(this.getPrefs());
    return () => this.prefsListeners.delete(fn);
  }

  public updatePrefs(patch: Partial<MithiPrefs>): void {
    this.prefs = { ...this.prefs, ...patch };
    this.sound.setMuted(this.prefs.muted);
    this.sound.setVolume(this.prefs.volume);
    try {
      window.localStorage.setItem(PREFS_KEY, JSON.stringify(this.prefs));
    } catch {
      // ignore storage errors
    }
    this.prefsListeners.forEach((fn) => fn(this.getPrefs()));
  }

  public updateCursor(clientX: number, clientY: number): void {
    this.lastCursorPos = { x: clientX, y: clientY };
    if (!this.roaming.flight.isActive() && !this.interaction.isDragging && this.state !== 'SLEEPING') {
      const dx = clientX - this.roaming.pos.x;
      if (Math.abs(dx) > 36) {
        this.roaming.facingLeft = dx < 0;
      }
    }
  }

  public flyToCursor(): void {
    if (!this.prefs.enabled) return;
    this.roaming.flyToPoint(
      { x: this.lastCursorPos.x, y: this.lastCursorPos.y - 26 },
      this.prefs.reducedMotion,
    );
    this.setState('FLYING', 2600);
    this.sound.play('chirp');
  }

  public showBubble(text: string, durationMs = 2800): void {
    this.bubbleText = text;
    this.bubbleUntil = performance.now() + durationMs;
  }

  public setState(next: MithiAnimState, holdMs = 2500): void {
    const now = performance.now();
    this.state = next;
    this.stateEnteredAt = now;
    this.stateUntil = now + holdMs;
    if (next === 'SLEEPING') this.expressionBadge = 'zzz';
    else if (next === 'CURIOUS') this.expressionBadge = 'curious';
    else if (next === 'SURPRISED') this.expressionBadge = 'surprised';
    else if (next === 'PETTING' || next === 'HAPPY' || next === 'CELEBRATING') this.expressionBadge = 'heart';
    else this.expressionBadge = null;
  }

  public reactToSearchStarted(): void {
    if (!this.prefs.enabled) return;
    this.roaming.flyToCategory('command_bar', this.prefs.reducedMotion);
    this.setState('FLYING', 2400);
    this.sound.play('chirp');
  }

  public reactToSpecialistActivated(): void {
    if (!this.prefs.enabled) return;
    this.roaming.flyToCategory('specialist', this.prefs.reducedMotion);
    this.setState('FLYING', 2200);
    this.sound.play('chirp');
  }

  public reactToProcessing(): void {
    if (!this.prefs.enabled) return;
    if (!this.roaming.flight.isActive()) {
      this.setState('CURIOUS', 2400);
    }
  }

  public reactToSuccess(): void {
    if (!this.prefs.enabled) return;
    this.setState('CELEBRATING', 2400);
    this.sound.play('happy');
    this.showBubble('Done! ♪', 2200);
  }

  public reactToError(): void {
    if (!this.prefs.enabled) return;
    this.setState('SURPRISED', 2000);
    this.sound.play('surprised');
  }

  public step(dt: number): MithiSpriteFrameView {
    const now = performance.now();
    const clampedDt = Math.min(dt, 0.05);

    if (this.bubbleText && now > this.bubbleUntil) {
      this.bubbleText = null;
    }

    // Long work session gentle break reminder (after 45 min)
    if (!this.breakSuggested && now - this.sessionStartedAt > 45 * 60 * 1000) {
      this.breakSuggested = true;
      this.flyToCursor();
      this.showBubble('Take a gentle breather? ☕', 6500);
    }

    // 1. Active flight trajectory
    if (this.roaming.flight.isActive()) {
      const flightRes = this.roaming.flight.step(clampedDt);
      if (flightRes) {
        this.roaming.pos.x = flightRes.x;
        this.roaming.pos.y = flightRes.y;
        this.roaming.facingLeft = flightRes.facingLeft;
        this.tiltDeg = flightRes.tiltDeg;

        if (flightRes.arrived) {
          this.tiltDeg = 0;
          this.setState('PERCHING', 5000);
          this.sound.play('flutter');
        } else if (flightRes.phase === 'gliding') {
          this.state = 'GLIDING';
        } else if (flightRes.phase === 'landing') {
          this.state = 'LANDING';
        } else {
          this.state = 'FLYING';
        }
      }
    } else if (this.state === 'WALKING') {
      const stillWalking = this.roaming.stepWalk(clampedDt);
      if (!stillWalking) {
        this.setState('PERCHING', 4500);
      }
    } else if (!this.interaction.isPetting && !this.interaction.isDragging) {
      // Transient state completion
      if (now >= this.stateUntil) {
        if (this.state === 'SLEEPING') {
          this.setState('WAKING', 900);
        } else if (this.state !== 'IDLE' && this.state !== 'PERCHING') {
          this.setState('PERCHING', 4500);
        }
      }

      // Autonomous decision engine with cooldowns
      if (this.prefs.autonomousRoaming && now >= this.nextAutonomousAt) {
        this.nextAutonomousAt = now + 5200 + Math.random() * 6800;
        const inactiveMs = now - this.interaction.lastInteractionAt;

        if (inactiveMs > 55000 && this.state !== 'SLEEPING') {
          this.setState('SLEEPING', 24000);
          this.sound.play('sleepy');
        } else if (this.state === 'PERCHING' || this.state === 'IDLE') {
          const roll = Math.random();
          if (roll < 0.24 && now >= this.nextFlightAllowedAt) {
            this.nextFlightAllowedAt = now + 13000 + Math.random() * 10000;
            const nextAnchor = this.roaming.anchors.pickRandom(this.roaming.currentAnchor?.id);
            this.roaming.flyToAnchor(nextAnchor, this.prefs.reducedMotion);
            this.setState('FLYING', 2600);
            this.sound.play('flutter');
          } else if (roll < 0.44 && this.roaming.startEdgeWalk()) {
            this.setState('WALKING', 3500);
          } else if (roll < 0.62) {
            this.setState('LOOKING_AROUND', 2600);
          } else if (roll < 0.78) {
            this.setState('HOPPING', 1100);
            this.sound.play('chirp');
          } else if (roll < 0.9) {
            this.setState('PLAYING', 2400);
          } else {
            this.setState('IDLE', 4200);
          }
        }
      }
    }

    const anim = this.animator.step(this.state, clampedDt, this.prefs.reducedMotion);
    if (anim?.finished && this.state === 'WAKING') {
      this.setState('PERCHING', 3500);
    }

    // Subtle hop offset when HOPPING
    let yOffset = 0;
    if (this.state === 'HOPPING') {
      yOffset = -Math.abs(Math.sin((now - this.stateEnteredAt) * 0.011)) * 10;
    }

    return {
      frame: anim,
      x: this.roaming.pos.x,
      y: this.roaming.pos.y + yOffset,
      facingLeft: this.roaming.facingLeft,
      tiltDeg: this.tiltDeg,
      scaleY: 1,
      bubbleText: this.bubbleText,
      expressionBadge: this.expressionBadge,
    };
  }
}

export const mithiEngine = new MithiBehaviourEngine();
