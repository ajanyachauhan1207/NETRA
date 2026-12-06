import { useEffect, useState } from 'react';
import { KeyRound, ShieldCheck, Volume2, X } from 'lucide-react';
import { audioManager, type AudioPrefs } from '../audio/AudioManager';
import { getStoredApiKey, netraApi, setStoredApiKey } from '../lib/netra';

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

  useEffect(() => {
    return audioManager.subscribe(() => setAudioPrefs(audioManager.getPrefs()));
  }, []);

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
      </div>
    </div>
  );
}
