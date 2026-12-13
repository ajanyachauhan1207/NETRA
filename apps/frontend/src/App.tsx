import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import gsap from 'gsap';
import { Eye, X } from 'lucide-react';
import { audioManager } from './audio/AudioManager';
import { sharedAnimationEngine } from './engine/AnimationEngine';
import { type NetraAnimState } from './engine/ColorController';
import { mapEventToState, netraEventBridge, type NetraEvent } from './engine/EventBridge';
import { IRIS_DESIGNS, stateToDesign, type IrisDesignId } from './engine/IrisController';
import { particleFieldController } from './engine/ParticleFieldController';
import { useVoiceAmplitude } from './hooks/useVoiceAmplitude';
import {
  netraApi,
  streamJob,
  streamSearch,
  type ApprovalItem,
  type AuditEntry,
  type GraphSummary,
  type MetricsSummary,
  type PipelineNode,
  type PluginInfo,
  type RouterPrediction,
  type ScheduleItem,
  type SearchSource,
  type WorkflowTemplate,
  type WorkspaceFileItem,
} from './lib/netra';
import { EyeScene } from './components/Eye/EyeScene';
import { ActivityPanel, type HistoryEntry, type OutputViewMode } from './components/HUD/ActivityPanel';
import { CommandBar, type CommandMode, type ModelTier, type ResponseDepth } from './components/HUD/CommandBar';
import { GuideModal } from './components/HUD/GuideModal';
import { ModuleNav, NETRA_MODULES, type ModuleDef } from './components/HUD/ModuleNav';
import { type RefineAction } from './components/HUD/OutputRenderer';
import { TopBar } from './components/HUD/TopBar';
import { AgentSubdomains } from './components/AgentSubdomains';
import { AutomationsPanel } from './components/AutomationsPanel';
import { CommandPalette } from './components/CommandPalette';
import { MemoryPanel } from './components/MemoryPanel';
import { SettingsModal } from './components/SettingsModal';
import { SystemsPanel } from './components/SystemsPanel';
import { WorkspacePanel } from './components/WorkspacePanel';
import { Mithi } from './components/Mithi/Mithi';

