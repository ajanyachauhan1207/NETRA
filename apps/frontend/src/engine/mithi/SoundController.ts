import { audioManager } from '../../audio/AudioManager';

export type MithiSoundType = 'chirp' | 'happy' | 'affection' | 'flutter' | 'sleepy' | 'surprised';

/**
 * Synthesizes soft, organic baby-parrot chirps and flutters via Web Audio API.
 * Respects both MITHI's independent mute/volume and NETRA's global audio context.
 */
export class MithiSoundController {
  private ctx: AudioContext | null = null;
  private muted = false;
  private volume = 0.45;
  private lastPlayedAt = 0;

  public setMuted(muted: boolean): void {
    this.muted = muted;
  }

  public setVolume(volume: number): void {
    this.volume = Math.max(0, Math.min(1, volume));
  }

  public isMuted(): boolean {
    return this.muted || audioManager.getPrefs().reducedAudio;
  }

  private ensureCtx(): AudioContext | null {
    if (typeof window === 'undefined') return null;
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtx) return null;
      this.ctx = new AudioCtx();
    }
    if (this.ctx.state === 'suspended') {
      void this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  }

  public play(type: MithiSoundType): void {
    if (this.isMuted()) return;
    const nowMs = performance.now();
    if (nowMs - this.lastPlayedAt < 180) return;
    this.lastPlayedAt = nowMs;

    const ctx = this.ensureCtx();
    if (!ctx) return;

    const now = ctx.currentTime;
    const gainLevel = 0.085 * this.volume;

    switch (type) {
      case 'chirp': {
        this.tone(ctx, now, 1850, 2650, 0.09, gainLevel);
        break;
      }
      case 'happy': {
        this.tone(ctx, now, 1900, 2750, 0.08, gainLevel);
        this.tone(ctx, now + 0.11, 2200, 3150, 0.1, gainLevel * 0.95);
        break;
      }
      case 'affection': {
        this.tone(ctx, now, 1350, 1750, 0.14, gainLevel * 0.7);
        break;
      }
      case 'surprised': {
        this.tone(ctx, now, 1600, 2950, 0.11, gainLevel * 0.85);
        break;
      }
      case 'sleepy': {
        this.tone(ctx, now, 1150, 820, 0.18, gainLevel * 0.5);
        break;
      }
      case 'flutter': {
        this.tone(ctx, now, 420, 620, 0.07, gainLevel * 0.35);
        break;
      }
    }
  }

  private tone(
    ctx: AudioContext,
    startTime: number,
    fStart: number,
    fEnd: number,
    duration: number,
    peakGain: number,
  ): void {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(fStart, startTime);
    osc.frequency.exponentialRampToValueAtTime(Math.max(80, fEnd), startTime + duration);

    gain.gain.setValueAtTime(0.0001, startTime);
    gain.gain.exponentialRampToValueAtTime(Math.max(0.0002, peakGain), startTime + duration * 0.25);
    gain.gain.exponentialRampToValueAtTime(0.0001, startTime + duration);

    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(startTime);
    osc.stop(startTime + duration + 0.02);
  }
}
