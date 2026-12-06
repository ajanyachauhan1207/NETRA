import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Activity,
  ArrowUpRight,
  AudioLines,
  CalendarClock,
  ChevronDown,
  Command,
  Eye,
  Hexagon,
  Layers3,
  Network,
  Plus,
  Settings2,
  ShieldCheck,
  Sparkles,
  TerminalSquare,
  X,
} from 'lucide-react';
import {
  agents,
  netraApi,
  streamJob,
  type AgentId,
  type ApprovalItem,
  type AuditEntry,
  type GraphSummary,
  type MetricsSummary,
  type PipelineNode,
  type PluginInfo,
  type RouterPrediction,
  type ScheduleItem,
  type WorkflowTemplate,
  type WorkspaceFileItem,
} from './lib/netra';
import { AgentSubdomains } from './components/AgentSubdomains';
import { AutomationsPanel } from './components/AutomationsPanel';
import { CommandPalette } from './components/CommandPalette';
import { MemoryPanel } from './components/MemoryPanel';
import { NeuralField } from './components/NeuralField';
import { NeuralIris } from './components/NeuralIris';
import { SandTransition } from './components/SandTransition';
import { SettingsModal } from './components/SettingsModal';
import { SystemsPanel } from './components/SystemsPanel';
import { WorkspacePanel } from './components/WorkspacePanel';

const navItems = [
  { id: 'overview', label: 'Overview', icon: Eye },
  { id: 'agents', label: 'Agent field', icon: Network },
  { id: 'workspace', label: 'Workspace', icon: TerminalSquare },
  { id: 'memory', label: 'Memory', icon: Layers3 },
  { id: 'automations', label: 'Automate', icon: CalendarClock },
  { id: 'systems', label: 'Systems', icon: Activity },
] as const;
type View = (typeof navItems)[number]['id'];