export default function App() {
  const rootRef = useRef<HTMLDivElement | null>(null);
  const streamCleanupRef = useRef<(() => void) | null>(null);

  const [animState, setAnimState] = useState<NetraAnimState>('idle');
  const [irisDesign, setIrisDesign] = useState<IrisDesignId>('aether');
  const [neuralEnabled, setNeuralEnabled] = useState(true);
  const [activeModule, setActiveModule] = useState<ModuleDef>(NETRA_MODULES[0]);
  const [selectedPlugin, setSelectedPlugin] = useState<string | null>(null);
  const [currentOp, setCurrentOp] = useState('Awaiting directive · Perception Core nominal');
  const [events, setEvents] = useState<NetraEvent[]>([]);
  const [asleep, setAsleep] = useState(false);

  const [prompt, setPrompt] = useState('');
  const [mode, setMode] = useState<CommandMode>('search');
  const [tier, setTier] = useState<ModelTier>('balanced');
  const [depth, setDepth] = useState<ResponseDepth>('balanced');
  const [outputViewMode, setOutputViewMode] = useState<OutputViewMode>('compact');
  const [refining, setRefining] = useState(false);
  const [searchSources, setSearchSources] = useState<SearchSource[]>([]);
  const [apiStatus, setApiStatus] = useState<'checking' | 'online' | 'auth' | 'offline'>('checking');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);
  const [notice, setNotice] = useState('');
  const [attachedFiles, setAttachedFiles] = useState<string[]>([]);
  const [uploading, setUploading] = useState(false);
  const [lastPrompt, setLastPrompt] = useState('');
  const [lastMeta, setLastMeta] = useState('');
  const [history, setHistory] = useState<HistoryEntry[]>(() => {
    try {
      const raw = window.localStorage.getItem('netra_history_v1');
      return raw ? (JSON.parse(raw) as HistoryEntry[]) : [];
    } catch {
      return [];
    }
  });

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

  const { listening, amplitude: voiceAmp, start: toggleVoice } = useVoiceAmplitude((transcript) => {
    setPrompt((prev) => (prev ? `${prev} ${transcript}` : transcript));
  });

  // Subscribe AnimationEngine & HUD to EventBridge
  useEffect(() => {
    const unsub = netraEventBridge.subscribe((ev) => {
      setEvents((prev) => [ev, ...prev].slice(0, 20));
      const mapped = mapEventToState(ev.type);
      if (mapped) {
        setAnimState(mapped);
        setIrisDesign(stateToDesign(mapped));
        sharedAnimationEngine.setState(mapped, ev.irisColor);
        if (mapped === 'success') {
          particleFieldController.emitPulseWorld(0, 0, 'sync', 1.25);
          audioManager.play('complete', 0);
          audioManager.setAmbientProfile('active');
        } else if (mapped === 'error') {
          particleFieldController.emitPulseWorld(0, 0, 'error', 1.0);
          audioManager.play('error', 0);
          audioManager.setAmbientProfile('active');
        } else if (mapped === 'processing' || mapped === 'executing') {
          audioManager.play('processing', 0);
          audioManager.setAmbientProfile('processing');
        } else if (mapped === 'analyzing') {
          audioManager.play('analyzing', 0);
          audioManager.setAmbientProfile('analyzing');
        } else if (mapped === 'offline') {
          audioManager.setAmbientProfile('offline');
        } else {
          audioManager.setAmbientProfile('idle');
        }
      } else if (ev.type === 'IMPULSE_SURGE') {
        sharedAnimationEngine.triggerWave(ev.intensity ?? 1.0, 1);
      }
      if (ev.message) setCurrentOp(ev.message);
    });
    return unsub;
  }, []);

  // GSAP Cinematic Startup Sequence
  useEffect(() => {
    const ctx = gsap.context(() => {
      gsap.set('.hud-fade', { opacity: 0, y: 12 });
      const tl = gsap.timeline();
      tl.to(sharedAnimationEngine, {
        startupProgress: 1,
        duration: 1.5,
        ease: 'power3.out',
      }).to(
        '.hud-fade',
        {
          opacity: 1,
          y: 0,
          duration: 0.75,
          stagger: 0.08,
          ease: 'power2.out',
        },
        '-=0.55'
      );
    }, rootRef);
    return () => ctx.revert();
  }, []);

  // Reflect voice listening state in the 3D Eye and duck ambient audio
  useEffect(() => {
    audioManager.setVoiceDucked(listening);
    if (listening) {
      netraEventBridge.emit({
        type: 'AI_LISTENING',
        module: activeModule.id,
        message: 'Listening to microphone input…',
      });
    } else if (animState === 'listening') {
      netraEventBridge.emit({
        type: 'AI_IDLE',
        module: activeModule.id,
        message: 'Voice input captured · Standing by',
      });
    }
  }, [listening, activeModule.id, animState]);

  const refreshAll = useCallback(async () => {
    try {
      await netraApi.getHealth();
      setApiStatus('online');
    } catch {
      setApiStatus('offline');
      netraEventBridge.emit({
        type: 'AI_OFFLINE',
        message: 'Backend offline — 3D Perception Core in standby',
      });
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

    if (pl.status === 'rejected' && String(pl.reason).toLowerCase().includes('api key')) {
      setApiStatus('auth');
    }

    try {
      const au = await netraApi.listAudit(30);
      setAuditEntries(au.entries || []);
    } catch {
      // non-admin tokens omit audit log
    }
  }, []);

  useEffect(() => {
    refreshAll();
    return () => streamCleanupRef.current?.();
  }, [refreshAll]);

  // Ctrl+K Quick Palette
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

  // Debounced Neural Router preview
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

  function handleSelectModule(mod: ModuleDef) {
    setActiveModule(mod);
    setSelectedPlugin(null);
    netraEventBridge.emit({
      type: 'IMPULSE_SURGE',
      module: mod.id,
      irisColor: mod.color,
      intensity: 1.15,
      message: `Switched to ${mod.label}`,
    });
    sharedAnimationEngine.iris.setDesign(irisDesign, mod.color);
    // Visual signal travels inward from sidebar -> central iris
    sharedAnimationEngine.triggerWave(1.2, -1);
    particleFieldController.emitPulseWorld(-2.4, 0.0, 'attract', 1.1);
    particleFieldController.emitPulseWorld(-2.2, 0.0, 'stream', 1.0);
    audioManager.play('nav', -0.35);
    audioManager.play('model', 0);
    if (mod.id === 'memory' || mod.id === 'automation' || mod.id === 'system') {
      setInspectorOpen(true);
    }
  }

  function saveHistoryList(next: HistoryEntry[]) {
    setHistory(next);
    try {
      window.localStorage.setItem('netra_history_v1', JSON.stringify(next));
    } catch {
      // ignore storage quota
    }
  }

  function pushHistory(entry: Omit<HistoryEntry, 'id' | 'timestamp'>) {
    const full: HistoryEntry = {
      ...entry,
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      timestamp: new Date().toISOString(),
    };
    saveHistoryList([full, ...history].slice(0, 40));
  }

  function handleStopGeneration() {
    streamCleanupRef.current?.();
    streamCleanupRef.current = null;
    netraEventBridge.emit({ type: 'AI_IDLE', message: 'Generation stopped by user' });
  }

  async function handleRefineFull(action: 'continue' | 'improve' | 'simplify' | 'summarize' | 'translate') {
    if (!resultText.trim() || refining) return;
    setRefining(true);
    try {
      const res = await netraApi.refineOutput(resultText, action, '', tier);
      if (action === 'continue') {
        setResultText((prev) => `${prev}\n\n${res.result}`);
      } else {
        setResultText(res.result);
      }
      setNotice(`Applied "${action}" refinement.`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Refinement failed');
    } finally {
      setRefining(false);
    }
  }

  async function handleRefineSelection(selectedText: string, action: RefineAction) {
    if (!selectedText.trim() || refining) return;
    setRefining(true);
    try {
      const res = await netraApi.refineOutput(selectedText, action, '', tier);
      setResultText((prev) => `${prev}\n\n---\n\n### ${action.toUpperCase()} (Selected Excerpt)\n\n${res.result}`);
      setNotice(`Generated "${action}" for selected text.`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Selection refinement failed');
    } finally {
      setRefining(false);
    }
  }

  async function handleAttachFiles(fileList: FileList | null) {
    if (!fileList || fileList.length === 0) return;
    setUploading(true);
    for (const file of Array.from(fileList)) {
      try {
        const buf = await file.arrayBuffer();
        const bytes = new Uint8Array(buf);
        let binary = '';
        for (let i = 0; i < bytes.length; i++) binary += String.fromCharCode(bytes[i]);
        const res = await netraApi.uploadWorkspaceFile(file.name, window.btoa(binary));
        setAttachedFiles((prev) => (prev.includes(res.path) ? prev : [...prev, res.path]));
        audioManager.play('attach', 0);
        setNotice(`Attached ${res.path} (${file.size} bytes)`);
      } catch (err) {
        setNotice(err instanceof Error ? err.message : `Upload failed for ${file.name}`);
      }
    }
    setUploading(false);
    refreshAll();
  }

  async function executeDirective(
    overridePrompt?: string,
    overrideMode?: CommandMode,
    overrideTier?: ModelTier
  ) {
    const rawValue = (overridePrompt ?? prompt).trim();
    if (!rawValue) return;
    const runMode = overrideMode ?? mode;
    const runTier = overrideTier ?? tier;
    const target = selectedPlugin || activeModule.agent;
    const value =
      attachedFiles.length > 0 && runMode !== 'search'
        ? `${rawValue}\n\n[Attached workspace files: ${attachedFiles.map((f) => `workspace/${f}`).join(', ')}]`
        : rawValue;

    setResultText('');
    setSearchSources([]);
    setLastPrompt(rawValue);
    setLastMeta(`${runMode.toUpperCase()} · ${runTier.toUpperCase()} · ${activeModule.label}`);
    setNotice('');
    audioManager.play('submit', 0);

    if (runMode === 'search') {
      sharedAnimationEngine.triggerWave(1.3, -1); // Inward impulse from command bar -> pupil
      particleFieldController.emitPulseWorld(0, -1.75, 'stream', 1.25);
      netraEventBridge.emit({
        type: 'AI_ANALYZING',
        module: activeModule.id,
        intensity: 1.25,
        message: `Searching web & memory: "${rawValue.slice(0, 44)}${rawValue.length > 44 ? '…' : ''}"`,
      });
      streamCleanupRef.current?.();
      let accText = '';
      let srcsRef: SearchSource[] = [];
      let completed = false;
      let rafId = 0;
      const flushText = () => {
        rafId = 0;
        setResultText(accText);
      };
      streamCleanupRef.current = streamSearch(rawValue, runTier, depth, {
        onSources: (srcs) => {
          srcsRef = srcs;
          setSearchSources(srcs);
        },
        onChunk: (delta) => {
          accText += delta;
          if (!rafId) {
            rafId = window.requestAnimationFrame(flushText);
          }
        },
        onDone: () => {
          if (completed) return;
          completed = true;
          if (rafId) {
            window.cancelAnimationFrame(rafId);
            rafId = 0;
          }
          streamCleanupRef.current = null;
          const finalAns = accText || 'No results returned.';
          setResultText(finalAns);
          pushHistory({
            prompt: rawValue,
            mode: 'search',
            tier: runTier,
            moduleLabel: activeModule.label,
            answer: finalAns,
            sources: srcsRef,
          });
          netraEventBridge.emit({
            type: 'AI_SUCCESS',
            module: activeModule.id,
            message: `Search complete · ${srcsRef.length} sources cited (${runTier})`,
          });
          setPrompt('');
          window.setTimeout(() => {
            netraEventBridge.emit({ type: 'AI_IDLE', message: 'Standing by' });
          }, 2800);
        },
        onError: (err) => {
          streamCleanupRef.current = null;
          const msg = err.message || 'Search failed';
          setNotice(msg);
          netraEventBridge.emit({ type: 'AI_ERROR', module: activeModule.id, message: msg });
        },
      });
      return;
    }

    sharedAnimationEngine.triggerWave(1.3, -1); // Inward impulse from command bar -> pupil
    particleFieldController.emitPulseWorld(0, -1.75, 'stream', 1.25);
    netraEventBridge.emit({
      type: 'AI_PROCESSING',
      module: activeModule.id,
      intensity: 1.2,
      message: `Processing (${runTier}): "${rawValue.slice(0, 48)}${rawValue.length > 48 ? '…' : ''}"`,
    });

    if (runMode === 'task' || target) {
      try {
        const res = await netraApi.runTask(value, target, runTier, depth);
        const ans = res.result || JSON.stringify(res, null, 2);
        setResultText(ans);
        pushHistory({
          prompt: rawValue,
          mode: 'task',
          tier: runTier,
          moduleLabel: res.agent || activeModule.label,
          answer: ans,
          sources: [],
        });
        netraEventBridge.emit({
          type: 'AI_SUCCESS',
          module: activeModule.id,
          message:
            res.status === 'pending_approval'
              ? `Approval required (${res.approval_id})`
              : `Completed via ${res.agent}`,
        });
        setPrompt('');
        setAttachedFiles([]);
        refreshAll();
        window.setTimeout(() => {
          netraEventBridge.emit({ type: 'AI_IDLE', message: 'Standing by' });
        }, 2600);
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Execution failed';
        setNotice(msg);
        netraEventBridge.emit({ type: 'AI_ERROR', module: activeModule.id, message: msg });
      }
      return;
    }

    // Multi-agent plan via SSE stream
    setPipeline([]);
    try {
      const job = await netraApi.submitJob(value, 'plan');
      streamCleanupRef.current?.();
      streamCleanupRef.current = streamJob(job.job_id, {
        onProgress(ev) {
          if (ev.event === 'plan_step_start' && ev.step && ev.agent) {
            netraEventBridge.emit({
              type: ev.agent === 'data' || ev.agent === 'research' ? 'AI_ANALYZING' : 'AI_EXECUTING',
              module: ev.agent,
              intensity: 1.3,
              message: `Step ${ev.step}: ${ev.agent.toUpperCase()} — ${ev.task || ''}`,
            });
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
                  ? { ...n, status: ev.status === 'flagged' ? 'flagged' : 'ok', summary: ev.summary }
                  : n
              )
            );
          }
        },
        onUpdate(updated) {
          if (updated.status === 'completed') {
            const resObj = updated.result as Record<string, unknown> | undefined;
            const ans = String(resObj?.final_answer || JSON.stringify(resObj, null, 2));
            setResultText(ans);
            pushHistory({
              prompt: rawValue,
              mode: 'plan',
              tier: runTier,
              moduleLabel: 'Multi-Step Plan',
              answer: ans,
              sources: [],
            });
            setAttachedFiles([]);
            netraEventBridge.emit({
              type: 'AI_SUCCESS',
              module: activeModule.id,
              message: `Plan ${updated.job_id} completed`,
            });
            refreshAll();
            window.setTimeout(() => {
              netraEventBridge.emit({ type: 'AI_IDLE', message: 'Standing by' });
            }, 3000);
          } else if (updated.status === 'failed' || updated.status === 'cancelled') {
            const msg = updated.error || `Job ${updated.status}`;
            setNotice(msg);
            netraEventBridge.emit({ type: 'AI_ERROR', message: msg });
          }
        },
        onError(err) {
          setNotice(err.message);
          netraEventBridge.emit({ type: 'AI_ERROR', message: err.message });
        },
      });
      setPrompt('');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to submit plan';
      setNotice(msg);
      netraEventBridge.emit({ type: 'AI_ERROR', message: msg });
    }
  }

  function handleShutdown() {
    gsap.to('.hud-fade', { opacity: 0, y: 10, duration: 0.45, ease: 'power2.in' });
    gsap.to(sharedAnimationEngine, {
      closingProgress: 1,
      duration: 0.9,
      ease: 'power3.inOut',
      onComplete: () => setAsleep(true),
    });
  }

  function handleWake() {
    setAsleep(false);
    gsap.to(sharedAnimationEngine, { closingProgress: 0, duration: 1.0, ease: 'power3.out' });
    gsap.to('.hud-fade', { opacity: 1, y: 0, duration: 0.65, stagger: 0.06, ease: 'power2.out' });
  }

  const pendingApprovals = useMemo(() => approvals.filter((a) => a.status === 'pending').length, [approvals]);

  return (
    <div
      ref={rootRef}
      className="netra-viewport"
      onPointerMove={(e) => {
        const hx = ((e.clientX / window.innerWidth) - 0.5) * 10;
        const hy = ((e.clientY / window.innerHeight) - 0.5) * 8;
        rootRef.current?.style.setProperty('--hx', `${hx.toFixed(2)}px`);
        rootRef.current?.style.setProperty('--hy', `${hy.toFixed(2)}px`);
      }}
    >
      {/* Full-Screen Dominant 3D Eye Scene */}
      <EyeScene
        onClickEye={() =>
          netraEventBridge.emit({
            type: 'IMPULSE_SURGE',
            intensity: 1.3,
            message: 'Manual neural pulse triggered',
          })
        }
      />

      {/* Holographic Command Centre HUD Overlay */}
      <div className="hud-overlay">
        <TopBar
          apiStatus={apiStatus}
          animState={animState}
          pendingApprovals={pendingApprovals}
          onOpenGuide={() => setGuideOpen(true)}
          onOpenSettings={() => setSettingsOpen(true)}
          onOpenSystem={() => {
            setActiveModule(NETRA_MODULES.find((m) => m.id === 'system')!);
            setInspectorOpen(true);
          }}
          onShutdown={handleShutdown}
        />

        <div className="hud-middle">
          <ModuleNav activeModule={activeModule.id} onSelectModule={handleSelectModule} />

          <div className="hud-center-spacer" />

          <ActivityPanel
            viewMode={outputViewMode}
            onChangeViewMode={(m) => {
              setOutputViewMode(m);
              audioManager.play('workspace', 0.3);
            }}
            activeModule={activeModule}
            animState={animState}
            currentOp={currentOp}
            lastPrompt={lastPrompt}
            lastMeta={lastMeta}
            pipeline={pipeline}
            events={events}
            resultText={resultText}
            refining={refining}
            searchSources={searchSources}
            history={history}
            onSelectHistory={(item) => {
              setResultText(item.answer);
              setSearchSources(item.sources);
              setLastPrompt(item.prompt);
              setLastMeta(`${item.mode.toUpperCase()} · ${item.tier.toUpperCase()} · ${item.moduleLabel}`);
            }}
            onRerunHistory={(item) => {
              executeDirective(item.prompt, item.mode as CommandMode, item.tier as ModelTier);
            }}
            onTogglePinHistory={(id) =>
              saveHistoryList(history.map((h) => (h.id === id ? { ...h, pinned: !h.pinned } : h)))
            }
            onRenameHistory={(id, title) =>
              saveHistoryList(history.map((h) => (h.id === id ? { ...h, title: title.trim() || h.prompt } : h)))
            }
            onSetProjectHistory={(id, project) =>
              saveHistoryList(history.map((h) => (h.id === id ? { ...h, project } : h)))
            }
            onDeleteHistory={(id) => saveHistoryList(history.filter((h) => h.id !== id))}
            onClearHistory={() => {
              saveHistoryList([]);
            }}
            onClearOutput={() => {
              setResultText('');
              setSearchSources([]);
            }}
            onRegenerate={() => {
              if (lastPrompt) executeDirective(lastPrompt, mode, tier);
            }}
            onRefineFull={handleRefineFull}
            onRefineSelection={handleRefineSelection}
            onOpenInspector={() => setInspectorOpen(true)}
          />
        </div>

        <div className="hud-bottom-stack">
          {/* Iris Design Palette Switcher (6 variations on the same 3D Eye) */}
          <div className="iris-palette-bar hud-fade" aria-label="Iris Design Palette">
            {(Object.values(IRIS_DESIGNS)).map((spec) => {
              const active = irisDesign === spec.id;
              return (
                <button
                  key={spec.id}
                  className={`iris-palette-pill ${active ? 'is-active' : ''}`}
                  style={{ '--pill-color': spec.primary } as React.CSSProperties}
                  onClick={() => {
                    setIrisDesign(spec.id);
                    sharedAnimationEngine.setIrisDesign(spec.id);
                    audioManager.play('model', 0);
                    netraEventBridge.emit({
                      type: 'IMPULSE_SURGE',
                      irisColor: spec.primary,
                      intensity: 1.25,
                      message: `Iris Design → ${spec.name} (${spec.stateLabel})`,
                    });
                  }}
                  title={`${spec.name}: ${spec.tagline}`}
                >
                  <i />
                  <span>{spec.name}</span>
                  <small className="pill-sub">{spec.stateLabel.split('/')[0].trim()}</small>
                </button>
              );
            })}
            <button
              className={`iris-palette-pill ${neuralEnabled ? 'is-active' : ''}`}
              style={{ '--pill-color': '#38bdf8' } as React.CSSProperties}
              onClick={() => {
                const next = !neuralEnabled;
                setNeuralEnabled(next);
                sharedAnimationEngine.iris.neuralEnabled = next;
              }}
              title="Toggle embedded neural network layer (photorealistic iris remains)"
            >
              <span>NEURAL: {neuralEnabled ? 'ON' : 'OFF'}</span>
            </button>
          </div>

          <CommandBar
            prompt={prompt}
            onChangePrompt={(v) => {
              setPrompt(v);
              sharedAnimationEngine.targetGaze.x = 0;
              sharedAnimationEngine.targetGaze.y = -0.35;
              sharedAnimationEngine.triggerWave(0.45, 1);
            }}
            onFocusChange={(focused) => {
              sharedAnimationEngine.targetGaze.y = focused ? -0.35 : 0;
            }}
            onSubmit={() => executeDirective()}
            onStop={handleStopGeneration}
            animState={animState}
            mode={mode}
            onChangeMode={setMode}
            tier={tier}
            onChangeTier={setTier}
            depth={depth}
            onChangeDepth={setDepth}
            listening={listening}
            voiceAmp={voiceAmp}
            onToggleVoice={async () => {
              const ok = await toggleVoice();
              if (!ok && !listening) {
                setNotice('Microphone unavailable or permission denied.');
              }
            }}
            prediction={dockPrediction}
            attachedFiles={attachedFiles}
            uploading={uploading}
            onAttachFiles={handleAttachFiles}
            onRemoveAttachment={(path) => setAttachedFiles((prev) => prev.filter((p) => p !== path))}
          />
        </div>
      </div>

      {/* Wake Overlay when collapsed into pupil */}
      {asleep && (
        <div className="sleep-overlay">
          <button className="hud-wake-btn" onClick={handleWake}>
            <Eye size={16} /> WAKE NETRA
          </button>
        </div>
      )}

      {/* Contextual Full Module Inspector Drawer */}
      {inspectorOpen && (
        <div className="modal-backdrop" onClick={() => setInspectorOpen(false)}>
          <div className="inspector-drawer" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <span className="modal-title">{activeModule.label.toUpperCase()} · MODULE INSPECTOR</span>
              <button className="icon-button" onClick={() => setInspectorOpen(false)}>
                <X size={16} />
              </button>
            </div>
            <div className="inspector-body">
              {activeModule.id === 'memory' || activeModule.id === 'knowledge' ? (
                <MemoryPanel memoryStats={memoryStats} graph={graph} onRefresh={refreshAll} />
              ) : activeModule.id === 'automation' ? (
                <AutomationsPanel
                  schedules={schedules}
                  templates={templates}
                  onRefresh={refreshAll}
                  onNotify={setNotice}
                />
              ) : activeModule.id === 'system' ? (
                <SystemsPanel
                  metrics={metrics}
                  approvals={approvals}
                  auditEntries={auditEntries}
                  onRefresh={refreshAll}
                  onNotify={setNotice}
                />
              ) : (
                <>
                  <AgentSubdomains
                    activeAgent={(activeModule.agent as any) || 'core'}
                    plugins={plugins}
                    selectedPlugin={selectedPlugin}
                    onSelectPlugin={setSelectedPlugin}
                    onPickPrompt={(chip, targetAgent) => {
                      setSelectedPlugin(targetAgent);
                      setPrompt(chip);
                      setMode('task');
                      setInspectorOpen(false);
                    }}
                  />
                  <WorkspacePanel
                    prompt={prompt}
                    setPrompt={setPrompt}
                    mode={mode === 'task' ? 'task' : 'plan'}
                    setMode={(m) => setMode(m)}
                    activeAgent={(activeModule.agent as any) || 'core'}
                    selectedPlugin={selectedPlugin}
                    running={animState === 'processing' || animState === 'analyzing'}
                    notice={notice}
                    history={events.map((e) => e.message || e.type)}
                    templates={templates}
                    pipeline={pipeline}
                    resultText={resultText}
                    files={files}
                    onSubmit={() => {
                      setInspectorOpen(false);
                      executeDirective();
                    }}
                    onRefreshTemplates={refreshAll}
                    onRefreshFiles={refreshAll}
                    onNotify={setNotice}
                  />
                </>
              )}
            </div>
          </div>
        </div>
      )}

      <SettingsModal open={settingsOpen} onClose={() => setSettingsOpen(false)} onSaved={refreshAll} />

      <GuideModal
        open={guideOpen}
        onClose={() => setGuideOpen(false)}
        onTryExample={(exPrompt, exMode, exTier) => {
          setPrompt(exPrompt);
          setMode(exMode);
          if (exTier) setTier(exTier);
        }}
      />

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        plugins={plugins}
        templates={templates}
        onNavigate={(v) => {
          const map: Record<string, ModuleDef['id']> = {
            overview: 'chat',
            agents: 'knowledge',
            workspace: 'code',
            memory: 'memory',
            automations: 'automation',
            systems: 'system',
          };
          const mod = NETRA_MODULES.find((m) => m.id === map[v]) || NETRA_MODULES[0];
          handleSelectModule(mod);
        }}
        onSelectAgent={(_id, pluginName) => {
          setSelectedPlugin(pluginName ?? null);
          setInspectorOpen(true);
        }}
        onRunTemplate={(tpl) => {
          setPrompt(tpl.task);
          setMode(tpl.mode === 'task' ? 'task' : 'plan');
          executeDirective(tpl.task, tpl.mode === 'task' ? 'task' : 'plan');
        }}
      />

      {notice && (
        <div className="toast">
          <span>{notice}</span>
          <button onClick={() => setNotice('')}>
            <X size={14} />
          </button>
        </div>
      )}

      <Mithi />
    </div>
  );
}
