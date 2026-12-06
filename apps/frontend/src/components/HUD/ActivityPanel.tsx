import { useEffect, useMemo, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Activity,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  Download,
  Edit3,
  ExternalLink,
  Folder,
  Globe,
  Loader2,
  Maximize2,
  Minimize2,
  PanelRightClose,
  Pin,
  RefreshCw,
  RotateCcw,
  Search,
  Sparkles,
  Terminal,
  Trash2,
} from 'lucide-react';
import { audioManager } from '../../audio/AudioManager';
import type { NetraAnimState } from '../../engine/ColorController';
import type { NetraEvent } from '../../engine/EventBridge';
import type { PipelineNode, SearchSource } from '../../lib/netra';
import {
  exportCsvFromText,
  exportDocxHtml,
  exportMarkdown,
  exportPdfPrint,
  exportPlainText,
} from '../../utils/exportOutput';
import type { ModuleDef } from './ModuleNav';
import { OutputRenderer, type RefineAction } from './OutputRenderer';

export type HistoryEntry = {
  id: string;
  title?: string;
  project?: string;
  pinned?: boolean;
  prompt: string;
  mode: string;
  tier: string;
  moduleLabel: string;
  answer: string;
  sources: SearchSource[];
  timestamp: string;
};

export type OutputViewMode = 'compact' | 'expanded' | 'full';
type TabId = 'output' | 'history' | 'sources' | 'activity';

type Props = {
  viewMode: OutputViewMode;
  onChangeViewMode: (m: OutputViewMode) => void;
  activeModule: ModuleDef;
  animState: NetraAnimState;
  currentOp: string;
  lastPrompt: string;
  lastMeta: string;
  pipeline: PipelineNode[];
  events: NetraEvent[];
  resultText: string;
  refining: boolean;
  searchSources: SearchSource[];
  history: HistoryEntry[];
  onSelectHistory: (entry: HistoryEntry) => void;
  onRerunHistory: (entry: HistoryEntry) => void;
  onTogglePinHistory: (id: string) => void;
  onRenameHistory: (id: string, title: string) => void;
  onSetProjectHistory: (id: string, project: string) => void;
  onDeleteHistory: (id: string) => void;
  onClearHistory: () => void;
  onClearOutput: () => void;
  onRegenerate: () => void;
  onRefineFull: (action: 'continue' | 'improve' | 'simplify' | 'summarize' | 'translate') => void;
  onRefineSelection: (selectedText: string, action: RefineAction) => void;
  onOpenInspector: () => void;
};

