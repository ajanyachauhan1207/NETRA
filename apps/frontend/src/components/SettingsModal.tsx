import { useState } from 'react';
import { KeyRound, ShieldCheck, X } from 'lucide-react';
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
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <div className="modal-title">
            <KeyRound size={16} />
            <span>CORE ACCESS & RBAC TOKEN</span>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Close settings">
            <X size={16} />
          </button>
        </div>
        <p className="modal-desc">
          Enter your <code>NETRA_API_KEY</code> or multi-user <code>NETRA_RBAC_KEYS</code> token. Stored locally in your browser and sent via <code>X-API-Key</code>.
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
      </div>
    </div>
  );
}
