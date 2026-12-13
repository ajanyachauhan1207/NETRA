import { useEffect, useState } from 'react';
import { Activity, Bird, KeyRound, ShieldCheck, Volume2, X } from 'lucide-react';
import { audioManager, type AudioPrefs } from '../audio/AudioManager';
import { mithiEngine } from './Mithi/MithiBehaviourEngine';
import type { MithiPrefs } from '../types/mithi';
import { getStoredApiKey, netraApi, setStoredApiKey, type NICStatus, type TelemetrySnapshot } from '../lib/netra';

type Props = {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
};

export function SettingsModal({ open, onClose, onSaved }: Props) {
  const [apiKey, setApiKey] = useState(getStoredApiKey());
  const [testing, setTesting] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');
  const [audioPrefs, setAudioPrefs] = useState<AudioPrefs>(() => audioManager.getPrefs());
  const [mithiPrefs, setMithiPrefs] = useState<MithiPrefs>(() => mithiEngine.getPrefs());
  const [telemetry, setTelemetry] = useState<TelemetrySnapshot | null>(null);
  const [nicStatus, setNicStatus] = useState<NICStatus | null>(null);

  useEffect(() => {
    const u1 = audioManager.subscribe(() => setAudioPrefs(audioManager.getPrefs()));
    const u2 = mithiEngine.subscribePrefs(setMithiPrefs);
    return () => {
      u1();
      u2();
    };
  }, []);

  useEffect(() => {
    if (!open) return;
    netraApi.getTelemetry().then(setTelemetry).catch(() => {});
    netraApi.getNicStatus().then(setNicStatus).catch(() => {});
  }, [open]);

  if (!open) return null;

  async function handleSave() {
    setStoredApiKey(apiKey);
    setTesting(true);
    setStatusMsg('');
    try {
      const health = await netraApi.getHealth();
      await netraApi.getMetrics();
      setStatusMsg(`Connected (${health.status}) — RBAC token verified.`);
      onSaved();
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : 'Connection check failed');
    } finally {
      setTesting(false);
    }
  }

  function handleClear() {
    setApiKey('');
    setStoredApiKey('');
    setStatusMsg('Token cleared from localStorage.');
    onSaved();
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card settings-modal-lg" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <div className="modal-title">
            <KeyRound size={16} />
            <span>SYSTEM, RBAC &amp; AUDIO SETTINGS</span>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Close settings">
            <X size={16} />
          </button>
        </div>

        <p className="modal-desc">
          Enter your <code>NETRA_API_KEY</code> or multi-user <code>NETRA_RBAC_KEYS</code> token. Stored locally and sent via <code>X-API-Key</code>.
        </p>
        <div className="modal-field">
          <label className="micro-label">API / RBAC TOKEN</label>
          <input
            type="password"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="Leave blank for local dev mode…"
          />
        </div>
        {statusMsg && (
          <div className="modal-status">
            <ShieldCheck size={14} />
            <span>{statusMsg}</span>
          </div>
        )}
        <div className="modal-actions">
          <button className="btn-ghost" onClick={handleClear}>
            CLEAR TOKEN
          </button>
          <button className="send-button" onClick={handleSave} disabled={testing}>
            {testing ? 'VERIFYING…' : 'SAVE & VERIFY'}
          </button>
        </div>

        {/* Audio Settings Section */}
        <div className="audio-settings-box">
          <div className="audio-settings-head">
            <span className="modal-title">
              <Volume2 size={15} /> SPATIAL AUDIO ({audioManager.getEngineState().toUpperCase()})
            </span>
            <div style={{ display: 'flex', gap: 6 }}>
              <button
                className="hud-mini-btn"
                onClick={() => {
                  if (audioPrefs.muted) audioManager.updatePrefs({ muted: false });
                  audioManager.play('complete', 0);
                }}
              >
                TEST SOUND
              </button>
              <button
                className={`hud-refine-chip ${audioPrefs.muted ? '' : 'is-active'}`}
                onClick={() => audioManager.toggleMute()}
              >
                {audioPrefs.muted ? 'MUTED (ENABLE)' : 'ACTIVE (MUTE ALL)'}
              </button>
            </div>
          </div>

          <div className="audio-toggles-row">
            <label className="audio-check">
              <input
                type="checkbox"
                checked={audioPrefs.ambientEnabled}
                onChange={(e) => audioManager.updatePrefs({ ambientEnabled: e.target.checked })}
              />
              <span>Ambient Soundscape</span>
            </label>
            <label className="audio-check">
              <input
                type="checkbox"
                checked={audioPrefs.interfaceEnabled}
                onChange={(e) => audioManager.updatePrefs({ interfaceEnabled: e.target.checked })}
              />
              <span>Interface Sounds</span>
            </label>
            <label className="audio-check">
              <input
                type="checkbox"
                checked={audioPrefs.reducedAudio}
                onChange={(e) => audioManager.updatePrefs({ reducedAudio: e.target.checked })}
              />
              <span>Reduced Audio Mode</span>
            </label>
          </div>

          <div className="audio-sliders-grid">
            {(
              [
                ['masterVolume', 'Master Volume'],
                ['ambientVolume', 'Ambient Volume'],
                ['interfaceVolume', 'Interface Volume'],
                ['intelligenceVolume', 'Intelligence Volume'],
                ['notificationVolume', 'Notification Volume'],
              ] as Array<[keyof AudioPrefs, string]>
            ).map(([key, label]) => (
              <label key={key} className="audio-slider-item">
                <div className="audio-slider-label">
                  <span>{label}</span>
                  <b>{Math.round((audioPrefs[key] as number) * 100)}%</b>
                </div>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  value={audioPrefs[key] as number}
                  onChange={(e) => audioManager.updatePrefs({ [key]: Number(e.target.value) })}
                />
              </label>
            ))}
          </div>
        </div>

        {/* MITHI Companion Settings Section */}
        <div className="audio-settings-box" style={{ marginTop: 12 }}>
          <div className="audio-settings-head">
            <span className="modal-title">
              <Bird size={15} /> MITHI COMPANION (2D FREE-ROAMING)
            </span>
            <button
              className="hud-mini-btn"
              onClick={() => mithiEngine.flyToCursor()}
              disabled={!mithiPrefs.enabled}
            >
              CALL MITHI
            </button>
          </div>
          <div className="audio-toggles-row">
            <label className="audio-check">
              <input
                type="checkbox"
                checked={mithiPrefs.enabled}
                onChange={(e) => mithiEngine.updatePrefs({ enabled: e.target.checked })}
              />
              <span>Show MITHI</span>
            </label>
            <label className="audio-check">
              <input
                type="checkbox"
                checked={!mithiPrefs.muted}
                onChange={(e) => mithiEngine.updatePrefs({ muted: !e.target.checked })}
              />
              <span>Chirps Enabled</span>
            </label>
            <label className="audio-check">
              <input
                type="checkbox"
                checked={mithiPrefs.autonomousRoaming}
                onChange={(e) => mithiEngine.updatePrefs({ autonomousRoaming: e.target.checked })}
              />
              <span>Autonomous Roaming</span>
            </label>
            <label className="audio-check">
              <input
                type="checkbox"
                checked={mithiPrefs.reducedMotion}
                onChange={(e) => mithiEngine.updatePrefs({ reducedMotion: e.target.checked })}
              />
              <span>Reduced Motion</span>
            </label>
          </div>
          <label className="audio-slider-item" style={{ marginTop: 8 }}>
            <div className="audio-slider-label">
              <span>MITHI Chirp Volume</span>
              <b>{Math.round(mithiPrefs.volume * 100)}%</b>
            </div>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={mithiPrefs.volume}
              onChange={(e) => mithiEngine.updatePrefs({ volume: Number(e.target.value) })}
            />
          </label>
        </div>

        {/* Performance Telemetry Section */}
        <div className="audio-settings-box" style={{ marginTop: 12 }}>
          <div className="audio-settings-head">
            <span className="modal-title">
              <Activity size={15} /> PERFORMANCE TELEMETRY
            </span>
            <button
              className="hud-mini-btn"
              onClick={() => netraApi.getTelemetry().then(setTelemetry).catch(() => {})}
            >
              REFRESH
            </button>
          </div>
          {telemetry ? (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 8, marginTop: 8, fontSize: 12 }}>
              <div>TTFT Avg: <b>{telemetry.latencies.ttft_ms?.avg_ms ?? 0} ms</b></div>
              <div>Gemini Avg: <b>{telemetry.latencies.gemini_api_ms?.avg_ms ?? 0} ms</b></div>
              <div>Router Avg: <b>{telemetry.latencies.classification_ms?.avg_ms ?? 0} ms</b></div>
              <div>Search Avg: <b>{telemetry.latencies.search_ms?.avg_ms ?? 0} ms</b></div>
              <div>Memory Avg: <b>{telemetry.latencies.memory_ms?.avg_ms ?? 0} ms</b></div>
              <div>Agent Avg: <b>{telemetry.latencies.agent_ms?.avg_ms ?? 0} ms</b></div>
              <div>Tokens: <b>{telemetry.counters.tokens_total}</b></div>
              <div>Retries: <b>{telemetry.counters.retries_total}</b></div>
              <div>Cache Hit: <b>{Math.round(telemetry.overall_cache_hit_rate * 100)}%</b></div>
              <div>Router Ver: <b>{telemetry.router_model?.version ?? 'v1'}</b></div>
              <div>Router F1: <b>{telemetry.router_model?.cv_f1 ?? 0}</b></div>
              <div>Router ECE: <b>{telemetry.router_model?.ece ?? 0}</b></div>
              {nicStatus && (
                <>
                  <div>NIC Mode: <b>{nicStatus.deployment_mode.toUpperCase()}</b></div>
                  <div>NIC PyTorch: <b>{nicStatus.multitask_loaded ? 'READY' : 'FALLBACK'}</b></div>
                  <div>Shadow Agree: <b>{Math.round(nicStatus.shadow.agent_agreement * 100)}%</b></div>
                </>
              )}
            </div>
          ) : (
            <div style={{ fontSize: 12, opacity: 0.7, marginTop: 6 }}>No telemetry samples yet.</div>
          )}
        </div>
      </div>
    </div>
  );
}