export default function App() {
  const [view, setView] = useState<View>('overview');
  const [activeAgent, setActiveAgent] = useState<AgentId | 'core'>('core');
  const [selectedPlugin, setSelectedPlugin] = useState<string | null>(null);
  const [prompt, setPrompt] = useState('');
  const [mode, setMode] = useState<'task' | 'plan'>('plan');
  const [running, setRunning] = useState(false);
  const [notice, setNotice] = useState('');
  const [impulse, setImpulse] = useState({ key: 0, color: '#65d9d0', glow: '101,217,208', kind: 'wake' });
  const [history, setHistory] = useState<string[]>([
    'NETRA core initialized',
    'Shared intelligence layer standing by',
    'Eight specialist agents available',
  ]);

  const [apiStatus, setApiStatus] = useState<'checking' | 'online' | 'auth' | 'offline'>('checking');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);

  const [plugins, setPlugins] = useState<PluginInfo[]>([]);
  const [templates, setTemplates] = useState<WorkflowTemplate[]>([]);
  const [files, setFiles] = useState<WorkspaceFileItem[]>([]);
  const [pipeline, setPipeline] = useState<PipelineNode[]>([]);
  const [resultText, setResultText] = useState('');
  const [memoryStats, setMemoryStats] = useState<{ total_chunks: number; by_kind: Record<string, number> } | null>(null);
  const [graph, setGraph] = useState<GraphSummary | null>(null);
  const [metrics, setMetrics] = useState<MetricsSummary | null>(null);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [schedules, setSchedules] = useState<ScheduleItem[]>([]);
  const [auditEntries, setAuditEntries] = useState<AuditEntry[]>([]);
  const [dockPrediction, setDockPrediction] = useState<RouterPrediction | null>(null);
  const [listening, setListening] = useState(false);
  const [typingPulse, setTypingPulse] = useState(0);
  const [isTyping, setIsTyping] = useState(false);
  const [dockFocused, setDockFocused] = useState(false);
  const typingTimerRef = useRef<number | null>(null);

  const streamCleanupRef = useRef<(() => void) | null>(null);

  const selected = useMemo(() => agents.find((agent) => agent.id === activeAgent), [activeAgent]);
  const predictedAgent = useMemo(
    () =>
      activeAgent === 'core' && dockPrediction?.agent?.agent
        ? agents.find((a) => a.id === dockPrediction.agent?.agent)
        : undefined,
    [activeAgent, dockPrediction]
  );
  const effectiveAgent = selected ?? predictedAgent;
  const accent = effectiveAgent?.color ?? '#65d9d0';
  const accentGlow = effectiveAgent?.glow ?? '101,217,208';
  const activeName = selectedPlugin ? selectedPlugin.toUpperCase() : effectiveAgent?.name ?? 'NETRA CORE';

  function handlePromptChange(nextValue: string) {
    setPrompt(nextValue);
    setTypingPulse((p) => p + 1);
    setIsTyping(true);
    if (typingTimerRef.current) window.clearTimeout(typingTimerRef.current);
    typingTimerRef.current = window.setTimeout(() => setIsTyping(false), 950);
  }

  function triggerImpulse(agentId: AgentId | 'core' = activeAgent, kind = 'action') {
    const agent = agents.find((item) => item.id === agentId);
    setImpulse((current) => ({
      key: current.key + 1,
      color: agent?.color ?? '#65d9d0',
      glow: agent?.glow ?? '101,217,208',
      kind,
    }));
  }

  function navigate(next: View) {
    setView(next);
    triggerImpulse(activeAgent, 'navigation');
  }

  const refreshAll = useCallback(async () => {
    try {
      await netraApi.getHealth();
      setApiStatus('online');
    } catch {
      setApiStatus('offline');
      return;
    }

    const [pl, tp, fl, ms, gr, mt, ap, sc] = await Promise.allSettled([
      netraApi.listPlugins(),
      netraApi.listTemplates(),
      netraApi.listWorkspaceFiles(),
      netraApi.getMemoryStats(),
      netraApi.getGraph(),
      netraApi.getMetrics(),
      netraApi.listApprovals(),
      netraApi.listSchedules(),
    ]);

    if (pl.status === 'fulfilled') setPlugins(pl.value.plugins || []);
    if (tp.status === 'fulfilled') setTemplates(tp.value.templates || []);
    if (fl.status === 'fulfilled') setFiles(fl.value.files || []);
    if (ms.status === 'fulfilled') setMemoryStats(ms.value);
    if (gr.status === 'fulfilled') setGraph(gr.value);
    if (mt.status === 'fulfilled') setMetrics(mt.value);
    if (ap.status === 'fulfilled') setApprovals(ap.value || []);
    if (sc.status === 'fulfilled') setSchedules(sc.value.schedules || []);

    if (
      pl.status === 'rejected' &&
      String(pl.reason).toLowerCase().includes('api key')
    ) {
      setApiStatus('auth');
    }

    try {
      const au = await netraApi.listAudit(30);
      setAuditEntries(au.entries || []);
    } catch {
      // viewer/runner tokens won't have admin audit access; ignore silently
    }
  }, []);

  useEffect(() => {
    refreshAll();
    return () => {
      streamCleanupRef.current?.();
    };
  }, [refreshAll]);

  // Ctrl+K / Cmd+K Quick Command Palette
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  // Debounced live Neural Router preview in Command Dock
  useEffect(() => {
    const q = prompt.trim();
    if (q.length < 4 || apiStatus !== 'online') {
      setDockPrediction(null);
      return;
    }
    const timer = window.setTimeout(async () => {
      try {
        const pred = await netraApi.predictRouter(q);
        setDockPrediction(pred);
      } catch {
        setDockPrediction(null);
      }
    }, 280);
    return () => window.clearTimeout(timer);
  }, [prompt, apiStatus]);

  async function executeDirective(overridePrompt?: string, overrideMode?: 'task' | 'plan', overrideAgent?: string | null) {
    const value = (overridePrompt ?? prompt).trim();
    if (!value || running) return;
    const runMode = overrideMode ?? mode;
    const target = overrideAgent !== undefined ? overrideAgent : selectedPlugin || (activeAgent === 'core' ? null : activeAgent);

    setRunning(true);
    setNotice('');
    setResultText('');
    setView('workspace');
    triggerImpulse(activeAgent, 'transmit');
    setHistory((items) => [`${runMode.toUpperCase()} · ${value}`, ...items].slice(0, 8));

    if (runMode === 'task' || target) {
      try {
        const res = await netraApi.runTask(value, target);
        setResultText(res.result || JSON.stringify(res, null, 2));
        setNotice(
          res.status === 'pending_approval'
            ? `Approval required (${res.approval_id}) — review in Systems.`
            : `Completed via ${res.agent}.`
        );
        setHistory((items) => [`Completed · ${res.agent}`, ...items].slice(0, 8));
        refreshAll();
      } catch (err) {
        setNotice(err instanceof Error ? err.message : 'Task failed');
      } finally {
        setRunning(false);
        setPrompt('');
      }
      return;
    }

    // Multi-agent plan via async job + live SSE stream
    setPipeline([]);
    try {
      const job = await netraApi.submitJob(value, 'plan');
      streamCleanupRef.current?.();
      streamCleanupRef.current = streamJob(job.job_id, {
        onProgress(ev) {
          if (ev.event === 'plan_step_start' && ev.step && ev.agent) {
            const ag = ev.agent as AgentId;
            if (agents.some((a) => a.id === ag)) {
              triggerImpulse(ag, 'agent');
            }
            setPipeline((prev) => {
              const next = [...prev];
              const idx = next.findIndex((n) => n.step === ev.step);
              const node: PipelineNode = {
                step: ev.step!,
                agent: ev.agent!,
                task: ev.task || '',
                status: 'working',
              };
              if (idx >= 0) next[idx] = node;
              else next.push(node);
              return next.sort((a, b) => a.step - b.step);
            });
          } else if (ev.event === 'plan_step_done' && ev.step) {
            setPipeline((prev) =>
              prev.map((n) =>
                n.step === ev.step
                  ? {
                      ...n,
                      status: ev.status === 'flagged' ? 'flagged' : 'ok',
                      summary: ev.summary,
                    }
                  : n
              )
            );
          }
        },
        onUpdate(updated) {
          if (updated.status === 'completed') {
            setRunning(false);
            const resObj = updated.result as Record<string, unknown> | undefined;
            setResultText(String(resObj?.final_answer || JSON.stringify(resObj, null, 2)));
            setNotice('Plan execution completed.');
            setHistory((items) => [`Plan completed · ${updated.job_id}`, ...items].slice(0, 8));
            refreshAll();
          } else if (updated.status === 'failed' || updated.status === 'cancelled') {
            setRunning(false);
            setNotice(updated.error || `Job ${updated.status}`);
          }
        },
        onError(err) {
          setRunning(false);
          setNotice(err.message);
        },
      });
      setPrompt('');
    } catch (err) {
      setRunning(false);
      setNotice(err instanceof Error ? err.message : 'Failed to start plan job');
    }
  }

  function handleVoiceToggle() {
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: new () => any; webkitSpeechRecognition?: new () => any })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => any }).webkitSpeechRecognition;

    if (!SpeechRec) {
      setNotice('Voice dictation is not supported in this browser.');
      return;
    }
    const rec = new SpeechRec();
    rec.lang = 'en-US';
    rec.interimResults = false;
    setListening(true);
    rec.onresult = (event: any) => {
      const transcript = event?.results?.[0]?.[0]?.transcript || '';
      if (transcript) {
        setPrompt((prev) => (prev ? `${prev} ${transcript}` : transcript));
        triggerImpulse(activeAgent, 'input');
      }
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  }

  const pendingCount = approvals.filter((a) => a.status === 'pending').length;

  return (
    <main
      className="app-shell"
      style={{ '--accent': accent, '--accent-rgb': accentGlow } as React.CSSProperties}
    >
      <NeuralField
        accentRgb={accentGlow}
        impulseKey={impulse.key}
        running={running}
      />
      <SandTransition triggerKey={view} accentRgb={accentGlow} />
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />
      <div className="grain" />

      <header className="topbar">
        <button className="brand" onClick={() => navigate('overview')} aria-label="NETRA home">
          <span className="brand-mark">
            <Eye size={20} strokeWidth={1.6} />
          </span>
          <span className="brand-word">
            NETRA<span className="brand-period">.</span>
            <small>NEURAL INTELLIGENCE</small>
          </span>
        </button>

        <div className="top-center">
          <span className={`live-dot status-${apiStatus}`} /> CORE LINK{' '}
          <span className="top-divider">/</span>{' '}
          <span className="muted">
            {apiStatus === 'online'
              ? 'FASTAPI CONNECTED'
              : apiStatus === 'auth'
                ? 'AUTH REQUIRED'
                : apiStatus === 'checking'
                  ? 'PROBING…'
                  : 'BACKEND OFFLINE'}
          </span>
        </div>

        <div className="top-actions">
          <button
            className="environment-pill compact-pill"
            onClick={() => setPaletteOpen(true)}
            title="Quick Command Palette (Ctrl+K)"
          >
            <Command size={12} /> CTRL+K
          </button>
          <button
            className="icon-button"
            title="API Key & RBAC Settings"
            onClick={() => {
              setSettingsOpen(true);
              triggerImpulse('core', 'settings');
            }}
          >
            <Settings2 size={17} />
          </button>
          <button
            className="avatar"
            aria-label="Approvals & Integrity"
            onClick={() => navigate('systems')}
            title={pendingCount > 0 ? `${pendingCount} pending approvals` : 'Systems & Integrity'}
          >
            {pendingCount > 0 ? pendingCount : 'N'}
          </button>
        </div>
      </header>

      <aside className="rail" aria-label="Main navigation">
        <div className="rail-group">
          {navItems.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              className={`rail-button ${view === id ? 'selected' : ''}`}
              onClick={() => navigate(id)}
              title={label}
              aria-label={label}
            >
              <Icon size={19} />
              <span>{label}</span>
            </button>
          ))}
        </div>
        <div className="rail-bottom">
          <button
            className="rail-button"
            title="System status"
            onClick={() => {
              navigate('systems');
              triggerImpulse('security', 'integrity');
            }}
          >
            <ShieldCheck size={19} />
            <span>Integrity</span>
          </button>
          <div className="rail-version">V.01.0</div>
        </div>
      </aside>

      <section className="main-stage">
        <div className="stage-heading">
          <div>
            <div className="eyebrow">
              <span className="eyebrow-line" /> AUTONOMOUS INTELLIGENCE ENVIRONMENT
            </div>
            <h1>
              {view === 'overview' ? (
                <>
                  See <em>beyond</em><span>.</span>
                </>
              ) : view === 'agents' ? (
                <>
                  The <em>agent</em> field<span>.</span>
                </>
              ) : view === 'workspace' ? (
                <>
                  Enter a <em>directive</em><span>.</span>
                </>
              ) : view === 'memory' ? (
                <>
                  Collective <em>memory</em><span>.</span>
                </>
              ) : view === 'automations' ? (
                <>
                  Autonomous <em>triggers</em><span>.</span>
                </>
              ) : (
                <>
                  System <em>observability</em><span>.</span>
                </>
              )}
            </h1>
            <p className="stage-subtitle">
              {view === 'overview'
                ? 'One intelligence. Multiple perspectives. A wider field of understanding.'
                : 'Explore the systems and capabilities that make NETRA.'}
            </p>
          </div>
          <button
            className="environment-pill"
            onClick={() => {
              refreshAll();
              triggerImpulse(activeAgent, 'environment');
            }}
          >
            <span className="pulse-ring" />{' '}
            {apiStatus === 'online' ? 'ENVIRONMENT ACTIVE' : 'RECONNECT CORE'}{' '}
            <ChevronDown size={13} />
          </button>
        </div>

        {(view === 'overview' || view === 'agents') && (
          <div className="hero-grid">
            <NeuralIris
              accentColor={accent}
              accentRgb={accentGlow}
              impulseColor={impulse.color}
              impulseRgb={impulse.glow}
              impulseKind={impulse.kind}
              impulseKey={impulse.key}
              typingPulse={typingPulse}
              isTyping={isTyping || dockFocused}
              running={running}
              pluginsCount={plugins.length}
              activeName={activeName}
              onScorePulse={() => triggerImpulse(activeAgent, 'agent')}
            />

            <div className="right-column">
              <div className="identity-card">
                <div className="card-index">
                  SYSTEM IDENTITY <span>01—08</span>
                </div>
                <div className="identity-symbol">
                  <Hexagon size={25} />
                  <Eye size={14} />
                </div>
                <h3>
                  नेत्र <span>/ NETRA</span>
                </h3>
                <p>
                  From the Sanskrit word for <em>eye</em> — a symbol of vision, awareness and the ability to perceive what lies beyond the obvious.
                </p>
                <div className="identity-rule" />
                <div className="identity-footer">
                  <span>THINK · RESEARCH · ACT</span>
                  <Sparkles size={15} />
                </div>
              </div>

              <div className="signal-card">
                <div className="card-index">
                  INTELLIGENCE SIGNAL <span>{metrics ? `${metrics.total_runs} RUNS` : 'LIVE'}</span>
                </div>
                <div className="signal-value">
                  08<span> / {String(8 + plugins.length).padStart(2, '0')}</span>
                </div>
                <div className="signal-caption">CORE + ECOSYSTEM AGENTS</div>
                <div className={`signal-bars ${running ? 'is-live' : ''}`}>
                  {Array.from({ length: 28 }, (_, i) => (
                    <i
                      key={i}
                      style={
                        {
                          height: `${12 + ((i * 17 + 9) % 37)}px`,
                          opacity: 0.35 + (i % 5) * 0.12,
                          '--bar-delay': `${i * 55}ms`,
                        } as React.CSSProperties
                      }
                    />
                  ))}
                </div>
                <div className="signal-footer">
                  <span>
                    <i /> {memoryStats ? `${memoryStats.total_chunks} MEM CHUNKS` : 'CORE READY'}
                  </span>
                  <span>{graph ? `${graph.nodes ?? 0} GRAPH NODES` : 'GRAPH READY'}</span>
                </div>
              </div>
            </div>
          </div>
        )}

        {(view === 'overview' || view === 'agents') && (
          <section className="agent-section">
            <div className="section-heading">
              <div>
                <div className="eyebrow">02 / SPECIALIZED PERCEPTION</div>
                <h2>
                  Eight perspectives. <span>One intelligence.</span>
                </h2>
              </div>
              <button className="text-link" onClick={() => navigate('agents')}>
                EXPLORE AGENTS <ArrowUpRight size={14} />
              </button>
            </div>
            <div className="agent-grid">
              {agents.map((agent, index) => (
                <motion.button
                  key={agent.id}
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.28, delay: index * 0.04 }}
                  whileHover={{ y: -3, scale: 1.015 }}
                  whileTap={{ scale: 0.98 }}
                  className={`agent-tile ${activeAgent === agent.id ? 'agent-selected' : ''}`}
                  style={{ '--agent': agent.color, '--agent-rgb': agent.glow } as React.CSSProperties}
                  onClick={() => {
                    const next = activeAgent === agent.id ? 'core' : agent.id;
                    setActiveAgent(next);
                    setSelectedPlugin(null);
                    triggerImpulse(next, 'agent');
                  }}
                >
                  <span className="agent-number">0{index + 1}</span>
                  <span className="agent-orb">
                    <i />
                  </span>
                  <span className="agent-info">
                    <b>{agent.name}</b>
                    <small>{agent.role}</small>
                  </span>
                  <ArrowUpRight className="agent-arrow" size={15} />
                </motion.button>
              ))}
            </div>
          </section>
        )}

        <AnimatePresence mode="wait">
          <motion.div
            key={view}
            className="stage-3d-wrap"
            initial={{ opacity: 0, rotateX: 12, rotateY: -6, scale: 0.94, filter: 'blur(7px)' }}
            animate={{ opacity: 1, rotateX: 0, rotateY: 0, scale: 1, filter: 'blur(0px)' }}
            exit={{ opacity: 0, rotateX: -12, rotateY: 6, scale: 1.04, filter: 'blur(7px)' }}
            transition={{ duration: 0.42, ease: [0.22, 1, 0.36, 1] }}
          >
            {view === 'agents' && (
              <AgentSubdomains
                activeAgent={activeAgent}
                plugins={plugins}
                selectedPlugin={selectedPlugin}
                onSelectPlugin={(name) => {
                  setSelectedPlugin(name);
                  triggerImpulse(activeAgent, 'agent');
                }}
                onPickPrompt={(chip, targetAgent) => {
                  setSelectedPlugin(targetAgent);
                  setPrompt(chip);
                  setMode('task');
                  setView('workspace');
                  triggerImpulse(activeAgent, 'transmit');
                }}
              />
            )}

            {view === 'workspace' && (
              <WorkspacePanel
                prompt={prompt}
                setPrompt={(v) => {
                  setPrompt(v);
                  triggerImpulse(activeAgent, 'input');
                }}
                mode={mode}
                setMode={setMode}
                activeAgent={activeAgent}
                selectedPlugin={selectedPlugin}
                running={running}
                notice={notice}
                history={history}
                templates={templates}
                pipeline={pipeline}
                resultText={resultText}
                files={files}
                onSubmit={() => executeDirective()}
                onRefreshTemplates={refreshAll}
                onRefreshFiles={refreshAll}
                onNotify={setNotice}
              />
            )}

            {view === 'memory' && (
              <MemoryPanel memoryStats={memoryStats} graph={graph} onRefresh={refreshAll} />
            )}

            {view === 'automations' && (
              <AutomationsPanel
                schedules={schedules}
                templates={templates}
                onRefresh={refreshAll}
                onNotify={setNotice}
              />
            )}

            {view === 'systems' && (
              <SystemsPanel
                metrics={metrics}
                approvals={approvals}
                auditEntries={auditEntries}
                onRefresh={refreshAll}
                onNotify={setNotice}
              />
            )}
          </motion.div>
        </AnimatePresence>

        <section className={`command-dock ${isTyping || dockFocused ? 'is-active' : ''}`}>
          <div className="dock-leading">
            <span className="dock-icon">
              <Command size={16} />
            </span>
            <span>
              <b>Direct the intelligence</b>
              <small>
                {dockPrediction?.agent?.agent
                  ? `Neural Router → ${dockPrediction.agent.agent.toUpperCase()} (${dockPrediction.risk?.sensitive ? 'SENSITIVE' : 'SAFE'})`
                  : `Target: ${activeName}`}
              </small>
            </span>
          </div>
          <div className="dock-input">
            <input
              value={prompt}
              onFocus={() => setDockFocused(true)}
              onBlur={() => setDockFocused(false)}
              onChange={(e) => {
                handlePromptChange(e.target.value);
                triggerImpulse(activeAgent, 'input');
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) executeDirective();
              }}
              placeholder="Ask NETRA to think, research, build… (Ctrl+K for palette)"
            />
            <button
              className="dock-send"
              onClick={() => executeDirective()}
              disabled={!prompt.trim() || running}
              aria-label="Send task"
            >
              <ArrowUpRight size={17} />
            </button>
          </div>
          <button
            className={`dock-voice ${listening ? 'is-listening' : ''}`}
            title="Voice dictation"
            onClick={handleVoiceToggle}
          >
            <AudioLines size={17} />
          </button>
        </section>

        <footer className="footer">
          <span>
            NETRA <b>·</b> NEURAL ENGINE FOR THINKING, RESEARCH & AUTONOMY
          </span>
          <span>BUILT TO PERCEIVE WHAT OTHERS OVERLOOK</span>
        </footer>
      </section>

      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        onSaved={refreshAll}
      />

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        plugins={plugins}
        templates={templates}
        onNavigate={navigate}
        onSelectAgent={(id, pluginName) => {
          setActiveAgent(id);
          setSelectedPlugin(pluginName ?? null);
          triggerImpulse(id, 'agent');
        }}
        onRunTemplate={(tpl) => {
          setPrompt(tpl.task);
          setMode(tpl.mode === 'task' ? 'task' : 'plan');
          setView('workspace');
        }}
      />

      <AnimatePresence>
        {notice && view !== 'workspace' && (
          <motion.div
            className="toast"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 12 }}
          >
            <span className="toast-mark">
              <Plus size={14} />
            </span>
            {notice}
            <button
              onClick={() => {
                setNotice('');
                triggerImpulse('core', 'dismiss');
              }}
            >
              <X size={14} />
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </main>
  );
}
