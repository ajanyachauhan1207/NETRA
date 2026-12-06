import { useState } from 'react';
import { CalendarClock, Copy, Play, Plus, Trash2, Webhook } from 'lucide-react';
import { netraApi, type ScheduleItem, type WorkflowTemplate } from '../lib/netra';

type Props = {
  schedules: ScheduleItem[];
  templates: WorkflowTemplate[];
  onRefresh: () => void;
  onNotify: (msg: string) => void;
};

export function AutomationsPanel({ schedules, templates, onRefresh, onNotify }: Props) {
  const [name, setName] = useState('');
  const [task, setTask] = useState('');
  const [mode, setMode] = useState<'plan' | 'task'>('plan');
  const [cron, setCron] = useState('daily');
  const [creating, setCreating] = useState(false);

  const [hookName, setHookName] = useState('github-push');
  const [hookTemplateId, setHookTemplateId] = useState('');
  const [hookTask, setHookTask] = useState('run pre-release security and code checks');
  const [firingHook, setFiringHook] = useState(false);

  async function handleCreate() {
    if (!name.trim() || !task.trim()) return;
    setCreating(true);
    try {
      await netraApi.createSchedule(name.trim(), task.trim(), mode, cron.trim() || 'daily');
      setName('');
      setTask('');
      onNotify('Schedule created.');
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to create schedule');
    } finally {
      setCreating(false);
    }
  }

  async function handleRun(id: string) {
    try {
      await netraApi.runSchedule(id);
      onNotify(`Triggered schedule ${id} in background.`);
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to run schedule');
    }
  }

  async function handleDelete(id: string) {
    try {
      await netraApi.deleteSchedule(id);
      onNotify(`Deleted schedule ${id}.`);
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Delete requires admin role');
    }
  }

  const webhookPayload = hookTemplateId
    ? JSON.stringify({ template_id: hookTemplateId })
    : JSON.stringify({ task: hookTask.trim(), mode: 'plan' });

  const curlSnippet = `curl -X POST http://127.0.0.1:8000/webhooks/${encodeURIComponent(hookName || 'hook')} \\\n  -H "Content-Type: application/json" \\\n  -H "X-API-Key: $NETRA_API_KEY" \\\n  -d '${webhookPayload}'`;

  async function handleTestWebhook() {
    setFiringHook(true);
    try {
      const body = hookTemplateId
        ? { template_id: hookTemplateId }
        : { task: hookTask.trim(), mode: 'plan' };
      const res = await netraApi.triggerWebhook(hookName.trim() || 'manual', body);
      onNotify(`Webhook "${res.hook}" queued job ${res.job_id}.`);
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Webhook trigger failed');
    } finally {
      setFiringHook(false);
    }
  }

  function handleCopyCurl() {
    navigator.clipboard?.writeText(curlSnippet);
    onNotify('Copied webhook curl snippet to clipboard.');
  }

  return (
    <section className="alternate-panel">
      <div className="files-head">
        <div className="eyebrow">06 / AUTOMATIONS & WEBHOOKS</div>
        <button className="text-link" onClick={onRefresh}>
          REFRESH SCHEDULES
        </button>
      </div>
      <h2>Autonomous triggers on demand.</h2>
      <p>
        Create recurring cron schedules and build signed external webhook triggers for CI/CD, data pipelines, and alerts.
      </p>

      {/* Create Schedule */}
      <div className="systems-card">
        <div className="micro-label">
          <CalendarClock size={12} /> NEW RECURRING SCHEDULE
        </div>
        <div className="auto-form-grid">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Schedule name (e.g. Nightly Audit)"
          />
          <input
            value={cron}
            onChange={(e) => setCron(e.target.value)}
            placeholder="Cron (daily, hourly, 0 9 * * 1)"
          />
          <select value={mode} onChange={(e) => setMode(e.target.value as 'plan' | 'task')}>
            <option value="plan">Plan Mode</option>
            <option value="task">Direct Task</option>
          </select>
        </div>
        <div className="auto-task-row">
          <input
            value={task}
            onChange={(e) => setTask(e.target.value)}
            placeholder="Task prompt to run on schedule…"
          />
          <button
            className="send-button"
            onClick={handleCreate}
            disabled={creating || !name.trim() || !task.trim()}
          >
            <Plus size={14} /> {creating ? 'SAVING…' : 'CREATE'}
          </button>
        </div>

        <div className="approvals-list" style={{ marginTop: 14 }}>
          {schedules.length === 0 ? (
            <div className="empty-state">No schedules saved yet.</div>
          ) : (
            schedules.map((s) => (
              <div key={s.schedule_id} className="approval-row">
                <div className="approval-info">
                  <div className="approval-title">
                    <b>{s.name}</b>
                    <span className="status-pill">{s.cron}</span>
                    <span className="status-pill">{s.mode.toUpperCase()}</span>
                  </div>
                  <div className="approval-task">{s.task}</div>
                </div>
                <div className="approval-actions">
                  <button className="btn-approve" onClick={() => handleRun(s.schedule_id)}>
                    <Play size={12} /> RUN NOW
                  </button>
                  <button className="btn-deny" onClick={() => handleDelete(s.schedule_id)}>
                    <Trash2 size={12} />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Webhook Builder */}
      <div className="systems-card">
        <div className="files-head">
          <span className="micro-label">
            <Webhook size={12} /> EXTERNAL WEBHOOK BUILDER
          </span>
          <button className="btn-ghost" onClick={handleCopyCurl}>
            <Copy size={12} /> COPY CURL
          </button>
        </div>
        <div className="auto-form-grid" style={{ marginTop: 12 }}>
          <input
            value={hookName}
            onChange={(e) => setHookName(e.target.value)}
            placeholder="Hook name (e.g. github-push)"
          />
          <select value={hookTemplateId} onChange={(e) => setHookTemplateId(e.target.value)}>
            <option value="">Custom Task Payload</option>
            {templates.map((t) => (
              <option key={t.template_id} value={t.template_id}>
                Template: {t.name}
              </option>
            ))}
          </select>
          <button className="send-button" onClick={handleTestWebhook} disabled={firingHook}>
            <Play size={13} /> {firingHook ? 'FIRING…' : 'TEST WEBHOOK'}
          </button>
        </div>
        {!hookTemplateId && (
          <div className="auto-task-row">
            <input
              value={hookTask}
              onChange={(e) => setHookTask(e.target.value)}
              placeholder="Webhook task payload…"
            />
          </div>
        )}
        <pre className="webhook-code">{curlSnippet}</pre>
      </div>
    </section>
  );
}
