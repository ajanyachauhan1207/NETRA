import type { MithiAnimState, MithiSpriteTrack } from '../../types/mithi';

export interface MithiAtlasFrame {
  x: number;
  y: number;
  w: number;
  h: number;
  url: string;
}

export interface MithiTrackMeta {
  fps: number;
  frameWidth: number;
  frameHeight: number;
  frames: MithiAtlasFrame[];
}

export interface MithiAtlasManifest {
  atlasUrl: string;
  frameWidth: number;
  frameHeight: number;
  tracks: Record<string, MithiTrackMeta>;
}

interface TrackSpec {
  track: MithiSpriteTrack;
  fps: number;
  loop: boolean;
  fixedFrame?: number;
}

const STATE_TRACKS: Record<MithiAnimState, TrackSpec> = {
  IDLE: { track: 'idle', fps: 4, loop: true },
  BLINKING: { track: 'idle', fps: 8, loop: false },
  LOOKING_AROUND: { track: 'look', fps: 3.5, loop: true },
  CURIOUS: { track: 'expressions', fps: 2, loop: false, fixedFrame: 1 },
  HAPPY: { track: 'happy', fps: 7.5, loop: true },
  PETTING: { track: 'petting', fps: 5, loop: true },
  WALKING: { track: 'walking', fps: 7, loop: true },
  HOPPING: { track: 'hopping', fps: 8, loop: true },
  FLYING: { track: 'flying', fps: 11, loop: true },
  GLIDING: { track: 'gliding', fps: 6, loop: true },
  LANDING: { track: 'landing', fps: 9, loop: false },
  PERCHING: { track: 'perch', fps: 2.5, loop: true },
  SLEEPING: { track: 'sleeping', fps: 2.2, loop: true },
  WAKING: { track: 'wake', fps: 5, loop: false },
  PLAYING: { track: 'play', fps: 6.5, loop: true },
  WORKING: { track: 'perch', fps: 3, loop: true },
  CELEBRATING: { track: 'happy', fps: 8.5, loop: true },
  SURPRISED: { track: 'expressions', fps: 2, loop: false, fixedFrame: 2 },
};

export interface AtlasFrameDrawSpec {
  atlas: HTMLImageElement;
  sx: number;
  sy: number;
  sw: number;
  sh: number;
  finished: boolean;
}

/**
 * Validated sprite-atlas animation controller.
 * Pre-decodes the single transparent sprite atlas once and serves exact
 * source rectangles with deterministic delta-time frame progression.
 */
export class MithiAnimator {
  private manifest: MithiAtlasManifest | null = null;
  private atlasImg: HTMLImageElement | null = null;
  private atlasReady = false;
  private loadingPromise: Promise<void> | null = null;

  private frameIndex = 0;
  private frameAcc = 0;
  private lastState: MithiAnimState = 'IDLE';

  public loadManifest(): Promise<void> {
    if (this.loadingPromise) return this.loadingPromise;
    this.loadingPromise = (async () => {
      try {
        const res = await fetch('/assets/mithi/manifest.json');
        if (!res.ok) return;
        const data = (await res.json()) as MithiAtlasManifest;
        if (!data?.atlasUrl || !data?.tracks?.idle?.frames?.length) return;
        this.manifest = data;

        const img = new Image();
        img.src = data.atlasUrl;
        if (typeof img.decode === 'function') {
          await img.decode();
        } else {
          await new Promise<void>((resolve, reject) => {
            img.onload = () => resolve();
            img.onerror = () => reject(new Error('Failed to load MITHI atlas'));
          });
        }
        this.atlasImg = img;
        this.atlasReady = true;
      } catch {
        // Keep unready state cleanly if asset load fails
      }
    })();
    return this.loadingPromise;
  }

  public isReady(): boolean {
    return this.atlasReady && this.atlasImg !== null && this.manifest !== null;
  }

  public step(state: MithiAnimState, dt: number, reducedMotion: boolean): AtlasFrameDrawSpec | null {
    if (!this.atlasReady || !this.atlasImg || !this.manifest) return null;

    const spec = STATE_TRACKS[state] || STATE_TRACKS.IDLE;
    if (state !== this.lastState) {
      this.lastState = state;
      this.frameIndex = spec.fixedFrame ?? 0;
      this.frameAcc = 0;
    }

    const trackMeta = this.manifest.tracks[spec.track] || this.manifest.tracks.idle;
    const frames = trackMeta?.frames;
    if (!frames || frames.length === 0) return null;

    if (spec.fixedFrame !== undefined) {
      const idx = Math.min(spec.fixedFrame, frames.length - 1);
      const f = frames[idx];
      return {
        atlas: this.atlasImg,
        sx: f.x,
        sy: f.y,
        sw: f.w,
        sh: f.h,
        finished: false,
      };
    }

    const effectiveFps = reducedMotion ? Math.min(2, spec.fps) : trackMeta.fps || spec.fps;
    this.frameAcc += dt * effectiveFps;
    let finished = false;

    if (this.frameAcc >= 1) {
      const advance = Math.floor(this.frameAcc);
      this.frameAcc -= advance;
      if (spec.loop) {
        this.frameIndex = (this.frameIndex + advance) % frames.length;
      } else if (this.frameIndex + advance >= frames.length - 1) {
        this.frameIndex = frames.length - 1;
        finished = true;
      } else {
        this.frameIndex += advance;
      }
    }

    const safeIdx = Math.max(0, Math.min(this.frameIndex, frames.length - 1));
    const frame = frames[safeIdx];
    return {
      atlas: this.atlasImg,
      sx: frame.x,
      sy: frame.y,
      sw: frame.w,
      sh: frame.h,
      finished,
    };
  }
}