export function ActivityPanel({
  viewMode,
  onChangeViewMode,
  activeModule,
  animState,
  currentOp,
  lastPrompt,
  lastMeta,
  pipeline,
  events,
  resultText,
  refining,
  searchSources,
  history,
  onSelectHistory,
  onRerunHistory,
  onTogglePinHistory,
  onRenameHistory,
  onSetProjectHistory,
  onDeleteHistory,
  onClearHistory,
  onClearOutput,
  onRegenerate,
  onRefineFull,
  onRefineSelection,
  onOpenInspector,
}: Props) {
  const [tab, setTab] = useState<TabId>('output');
  const [copied, setCopied] = useState(false);
  const [exportOpen, setExportOpen] = useState(false);
  const [contextOpen, setContextOpen] = useState(true);

  const [histQuery, setHistQuery] = useState('');
  const [histFilter, setHistFilter] = useState<'all' | 'search' | 'plan' | 'task'>('all');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState('');

  const busy = animState === 'processing' || animState === 'analyzing' || animState === 'executing';

  useEffect(() => {
    if (resultText) {
      setTab('output');
      if (viewMode === 'compact') onChangeViewMode('expanded');
    }
  }, [resultText]);

  const filteredHistory = useMemo(() => {
    const q = histQuery.trim().toLowerCase();
    return [...history]
      .sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)))
      .filter((item) => {
        if (histFilter !== 'all' && item.mode !== histFilter) return false;
        if (!q) return true;
        return (
          (item.title || item.prompt).toLowerCase().includes(q) ||
          (item.project || '').toLowerCase().includes(q) ||
          item.answer.toLowerCase().includes(q)
        );
      });
  }, [history, histQuery, histFilter]);

  const doneCount = pipeline.filter((p) => p.status === 'ok').length;
  const pct =
    pipeline.length > 0
      ? Math.round((doneCount / pipeline.length) * 100)
      : busy
        ? 45
        : 0;

  function copyAnswer() {
    if (!resultText) return;
    navigator.clipboard?.writeText(resultText);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  }

  // MODE A: COMPACT (Unobtrusive floating pill leaving the 3D Eye unobstructed)
  if (viewMode === 'compact') {
    return (
      <aside className="hud-compact-dock hud-fade">
        <button
          className="hud-compact-pill"
          onClick={() => onChangeViewMode('expanded')}
          title="Expand Output & History panel"
        >
          <span className={`state-led led-${animState}`} />
          <div className="hud-compact-text">
            <b>{busy ? 'PROCESSING…' : resultText ? 'OUTPUT READY' : 'RESULTS & HISTORY'}</b>
            <small>{resultText ? (lastPrompt || 'View response').slice(0, 28) : `${history.length} saved`}</small>
          </div>
          <Maximize2 size={13} />
        </button>
        <div className="hud-compact-actions">
          <button
            className="hud-mini-btn"
            onClick={() => onChangeViewMode('full')}
            title="Open Full Workspace"
          >
            FULL
          </button>
          <button className="hud-mini-btn" onClick={onOpenInspector} title="Files, Memory & Admin">
            WORKSPACE
          </button>
        </div>
      </aside>
    );
  }

  // MODE C: FULL WORKSPACE (Dedicated distraction-free reading & export workspace)
  if (viewMode === 'full') {
    return (
      <div className="output-full-backdrop">
        <motion.div
          className="output-full-workspace"
          initial={{ opacity: 0, scale: 0.97 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.22 }}
        >
          {/* Top Toolbar */}
          <div className="full-ws-toolbar">
            <div className="full-ws-title-group">
              <span className={`state-led led-${animState}`} />
              <div>
                <div className="full-ws-title">{lastPrompt || 'NETRA Output Workspace'}</div>
                <div className="full-ws-meta">{lastMeta || activeModule.label}</div>
              </div>
            </div>

            <div className="full-ws-controls">
              <button className="hud-mini-btn" onClick={onRegenerate} disabled={!lastPrompt || busy}>
                <RefreshCw size={12} /> REGENERATE
              </button>
              <button className="hud-mini-btn" onClick={copyAnswer} disabled={!resultText}>
                {copied ? <Check size={12} /> : <Copy size={12} />} {copied ? 'COPIED' : 'COPY'}
              </button>
              <div className="export-dropdown-wrap">
                <button
                  className="hud-mini-btn"
                  onClick={() => setExportOpen((v) => !v)}
                  disabled={!resultText}
                >
                  <Download size={12} /> EXPORT
                </button>
                {exportOpen && (
                  <div className="export-menu" onClick={() => setExportOpen(false)}>
                    <button onClick={() => exportMarkdown(lastPrompt, lastMeta, resultText, searchSources)}>
                      Markdown (.md)
                    </button>
                    <button onClick={() => exportDocxHtml(lastPrompt, lastMeta, resultText, searchSources)}>
                      Word Document (.doc)
                    </button>
                    <button onClick={() => exportCsvFromText(lastPrompt, resultText)}>
                      Table / Data (.csv)
                    </button>
                    <button onClick={() => exportPlainText(lastPrompt, lastMeta, resultText, searchSources)}>
                      Plain Text (.txt)
                    </button>
                    <button onClick={exportPdfPrint}>Print / Save PDF</button>
                  </div>
                )}
              </div>
              <button className="hud-mini-btn" onClick={() => setContextOpen((v) => !v)}>
                {contextOpen ? 'HIDE CONTEXT' : 'SHOW CONTEXT'}
              </button>
              <button className="hud-mini-btn" onClick={() => onChangeViewMode('expanded')} title="Restore panel">
                <Minimize2 size={12} /> PANEL
              </button>
              <button className="hud-mini-btn" onClick={() => onChangeViewMode('compact')} title="Minimize">
                <PanelRightClose size={12} />
              </button>
            </div>
          </div>

          {/* Interactive Refinement Strip */}
          {resultText && (
            <div className="full-ws-refine-strip">
              <span className="hud-section-label">
                <Sparkles size={11} /> {refining ? 'REFINING…' : 'REFINE OUTPUT:'}
              </span>
              {(['continue', 'improve', 'simplify', 'summarize', 'translate'] as const).map((act) => (
                <button
                  key={act}
                  className="hud-mini-btn"
                  disabled={refining}
                  onClick={() => onRefineFull(act)}
                >
                  {act.toUpperCase()}
                </button>
              ))}
              <span className="refine-tip">Tip: highlight any text below for inline Explain / Verify / Bullets</span>
            </div>
          )}

          {/* Main Content + Collapsible Context Panel */}
          <div className={`full-ws-body ${contextOpen ? '' : 'no-context'}`}>
            <div className="full-ws-content">
              <OutputRenderer
                text={resultText}
                sources={searchSources}
                streaming={busy || refining}
                onRefineSelection={onRefineSelection}
              />
            </div>

            {contextOpen && (
              <aside className="full-ws-context">
                <div className="hud-section-label">SOURCES ({searchSources.length})</div>
                <div className="hud-sources-list-clean" style={{ marginTop: 8, marginBottom: 16 }}>
                  {searchSources.length === 0 ? (
                    <div className="fmt-empty">No external citations for this response.</div>
                  ) : (
                    searchSources.map((src, i) => (
                      <div key={i} className="hud-source-card">
                        <div className="hud-source-head">
                          <span className="hud-source-idx">[{i + 1}]</span>
                          {src.url ? (
                            <a href={src.url} target="_blank" rel="noreferrer" className="hud-source-link">
                              <span>{src.title}</span>
                              <ExternalLink size={10} />
                            </a>
                          ) : (
                            <b className="hud-source-title">{src.title}</b>
                          )}
                        </div>
                        <p>{src.snippet}</p>
                      </div>
                    ))
                  )}
                </div>

                <div className="hud-section-label">RECENT HISTORY ({history.length})</div>
                <div className="hud-history-list" style={{ marginTop: 8 }}>
                  {history.slice(0, 6).map((item) => (
                    <button
                      key={item.id}
                      className="hud-history-card hud-history-main"
                      onClick={() => onSelectHistory(item)}
                    >
                      <b>{item.title || item.prompt}</b>
                      <small>{item.mode.toUpperCase()} · {item.tier.toUpperCase()}</small>
                    </button>
                  ))}
                </div>
              </aside>
            )}
          </div>
        </motion.div>
      </div>
    );
  }

  // MODE B: EXPANDED READING PANEL
  return (
    <motion.aside
      className="hud-right-panel hud-fade"
      initial={{ opacity: 0, x: 18 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.22 }}
    >
      <div className="hud-panel-head">
        <span className="hud-section-label">RESULTS &amp; HISTORY</span>
        <div className="hud-head-btns">
          <button className="hud-mini-btn" onClick={() => onChangeViewMode('full')} title="Full Workspace">
            <Maximize2 size={11} /> FULL
          </button>
          <button className="hud-mini-btn" onClick={() => onChangeViewMode('compact')} title="Minimize to compact">
            <Minimize2 size={11} />
          </button>
          <button className="hud-inspector-btn" onClick={onOpenInspector} title="Files, Memory & Admin">
            WORKSPACE
          </button>
        </div>
      </div>

      {/* 4 Clean Sorted Tabs */}
      <div className="hud-tabs hud-tabs-4" role="tablist">
        <button
          role="tab"
          aria-selected={tab === 'output'}
          className={`hud-tab ${tab === 'output' ? 'is-active' : ''}`}
          onClick={() => {
            setTab('output');
            audioManager.play('tab', 0.35);
          }}
        >
          <Terminal size={11} />
          <span>OUTPUT</span>
          {resultText && <i className="tab-dot" />}
        </button>
        <button
          role="tab"
          aria-selected={tab === 'history'}
          className={`hud-tab ${tab === 'history' ? 'is-active' : ''}`}
          onClick={() => {
            setTab('history');
            audioManager.play('tab', 0.35);
          }}
        >
          <Clock size={11} />
          <span>HISTORY</span>
          {history.length > 0 && <span className="tab-count">{history.length}</span>}
        </button>
        <button
          role="tab"
          aria-selected={tab === 'sources'}
          className={`hud-tab ${tab === 'sources' ? 'is-active' : ''}`}
          onClick={() => {
            setTab('sources');
            audioManager.play('tab', 0.35);
          }}
        >
          <Globe size={11} />
          <span>SOURCES</span>
          {searchSources.length > 0 && <span className="tab-count">{searchSources.length}</span>}
        </button>
        <button
          role="tab"
          aria-selected={tab === 'activity'}
          className={`hud-tab ${tab === 'activity' ? 'is-active' : ''}`}
          onClick={() => {
            setTab('activity');
            audioManager.play('tab', 0.35);
          }}
        >
          <Activity size={11} />
          <span>LIVE</span>
        </button>
      </div>

      <div className="hud-tab-body">
        <AnimatePresence mode="wait">
          <motion.div
            key={tab}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.18, ease: 'easeOut' }}
          >
            {tab === 'output' && (
              <div className="hud-output-pane">
                {resultText && (
                  <div className="hud-answer-header">
                    <div className="hud-answer-q" title={lastPrompt}>
                      {lastPrompt || 'NETRA Response'}
                    </div>
                    <div className="hud-answer-meta">
                      <span>{lastMeta}</span>
                      <div className="hud-output-actions">
                        <button className="hud-mini-btn" onClick={copyAnswer} title="Copy answer">
                          {copied ? <Check size={11} /> : <Copy size={11} />}
                        </button>
                        <button className="hud-mini-btn" onClick={onRegenerate} disabled={!lastPrompt || busy} title="Regenerate">
                          <RefreshCw size={11} />
                        </button>
                        <button className="hud-mini-btn" onClick={() => exportMarkdown(lastPrompt, lastMeta, resultText, searchSources)} title="Export Markdown">
                          <Download size={11} />
                        </button>
                        <button className="hud-mini-btn" onClick={onClearOutput} title="Clear">
                          <Trash2 size={11} />
                        </button>
                      </div>
                    </div>
                    <div className="hud-refine-row">
                      {(['improve', 'simplify', 'summarize', 'continue'] as const).map((act) => (
                        <button
                          key={act}
                          className="hud-refine-chip"
                          disabled={refining}
                          onClick={() => onRefineFull(act)}
                        >
                          {act}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                <div className="hud-card hud-clean-output">
                  <OutputRenderer
                    text={resultText}
                    sources={searchSources}
                    streaming={busy || refining}
                    onRefineSelection={onRefineSelection}
                  />
                </div>
              </div>
            )}

            {tab === 'history' && (
              <div className="hud-history-pane">
                <div className="hud-history-controls">
                  <div className="hud-hist-search">
                    <Search size={12} />
                    <input
                      value={histQuery}
                      onChange={(e) => setHistQuery(e.target.value)}
                      placeholder="Search outputs or projects…"
                    />
                  </div>
                  <div className="hud-hist-filters">
                    {(['all', 'search', 'plan', 'task'] as const).map((f) => (
                      <button
                        key={f}
                        className={`hud-refine-chip ${histFilter === f ? 'is-active' : ''}`}
                        onClick={() => setHistFilter(f)}
                      >
                        {f}
                      </button>
                    ))}
                    {history.length > 0 && (
                      <button className="hud-mini-btn" onClick={onClearHistory} style={{ marginLeft: 'auto' }}>
                        <Trash2 size={10} />
                      </button>
                    )}
                  </div>
                </div>

                {filteredHistory.length === 0 ? (
                  <div className="hud-card fmt-empty">No matching saved outputs.</div>
                ) : (
                  <div className="hud-history-list">
                    {filteredHistory.map((item) => (
                      <div key={item.id} className={`hud-history-card ${item.pinned ? 'is-pinned' : ''}`}>
                        {editingId === item.id ? (
                          <div className="hud-hist-rename">
                            <input
                              autoFocus
                              value={editTitle}
                              onChange={(e) => setEditTitle(e.target.value)}
                              onKeyDown={(e) => {
                                if (e.key === 'Enter') {
                                  onRenameHistory(item.id, editTitle);
                                  setEditingId(null);
                                }
                              }}
                            />
                            <button
                              className="hud-mini-btn"
                              onClick={() => {
                                onRenameHistory(item.id, editTitle);
                                setEditingId(null);
                              }}
                            >
                              SAVE
                            </button>
                          </div>
                        ) : (
                          <>
                            <button
                              className="hud-history-main"
                              onClick={() => {
                                onSelectHistory(item);
                                setTab('output');
                              }}
                            >
                              <div className="hud-history-top">
                                <span className="hud-source-tag">{item.mode.toUpperCase()}</span>
                                <span className="hud-history-tier">{item.tier.toUpperCase()}</span>
                                {item.project && (
                                  <span className="hud-proj-tag">
                                    <Folder size={9} /> {item.project}
                                  </span>
                                )}
                                <small>{new Date(item.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</small>
                              </div>
                              <b>{item.title || item.prompt}</b>
                              <p>{item.answer.slice(0, 88)}…</p>
                            </button>
                            <div className="hud-hist-actions">
                              <button
                                className={`hud-mini-btn ${item.pinned ? 'is-active' : ''}`}
                                onClick={() => onTogglePinHistory(item.id)}
                                title="Pin output"
                              >
                                <Pin size={10} />
                              </button>
                              <button
                                className="hud-mini-btn"
                                onClick={() => {
                                  setEditingId(item.id);
                                  setEditTitle(item.title || item.prompt);
                                }}
                                title="Rename"
                              >
                                <Edit3 size={10} />
                              </button>
                              <button
                                className="hud-mini-btn"
                                onClick={() => {
                                  const proj = window.prompt('Assign project name:', item.project || '');
                                  if (proj !== null) onSetProjectHistory(item.id, proj.trim());
                                }}
                                title="Assign project"
                              >
                                <Folder size={10} />
                              </button>
                              <button
                                className="hud-mini-btn"
                                onClick={() => onRerunHistory(item)}
                                title="Re-run"
                              >
                                <RotateCcw size={10} />
                              </button>
                              <button
                                className="hud-mini-btn"
                                onClick={() => onDeleteHistory(item.id)}
                                title="Delete"
                              >
                                <Trash2 size={10} />
                              </button>
                            </div>
                          </>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {tab === 'sources' && (
              <div className="hud-sources-pane">
                {searchSources.length === 0 ? (
                  <div className="hud-card fmt-empty">
                    No citations yet. Run a query in <b>Web Search</b> mode to view linked sources.
                  </div>
                ) : (
                  <div className="hud-sources-list-clean">
                    {searchSources.map((src, i) => (
                      <div key={i} className="hud-source-card">
                        <div className="hud-source-head">
                          <span className="hud-source-idx">[{i + 1}]</span>
                          <span className="hud-source-tag">{src.source.toUpperCase()}</span>
                          {src.url ? (
                            <a href={src.url} target="_blank" rel="noreferrer" className="hud-source-link">
                              <span>{src.title}</span>
                              <ExternalLink size={11} />
                            </a>
                          ) : (
                            <b className="hud-source-title">{src.title}</b>
                          )}
                        </div>
                        <p>{src.snippet}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {tab === 'activity' && (
              <div className="hud-activity-pane">
                <div className="hud-card">
                  <div className="hud-kv">
                    <span>MODULE</span>
                    <b>{activeModule.label.toUpperCase()}</b>
                  </div>
                  <div className="hud-kv">
                    <span>STATUS</span>
                    <b className={`status-text-${animState}`}>{animState.toUpperCase()}</b>
                  </div>
                  <div className="hud-op">{currentOp}</div>
                  {(pipeline.length > 0 || busy) && (
                    <div className="hud-progress-track">
                      <div className="hud-progress-fill" style={{ width: `${Math.max(12, pct)}%` }} />
                    </div>
                  )}
                </div>

                {pipeline.length > 0 && (
                  <div className="hud-card">
                    <div className="hud-section-label">EXECUTION PIPELINE</div>
                    <div className="hud-pipe-list">
                      {pipeline.map((step) => (
                        <div key={`${step.step}-${step.agent}`} className={`hud-pipe-item pipe-${step.status}`}>
                          {step.status === 'working' ? (
                            <Loader2 size={12} className="spin-icon" />
                          ) : (
                            <CheckCircle2 size={12} />
                          )}
                          <span>
                            <b>{step.agent.toUpperCase()}</b> · {step.task}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="hud-card hud-events-card">
                  <div className="hud-section-label">RECENT EVENTS</div>
                  <div className="hud-event-list">
                    {events.slice(0, 6).map((ev, i) => (
                      <div key={`${ev.timestamp}-${i}`} className="hud-event-row">
                        <span className="hud-event-dot" />
                        <span>{ev.message || ev.type}</span>
                        <small>{ev.timestamp.slice(11, 19)}</small>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </motion.div>
        </AnimatePresence>
      </div>
    </motion.aside>
  );
}
