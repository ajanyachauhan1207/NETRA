import { CheckCircle2, ExternalLink, Globe, Loader2, Maximize2, Terminal } from 'lucide-react';
import type { NetraAnimState } from '../../engine/ColorController';
import type { NetraEvent } from '../../engine/EventBridge';
import type { PipelineNode, SearchSource } from '../../lib/netra';
import type { ModuleDef } from './ModuleNav';

type Props = {
  activeModule: ModuleDef;
  animState: NetraAnimState;
  currentOp: string;
  pipeline: PipelineNode[];
  events: NetraEvent[];
  resultText: string;
  searchSources: SearchSource[];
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
  onOpenInspector,
}: Props) {
  const doneCount = pipeline.filter((p) => p.status === 'ok').length;
  const pct =
    pipeline.length > 0
      ? Math.round((doneCount / pipeline.length) * 100)
      : animState === 'processing' || animState === 'analyzing'
        ? 45
        : 0;

  return (
    <aside className="hud-right-panel hud-fade">
      <div className="hud-panel-head">
        <span className="hud-section-label">LIVE TELEMETRY</span>
        <button className="hud-inspector-btn" onClick={onOpenInspector} title="Open Full Module Workspace">
          <Maximize2 size={12} /> INSPECTOR
        </button>
      </div>

      {/* Active Module & Operation */}
      <div className="hud-card">
        <div className="hud-kv">
          <span>ACTIVE MODULE</span>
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

      {/* Execution Pipeline Steps */}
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

      {/* AI Output */}
      {resultText && (
        <div className="hud-card hud-output-card">
          <div className="hud-section-label">
            <Terminal size={11} /> AI OUTPUT
          </div>
          <pre>{resultText}</pre>
        </div>
      )}

      {/* Search Engine Citations */}
      {searchSources.length > 0 && (
        <div className="hud-card hud-sources-card">
          <div className="hud-section-label">
            <Globe size={11} /> SEARCH SOURCES ({searchSources.length})
          </div>
          <div className="hud-sources-list">
            {searchSources.slice(0, 6).map((src, i) => (
              <div key={i} className="hud-source-item">
                <div className="hud-source-head">
                  <span className="hud-source-idx">[{i + 1}]</span>
                  {src.url ? (
                    <a href={src.url} target="_blank" rel="noreferrer" className="hud-source-link">
                      <span>{src.title}</span>
                      <ExternalLink size={10} />
                    </a>
                  ) : (
                    <b>{src.title}</b>
                  )}
                </div>
                <small>{src.snippet.slice(0, 120)}</small>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Recent Events */}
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
    </aside>
  );
}
