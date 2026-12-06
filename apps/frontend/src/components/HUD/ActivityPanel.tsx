import { useEffect, useState } from 'react';
import {
  Activity,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  Globe,
  Loader2,
  Maximize2,
  Terminal,
  Trash2,
} from 'lucide-react';
import type { NetraAnimState } from '../../engine/ColorController';
import type { NetraEvent } from '../../engine/EventBridge';
import type { PipelineNode, SearchSource } from '../../lib/netra';
import type { ModuleDef } from './ModuleNav';
import { OutputRenderer } from './OutputRenderer';

type TabId = 'output' | 'sources' | 'activity';

type Props = {
  activeModule: ModuleDef;
  animState: NetraAnimState;
  currentOp: string;
  pipeline: PipelineNode[];
  events: NetraEvent[];
  resultText: string;
  searchSources: SearchSource[];
  onClearOutput: () => void;
  onExpandOutput: () => void;
  onOpenInspector: () => void;
};

export function ActivityPanel({
  activeModule,
  animState,
  currentOp,
  pipeline,
  events,
  resultText,
  searchSources,
  onClearOutput,
  onExpandOutput,
  onOpenInspector,
}: Props) {
  const [tab, setTab] = useState<TabId>('activity');
  const [copied, setCopied] = useState(false);

  // Auto-switch to OUTPUT when a response arrives, or ACTIVITY when processing
  useEffect(() => {
    if (resultText) {
      setTab('output');
    }
  }, [resultText]);

  useEffect(() => {
    if (animState === 'processing' || animState === 'analyzing' || animState === 'executing') {
      if (!resultText) setTab('activity');
    }
  }, [animState, resultText]);

  const doneCount = pipeline.filter((p) => p.status === 'ok').length;
  const pct =
    pipeline.length > 0
      ? Math.round((doneCount / pipeline.length) * 100)
      : animState === 'processing' || animState === 'analyzing'
        ? 45
        : 0;

  function copyAnswer() {
    if (!resultText) return;
    navigator.clipboard?.writeText(resultText);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  }

  return (
    <aside className="hud-right-panel hud-fade">
      {/* Header + Inspector */}
      <div className="hud-panel-head">
        <span className="hud-section-label">WORKSPACE FEED</span>
        <button className="hud-inspector-btn" onClick={onOpenInspector} title="Open Full Module Workspace">
          <Maximize2 size={12} /> INSPECTOR
        </button>
      </div>

      {/* Sorted 3-Tab Switcher */}
      <div className="hud-tabs" role="tablist">
        <button
          role="tab"
          aria-selected={tab === 'output'}
          className={`hud-tab ${tab === 'output' ? 'is-active' : ''}`}
          onClick={() => setTab('output')}
        >
          <Terminal size={12} />
          <span>OUTPUT</span>
          {resultText && <i className="tab-dot" />}
        </button>
        <button
          role="tab"
          aria-selected={tab === 'sources'}
          className={`hud-tab ${tab === 'sources' ? 'is-active' : ''}`}
          onClick={() => setTab('sources')}
        >
          <Globe size={12} />
          <span>SOURCES</span>
          {searchSources.length > 0 && <span className="tab-count">{searchSources.length}</span>}
        </button>
        <button
          role="tab"
          aria-selected={tab === 'activity'}
          className={`hud-tab ${tab === 'activity' ? 'is-active' : ''}`}
          onClick={() => setTab('activity')}
        >
          <Activity size={12} />
          <span>ACTIVITY</span>
        </button>
      </div>

      {/* Tab Content */}
      <div className="hud-tab-body">
        {tab === 'output' && (
          <div className="hud-output-pane">
            {resultText && (
              <div className="hud-output-actions">
                <button className="hud-mini-btn" onClick={copyAnswer} title="Copy formatted answer">
                  {copied ? <Check size={11} /> : <Copy size={11} />}
                  <span>{copied ? 'COPIED' : 'COPY'}</span>
                </button>
                <button className="hud-mini-btn" onClick={onExpandOutput} title="Open full clean reader">
                  <Maximize2 size={11} />
                  <span>EXPAND</span>
                </button>
                <button className="hud-mini-btn" onClick={onClearOutput} title="Clear output">
                  <Trash2 size={11} />
                </button>
              </div>
            )}
            <div className="hud-card hud-clean-output">
              <OutputRenderer text={resultText} sources={searchSources} />
            </div>
          </div>
        )}

        {tab === 'sources' && (
          <div className="hud-sources-pane">
            {searchSources.length === 0 ? (
              <div className="hud-card fmt-empty">
                No citations yet. Run a query in <b>SEARCH</b> mode to view web and memory sources here.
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
              {(pipeline.length > 0 || animState === 'processing' || animState === 'analyzing') && (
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
      </div>
    </aside>
  );
}
