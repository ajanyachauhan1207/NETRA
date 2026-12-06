import { useState } from 'react';
import {
  Activity,
  BrainCircuit,
  Check,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  X,
} from 'lucide-react';
import {
  netraApi,
  type ApprovalItem,
  type AuditEntry,
  type MetricsSummary,
  type RouterPrediction,
} from '../lib/netra';

type Props = {
  metrics: MetricsSummary | null;
  approvals: ApprovalItem[];
  auditEntries: AuditEntry[];
  onRefresh: () => void;
  onNotify: (msg: string) => void;
};

export function SystemsPanel({ metrics, approvals, auditEntries, onRefresh, onNotify }: Props) {
  const [probePrompt, setProbePrompt] = useState('');
  const [prediction, setPrediction] = useState<RouterPrediction | null>(null);
  const [training, setTraining] = useState(false);

  async function handlePredict(text: string) {
    setProbePrompt(text);
    if (!text.trim()) {
      setPrediction(null);
      return;
    }
    try {
      const pred = await netraApi.predictRouter(text);
      setPrediction(pred);
    } catch {
      // ignore transient errors
    }
  }

  async function handleRetrain() {
    setTraining(true);
    try {
      await netraApi.trainRouter();
      onNotify('Neural router retrained from run logs.');
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Retrain requires admin role');
    } finally {
      setTraining(false);
    }
  }

  async function handleDecision(id: string, approved: boolean) {
    try {
      await netraApi.decideApproval(id, approved, approved ? 'Approved in Iris UI' : 'Denied in Iris UI');
      onNotify(`Approval ${id} ${approved ? 'approved' : 'denied'}.`);
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Approval action requires admin role');
    }
  }

  const pendingApprovals = approvals.filter((a) => a.status === 'pending');

  return (
    <section className="alternate-panel">
      <div className="files-head">
        <div className="eyebrow">05 / SYSTEM OBSERVABILITY & GOVERNANCE</div>
        <button className="text-link" onClick={onRefresh}>
          <RefreshCw size={12} /> REFRESH TELEMETRY
        </button>
      </div>
      <h2>Every signal has a story.</h2>
      <p>
        Live execution metrics, Neural Orchestrator routing predictions, human-in-the-loop approvals, and RBAC audit logs.
      </p>

      <div className="infra-grid">
        <div>
          <Activity />
          <b>{metrics?.total_runs ?? 0} Total Runs</b>
          <small>
            Avg {metrics?.avg_seconds ?? 0}s · {metrics?.total_tool_errors ?? 0} tool errors
          </small>
        </div>
        <div>
          <BrainCircuit />
          <b>{(metrics?.total_tokens ?? 0).toLocaleString()} Tokens</b>
          <small>
            {metrics && Object.keys(metrics.by_agent).length > 0
              ? Object.entries(metrics.by_agent)
                  .slice(0, 4)
                  .map(([k, v]) => `${k}:${v}`)
                  .join(' · ')
              : 'Model telemetry ready'}
          </small>
        </div>
        <div>
          <ShieldCheck />
          <b>{pendingApprovals.length} Pending Approvals</b>
          <small>{auditEntries.length} recent audit events</small>
        </div>
      </div>

      {/* Neural Router Live Predictor */}
      <div className="systems-card">
        <div className="files-head">
          <span className="micro-label">NEURAL ORCHESTRATOR LIVE PREDICTOR</span>
          <button className="btn-ghost" onClick={handleRetrain} disabled={training}>
            {training ? 'TRAINING…' : 'RETRAIN ROUTER'}
          </button>
        </div>
        <div className="dock-input">
          <input
            value={probePrompt}
            onChange={(e) => handlePredict(e.target.value)}
            placeholder="Type any task to inspect Neural Router predictions (agent, workflow, sensitivity risk)…"
          />
        </div>
        {prediction && (
          <div className="router-badges">
            <span className="router-badge">
              AGENT: <b>{(prediction.agent?.agent || 'unknown').toUpperCase()}</b>
            </span>
            <span className="router-badge">
              WORKFLOW: <b>{(prediction.workflow?.workflow || 'single').toUpperCase()}</b>
            </span>
            <span className={`router-badge ${prediction.risk?.sensitive ? 'risk-high' : 'risk-low'}`}>
              RISK: <b>{prediction.risk?.sensitive ? 'SENSITIVE (APPROVAL)' : 'SAFE'}</b>
            </span>
          </div>
        )}
      </div>

      {/* Approvals Queue */}
      <div className="systems-card">
        <div className="micro-label">HUMAN-IN-THE-LOOP APPROVALS ({pendingApprovals.length} PENDING)</div>
        {approvals.length === 0 ? (
          <div className="empty-state">No approval checkpoints recorded.</div>
        ) : (
          <div className="approvals-list">
            {approvals.slice(0, 8).map((ap) => (
              <div key={ap.approval_id} className="approval-row">
                <div className="approval-info">
                  <div className="approval-title">
                    <ShieldAlert size={13} />
                    <b>{ap.tool}</b>
                    <span className={`status-pill status-${ap.status}`}>{ap.status.toUpperCase()}</span>
                  </div>
                  <small>{ap.reason} · Agent: {ap.agent}</small>
                  <div className="approval-task">{ap.task}</div>
                </div>
                {ap.status === 'pending' && (
                  <div className="approval-actions">
                    <button className="btn-approve" onClick={() => handleDecision(ap.approval_id, true)}>
                      <Check size={13} /> APPROVE
                    </button>
                    <button className="btn-deny" onClick={() => handleDecision(ap.approval_id, false)}>
                      <X size={13} /> DENY
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Admin Audit Log */}
      {auditEntries.length > 0 && (
        <div className="systems-card">
          <div className="micro-label">RBAC AUDIT TRAIL</div>
          <div className="history-list" style={{ marginTop: 10 }}>
            {auditEntries.slice(0, 10).map((e) => (
              <div key={e.audit_id} className="history-row">
                <span className="history-dot" />
                <span>
                  <b>{e.principal}</b> ({e.role}) · {e.action} — <code>{e.detail}</code>
                </span>
                <span className="history-time">{e.created_at.slice(11, 19)}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
