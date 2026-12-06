import { useEffect, useState } from 'react';
import { Bell, BookOpen, Eye, Power, Settings2, Volume2, VolumeX, Wifi, WifiOff } from 'lucide-react';
import { audioManager } from '../../audio/AudioManager';
import type { NetraAnimState } from '../../engine/ColorController';

type Props = {
  apiStatus: 'checking' | 'online' | 'auth' | 'offline';
  animState: NetraAnimState;
  pendingApprovals: number;
  onOpenGuide: () => void;
  onOpenSettings: () => void;
  onOpenSystem: () => void;
  onShutdown: () => void;
};

export function TopBar({
  apiStatus,
  animState,
  pendingApprovals,
  onOpenGuide,
  onOpenSettings,
  onOpenSystem,
  onShutdown,
}: Props) {
  const [clock, setClock] = useState(() => new Date().toLocaleTimeString([], { hour12: false }));
  const [muted, setMuted] = useState(() => audioManager.getPrefs().muted);

  useEffect(() => {
    const id = window.setInterval(() => {
      setClock(new Date().toLocaleTimeString([], { hour12: false }));
    }, 1000);
    const unsub = audioManager.subscribe(() => setMuted(audioManager.getPrefs().muted));
    return () => {
      window.clearInterval(id);
      unsub();
    };
  }, []);

  const healthLabel =
    apiStatus === 'online'
      ? 'NOMINAL'
      : apiStatus === 'auth'
        ? 'AUTH LOCK'
        : apiStatus === 'checking'
          ? 'SYNCING'
          : 'OFFLINE';

  return (
    <header className="hud-topbar hud-fade">
      <div className="hud-brand">
        <div className="hud-logo-box">
          <Eye size={18} strokeWidth={1.7} />
        </div>
        <div>
          <div className="hud-brand-title">
            NETRA<span>.</span>
          </div>
          <div className="hud-brand-sub">NEURAL INTELLIGENCE SYSTEM · नेत्र</div>
        </div>
      </div>

      <div className="hud-state-banner">
        <span className={`state-led led-${animState}`} />
        <span>STATE: {animState.toUpperCase()}</span>
      </div>

      <div className="hud-top-right">
        <div className="hud-chip">
          {apiStatus === 'offline' ? <WifiOff size={13} /> : <Wifi size={13} />}
          <span>{apiStatus === 'online' ? 'ONLINE' : apiStatus.toUpperCase()}</span>
        </div>
        <div className="hud-chip">
          <span>HEALTH: {healthLabel}</span>
        </div>
        <div className="hud-chip hud-clock">{clock}</div>
        <button
          className={`hud-audio-btn ${muted ? '' : 'is-on'}`}
          onClick={() => audioManager.toggleMute()}
          title={muted ? 'Enable NETRA Spatial Audio' : 'Mute NETRA Audio'}
          aria-label={muted ? 'Enable Audio' : 'Mute Audio'}
        >
          {muted ? <VolumeX size={14} /> : <Volume2 size={14} />}
          <span>{muted ? 'MUTED' : 'AUDIO'}</span>
        </button>
        <button className="hud-guide-btn" onClick={onOpenGuide} title="Open NETRA User Guide">
          <BookOpen size={13} />
          <span>USER GUIDE</span>
        </button>
        <button
          className="hud-icon-btn"
          onClick={onOpenSystem}
          title={pendingApprovals > 0 ? `${pendingApprovals} pending approvals` : 'Notifications & Approvals'}
        >
          <Bell size={15} />
          {pendingApprovals > 0 && <span className="hud-badge">{pendingApprovals}</span>}
        </button>
        <button className="hud-icon-btn" onClick={onOpenSettings} title="Access & RBAC Settings">
          <Settings2 size={15} />
        </button>
        <button className="hud-icon-btn" onClick={onShutdown} title="Collapse / Sleep NETRA">
          <Power size={15} />
        </button>
      </div>
    </header>
  );
}
