export type AudioPrefs = {
  muted: boolean;
  masterVolume: number;
  ambientVolume: number;
  interfaceVolume: number;
  intelligenceVolume: number;
  notificationVolume: number;
  ambientEnabled: boolean;
  interfaceEnabled: boolean;
  reducedAudio: boolean;
};

export type SoundEventId =
  | 'click'
  | 'nav'
  | 'tab'
  | 'workspace'
  | 'model'
  | 'attach'
  | 'submit'
  | 'activate'
  | 'processing'
  | 'analyzing'
  | 'complete'
  | 'error';

export type AmbientProfile = 'idle' | 'active' | 'processing' | 'analyzing' | 'offline';

const STORAGE_KEY = 'netra_audio_prefs_v1';

const DEFAULT_PREFS: AudioPrefs = {
  muted: true, // Disabled/muted by default until user explicitly enables it
  masterVolume: 0.65,
  ambientVolume: 0.35,
  interfaceVolume: 0.55,
  intelligenceVolume: 0.6,
  notificationVolume: 0.65,
  ambientEnabled: true,
  interfaceEnabled: true,
  reducedAudio: false,
};

function loadPrefs(): AudioPrefs {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return { ...DEFAULT_PREFS };
    return { ...DEFAULT_PREFS, ...JSON.parse(raw) };
  } catch {
    return { ...DEFAULT_PREFS };
  }
}

class NetraAudioManager {
  private prefs: AudioPrefs = typeof window !== 'undefined' ? loadPrefs() : { ...DEFAULT_PREFS };
  private ctx: AudioContext | null = null;
  private masterGain: GainNode | null = null;
  private ambientGain: GainNode | null = null;
  private ambientFilter: BiquadFilterNode | null = null;
  private ambientOscA: OscillatorNode | null = null;
  private ambientOscB: OscillatorNode | null = null;
  private ambientLfo: OscillatorNode | null = null;

  private lastPlayed = new Map<SoundEventId, number>();
  private voiceDuck = 1.0;
  private profile: AmbientProfile = 'idle';
  private listeners = new Set<() => void>();

