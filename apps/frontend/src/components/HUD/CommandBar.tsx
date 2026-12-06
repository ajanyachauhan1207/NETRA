import { useRef, useState } from 'react';
import { ArrowUpRight, FileText, Globe, Layers, Loader2, Mic, MicOff, Paperclip, Sparkles, Square, X, Zap } from 'lucide-react';
import type { NetraAnimState } from '../../engine/ColorController';
import type { RouterPrediction } from '../../lib/netra';

export type CommandMode = 'search' | 'plan' | 'task';
export type ModelTier = 'fast' | 'balanced' | 'pro';
export type ResponseDepth = 'concise' | 'balanced' | 'detailed';

type Props = {
  prompt: string;
  onChangePrompt: (val: string) => void;
  onFocusChange: (focused: boolean) => void;
  onSubmit: () => void;
  onStop?: () => void;
  animState: NetraAnimState;
  mode: CommandMode;
  onChangeMode: (m: CommandMode) => void;
  tier: ModelTier;
  onChangeTier: (t: ModelTier) => void;
  depth: ResponseDepth;
  onChangeDepth: (d: ResponseDepth) => void;
  listening: boolean;
  voiceAmp: number;
  onToggleVoice: () => void;
  prediction: RouterPrediction | null;
  attachedFiles: string[];
  uploading: boolean;
  onAttachFiles: (files: FileList | null) => void;
  onRemoveAttachment: (path: string) => void;
};

export function CommandBar({
  prompt,
  onChangePrompt,
  onFocusChange,
  onSubmit,
  animState,
  mode,
  onChangeMode,
  tier,
  onChangeTier,
  depth,
  onChangeDepth,
  onStop,
  listening,
  voiceAmp,
  onToggleVoice,
  prediction,
  attachedFiles,
  uploading,
  onAttachFiles,
  onRemoveAttachment,
}: Props) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const busy = animState === 'processing' || animState === 'analyzing' || animState === 'executing';

  return (
    <div className="hud-command-wrap hud-fade">
      {/* Attached File Chips & Router Hint */}
      <div className="hud-command-top-row">
        {attachedFiles.map((f) => (
          <span key={f} className="hud-attach-chip">
            <FileText size={11} />
            <span>{f}</span>
            <button onClick={() => onRemoveAttachment(f)} title="Detach from prompt">
              <X size={10} />
            </button>
          </span>
        ))}
        {prediction?.agent?.agent && mode !== 'search' && (
          <div className="hud-router-hint">
            <Sparkles size={11} />
            <span>
              AUTO-ROUTE → <b>{prediction.agent.agent.toUpperCase()}</b>
            </span>
          </div>
        )}
      </div>

      <div
        className={`hud-command-bar ${busy ? 'is-busy' : ''} ${listening ? 'is-listening' : ''} ${dragOver ? 'is-drag' : ''}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          onAttachFiles(e.dataTransfer.files);
        }}
      >
        <div className="hud-mode-group" role="group" aria-label="Execution Mode">
          <button
            className={`hud-mode-btn ${mode === 'search' ? 'is-selected' : ''}`}
            onClick={() => onChangeMode('search')}
            title="Web Search: surf live web + Wikipedia + memory with cited answers"
          >
            <Globe size={11} />
            <span>Web Search</span>
          </button>
          <button
            className={`hud-mode-btn ${mode === 'plan' ? 'is-selected' : ''}`}
            onClick={() => onChangeMode('plan')}
            title="Multi-Step: coordinate multiple specialist agents in sequence"
          >
            <Layers size={11} />
            <span>Multi-Step</span>
          </button>
          <button
            className={`hud-mode-btn ${mode === 'task' ? 'is-selected' : ''}`}
            onClick={() => onChangeMode('task')}
            title="Direct: send straight to the selected module/agent"
          >
            <Zap size={11} />
            <span>Direct</span>
          </button>
        </div>

        <select
          className="hud-tier-select"
          value={tier}
          onChange={(e) => onChangeTier(e.target.value as ModelTier)}
          title="Choose Gemini Model Tier"
          aria-label="Choose Gemini Model Tier"
        >
          <option value="fast">Fast · Flash-Lite</option>
          <option value="balanced">Balanced · Flash</option>
          <option value="pro">Deep · Gemini Pro</option>
        </select>

        <select
          className="hud-depth-select"
          value={depth}
          onChange={(e) => onChangeDepth(e.target.value as ResponseDepth)}
          title="Response Depth: Concise, Balanced, or Detailed"
          aria-label="Response Depth"
        >
          <option value="concise">Concise</option>
          <option value="balanced">Balanced</option>
          <option value="detailed">Detailed</option>
        </select>

        <input
          value={prompt}
          onFocus={() => onFocusChange(true)}
          onBlur={() => onFocusChange(false)}
          onChange={(e) => onChangePrompt(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) onSubmit();
          }}
          placeholder={
            mode === 'search'
              ? 'Ask anything or surf the web… (drag files here to attach)'
              : 'Describe a task or drop files here to attach… (Ctrl+K)'
          }
        />

        <input
          ref={fileInputRef}
          type="file"
          multiple
          hidden
          onChange={(e) => {
            onAttachFiles(e.target.files);
            e.target.value = '';
          }}
        />
        <button
          className="hud-mic-btn"
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading}
          title="Attach file to workspace (CSV, Python, Image, PDF)"
          aria-label="Attach file"
        >
          {uploading ? <Loader2 size={15} className="spin-icon" /> : <Paperclip size={15} />}
        </button>

        {listening && (
          <div className="hud-voice-viz" aria-label="Voice amplitude">
            {Array.from({ length: 7 }, (_, i) => (
              <i
                key={i}
                style={{
                  height: `${Math.min(22, 5 + voiceAmp * (12 + (i % 3) * 6))}px`,
                }}
              />
            ))}
          </div>
        )}

        <button
          className={`hud-mic-btn ${listening ? 'active' : ''}`}
          onClick={onToggleVoice}
          title={listening ? 'Stop voice input' : 'Voice dictation'}
          aria-label="Voice input"
        >
          {listening ? <MicOff size={15} /> : <Mic size={15} />}
        </button>

        {busy && onStop ? (
          <button
            className="hud-stop-btn"
            onClick={onStop}
            title="Stop generation"
            aria-label="Stop generation"
          >
            <Square size={14} />
          </button>
        ) : (
          <button
            className="hud-submit-btn"
            onClick={onSubmit}
            disabled={!prompt.trim() || busy}
            aria-label="Submit directive"
          >
            {busy ? <Loader2 size={16} className="spin-icon" /> : <ArrowUpRight size={17} />}
          </button>
        )}
      </div>
    </div>
  );
}
