import { ArrowUpRight, Loader2, Mic, MicOff, Sparkles } from 'lucide-react';
import type { NetraAnimState } from '../../engine/ColorController';
import type { RouterPrediction } from '../../lib/netra';

type Props = {
  prompt: string;
  onChangePrompt: (val: string) => void;
  onFocusChange: (focused: boolean) => void;
  onSubmit: () => void;
  animState: NetraAnimState;
  mode: 'plan' | 'task';
  onToggleMode: () => void;
  listening: boolean;
  voiceAmp: number;
  onToggleVoice: () => void;
  prediction: RouterPrediction | null;
};

export function CommandBar({
  prompt,
  onChangePrompt,
  onFocusChange,
  onSubmit,
  animState,
  mode,
  onToggleMode,
  listening,
  voiceAmp,
  onToggleVoice,
  prediction,
}: Props) {
  const busy = animState === 'processing' || animState === 'analyzing' || animState === 'executing';

  return (
    <div className="hud-command-wrap hud-fade">
      {prediction?.agent?.agent && (
        <div className="hud-router-hint">
          <Sparkles size={11} />
          <span>
            NEURAL ROUTER → <b>{prediction.agent.agent.toUpperCase()}</b> ·{' '}
            {prediction.risk?.sensitive ? 'APPROVAL GUARD' : 'SAFE'}
          </span>
        </div>
      )}

      <div className={`hud-command-bar ${busy ? 'is-busy' : ''} ${listening ? 'is-listening' : ''}`}>
        <button className="hud-mode-btn" onClick={onToggleMode} title="Switch Plan / Direct Task">
          {mode === 'plan' ? 'PLAN' : 'TASK'}
        </button>

        <input
          value={prompt}
          onFocus={() => onFocusChange(true)}
          onBlur={() => onFocusChange(false)}
          onChange={(e) => onChangePrompt(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) onSubmit();
          }}
          placeholder="Direct NETRA — ask, analyze, code, or automate… (Ctrl+K for palette)"
        />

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
          title={listening ? 'Stop voice input' : 'Activate voice input'}
        >
          {listening ? <MicOff size={16} /> : <Mic size={16} />}
        </button>

        <button
          className="hud-submit-btn"
          onClick={onSubmit}
          disabled={!prompt.trim() || busy}
          aria-label="Submit directive"
        >
          {busy ? <Loader2 size={16} className="spin-icon" /> : <ArrowUpRight size={17} />}
        </button>
      </div>
    </div>
  );
}