  constructor() {
    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', () => {
        this.applyGains();
      });
    }
  }

  public getPrefs(): AudioPrefs {
    return { ...this.prefs };
  }

  public getEngineState(): string {
    return this.ctx ? this.ctx.state : 'uninitialized';
  }

  public subscribe(fn: () => void): () => void {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  private notify(): void {
    this.listeners.forEach((fn) => fn());
  }

  public updatePrefs(patch: Partial<AudioPrefs>): void {
    this.prefs = { ...this.prefs, ...patch };
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(this.prefs));
    } catch {
      // ignore storage errors
    }
    if (!this.prefs.muted) {
      this.ensureContext();
    }
    this.applyGains();
    this.notify();
  }

  public toggleMute(): boolean {
    const nextMuted = !this.prefs.muted;
    this.updatePrefs({ muted: nextMuted });
    if (!nextMuted) {
      this.play('complete', 0);
    }
    return nextMuted;
  }

  public setVoiceDucked(ducked: boolean): void {
    this.voiceDuck = ducked ? 0.18 : 1.0;
    this.applyGains();
  }

  public setAmbientProfile(profile: AmbientProfile): void {
    this.profile = profile;
    this.applyGains();
  }

  private ensureContext(): AudioContext | null {
    if (typeof window === 'undefined' || this.prefs.muted) return null;
    if (!this.ctx) {
      const AC =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AC) return null;
      this.ctx = new AC();
      this.masterGain = this.ctx.createGain();
      this.masterGain.gain.value = this.prefs.muted ? 0 : this.prefs.masterVolume;
      this.masterGain.connect(this.ctx.destination);
      this.initAmbientDrone();
    }
    if (this.ctx.state === 'suspended') {
      this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  }

  private initAmbientDrone(): void {
    if (!this.ctx || !this.masterGain || this.ambientGain) return;

    this.ambientFilter = this.ctx.createBiquadFilter();
    this.ambientFilter.type = 'lowpass';
    this.ambientFilter.frequency.value = 380;
    this.ambientFilter.Q.value = 0.8;

    this.ambientGain = this.ctx.createGain();
    this.ambientGain.gain.value = 0;

    // Warm harmonic drone pair audible on laptop speakers (110 Hz A2 + 164.8 Hz E3)
    this.ambientOscA = this.ctx.createOscillator();
    this.ambientOscA.type = 'sine';
    this.ambientOscA.frequency.value = 110;

    this.ambientOscB = this.ctx.createOscillator();
    this.ambientOscB.type = 'triangle';
    this.ambientOscB.frequency.value = 164.81;

    const oscBGain = this.ctx.createGain();
    oscBGain.gain.value = 0.42;

    this.ambientLfo = this.ctx.createOscillator();
    this.ambientLfo.type = 'sine';
    this.ambientLfo.frequency.value = 0.08;
    const lfoGain = this.ctx.createGain();
    lfoGain.gain.value = 95;

    this.ambientLfo.connect(lfoGain);
    lfoGain.connect(this.ambientFilter.frequency);

    this.ambientOscA.connect(this.ambientFilter);
    this.ambientOscB.connect(oscBGain);
    oscBGain.connect(this.ambientFilter);

    this.ambientFilter.connect(this.ambientGain);
    this.ambientGain.connect(this.masterGain);

    this.ambientOscA.start();
    this.ambientOscB.start();
    this.ambientLfo.start();
  }

  private applyGains(): void {
    if (!this.ctx || !this.masterGain) return;
    const now = this.ctx.currentTime;
    const hidden = typeof document !== 'undefined' && document.hidden;
    const masterTarget = this.prefs.muted || hidden ? 0 : this.prefs.masterVolume;
    this.masterGain.gain.setTargetAtTime(masterTarget, now, 0.12);

    if (this.ambientGain && this.ambientFilter) {
      const profileScale =
        this.profile === 'offline'
          ? 0.0
          : this.profile === 'analyzing'
            ? 1.15
            : this.profile === 'processing'
              ? 1.0
              : this.profile === 'active'
                ? 0.8
                : 0.55;

      const cutoff =
        this.profile === 'analyzing'
          ? 540
          : this.profile === 'processing'
            ? 460
            : this.profile === 'active'
              ? 390
              : 320;

      const ambTarget =
        this.prefs.muted || !this.prefs.ambientEnabled || this.prefs.reducedAudio || hidden
          ? 0
          : this.prefs.ambientVolume * 0.22 * profileScale * this.voiceDuck;

      this.ambientGain.gain.setTargetAtTime(ambTarget, now, 0.35);
      this.ambientFilter.frequency.setTargetAtTime(cutoff, now, 0.5);
    }
  }

  private playTone(
    freqStart: number,
    freqEnd: number,
    duration: number,
    gainPeak: number,
    type: OscillatorType,
    pan = 0,
    delay = 0
  ): void {
    const ctx = this.ensureContext();
    if (!ctx || !this.masterGain) return;

    const trigger = () => {
      if (!this.masterGain) return;
      const start = ctx.currentTime + delay;
      const osc = ctx.createOscillator();
      const filter = ctx.createBiquadFilter();
      const gain = ctx.createGain();

      osc.type = type;
      osc.frequency.setValueAtTime(freqStart, start);
      if (freqEnd !== freqStart) {
        osc.frequency.exponentialRampToValueAtTime(Math.max(20, freqEnd), start + duration);
      }

      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(2400, start);

      gain.gain.setValueAtTime(0.0001, start);
      gain.gain.linearRampToValueAtTime(gainPeak, start + Math.min(0.025, duration * 0.25));
      gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);

      osc.connect(filter);
      filter.connect(gain);

      if (typeof ctx.createStereoPanner === 'function') {
        const panner = ctx.createStereoPanner();
        panner.pan.setValueAtTime(Math.max(-0.6, Math.min(0.6, pan)), start);
        gain.connect(panner);
        panner.connect(this.masterGain);
      } else {
        gain.connect(this.masterGain);
      }

      osc.start(start);
      osc.stop(start + duration + 0.03);
    };

    if (ctx.state === 'suspended') {
      ctx.resume().then(trigger).catch(() => {});
    } else {
      trigger();
    }
  }

  public play(id: SoundEventId, pan = 0): void {
    if (this.prefs.muted) return;
    if (typeof document !== 'undefined' && document.hidden) return;

    const isUi = id === 'click' || id === 'nav' || id === 'tab' || id === 'workspace' || id === 'attach';
    if (isUi && (!this.prefs.interfaceEnabled || this.prefs.reducedAudio)) return;

    // Duplicate-event prevention
    const nowMs = performance.now();
    const minGap = id === 'processing' || id === 'analyzing' ? 900 : 85;
    const prev = this.lastPlayed.get(id) ?? 0;
    if (nowMs - prev < minGap) return;
    this.lastPlayed.set(id, nowMs);

    const uiVol = this.prefs.interfaceVolume * 0.24 * this.voiceDuck;
    const intelVol = this.prefs.intelligenceVolume * 0.28 * this.voiceDuck;
    const notifVol = this.prefs.notificationVolume * 0.32 * this.voiceDuck;

    switch (id) {
      case 'click':
        this.playTone(520, 440, 0.06, uiVol * 0.8, 'sine', pan);
        break;
      case 'nav':
        this.playTone(390, 520, 0.11, uiVol, 'sine', -0.35);
        break;
      case 'tab':
        this.playTone(620, 740, 0.08, uiVol * 0.75, 'sine', 0.35);
        break;
      case 'workspace':
        this.playTone(240, 420, 0.2, uiVol, 'triangle', 0.3);
        break;
      case 'model':
        this.playTone(330, 495, 0.18, intelVol * 0.85, 'sine', 0);
        this.playTone(660, 740, 0.22, intelVol * 0.45, 'sine', 0, 0.04);
        break;
      case 'attach':
        this.playTone(480, 680, 0.12, uiVol, 'sine', 0);
        break;
      case 'submit':
        this.playTone(260, 520, 0.22, intelVol, 'sine', 0);
        this.playTone(520, 780, 0.18, intelVol * 0.45, 'triangle', 0, 0.06);
        break;
      case 'activate':
        this.playTone(220, 440, 0.32, intelVol * 0.9, 'sine', 0);
        break;
      case 'processing':
        this.playTone(196, 246.94, 0.4, intelVol * 0.7, 'sine', 0);
        break;
      case 'analyzing':
        this.playTone(164.81, 220, 0.48, intelVol * 0.75, 'triangle', 0);
        break;
      case 'complete':
        // Warm major-9th confirmation chime
        this.playTone(440, 440, 0.28, notifVol * 0.75, 'sine', 0, 0);
        this.playTone(554.37, 554.37, 0.32, notifVol * 0.65, 'sine', 0.15, 0.07);
        this.playTone(659.25, 659.25, 0.42, notifVol * 0.55, 'sine', -0.15, 0.14);
        break;
      case 'error':
        // Restrained low-pitched warning tone
        this.playTone(190, 145, 0.28, notifVol * 0.9, 'triangle', 0);
        this.playTone(145, 130, 0.32, notifVol * 0.65, 'sine', 0, 0.12);
        break;
    }
  }
}

export const audioManager = new NetraAudioManager();
