import { BookOpen, Globe, Layers3, Paperclip, Sparkles, X, Zap } from 'lucide-react';
import type { CommandMode, ModelTier } from './CommandBar';

type Props = {
  open: boolean;
  onClose: () => void;
  onTryExample: (prompt: string, mode: CommandMode, tier?: ModelTier) => void;
};

const EXAMPLES: Array<{ label: string; prompt: string; mode: CommandMode; tier: ModelTier }> = [
  {
    label: 'Web Search',
    prompt: 'Who is Spider-Man and when did he first appear?',
    mode: 'search',
    tier: 'balanced',
  },
  {
    label: 'Write & Run Code',
    prompt: 'Write a Python script in workspace/fib.py to print 15 Fibonacci numbers and run it.',
    mode: 'task',
    tier: 'fast',
  },
  {
    label: 'Multi-Agent Plan',
    prompt: 'Research FastAPI rate limiting, write workspace/rate_limit.py, and run a security review.',
    mode: 'plan',
    tier: 'pro',
  },
];

export function GuideModal({ open, onClose, onTryExample }: Props) {
  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="guide-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <span className="modal-title">
            <BookOpen size={15} /> NETRA QUICK USER GUIDE
          </span>
          <button className="icon-button" onClick={onClose} aria-label="Close guide">
            <X size={16} />
          </button>
        </div>

        <div className="guide-grid">
          <div className="guide-card">
            <div className="guide-card-head">
              <Globe size={14} /> <b>1. Choose How to Run (Command Bar)</b>
            </div>
            <ul>
              <li>
                <b>Web Search:</b> Surfs the live web + Wikipedia + NETRA memory and writes a cited answer (`[1]`, `[2]`).
              </li>
              <li>
                <b>Multi-Step:</b> Splits complex goals across multiple specialist agents with live step tracking.
              </li>
              <li>
                <b>Direct:</b> Sends your prompt straight to the selected module/agent on the left.
              </li>
            </ul>
          </div>

          <div className="guide-card">
            <div className="guide-card-head">
              <Zap size={14} /> <b>2. Choose Your Model Tier</b>
            </div>
            <ul>
              <li>
                <b>Fast (Flash-Lite):</b> Quickest replies for simple questions &amp; scripts.
              </li>
              <li>
                <b>Balanced (Flash):</b> Best everyday speed &amp; reasoning quality.
              </li>
              <li>
                <b>Deep (Gemini Pro):</b> Strongest reasoning for complex code, analysis &amp; plans.
              </li>
            </ul>
          </div>

          <div className="guide-card">
            <div className="guide-card-head">
              <Paperclip size={14} /> <b>3. Attachments, Output &amp; History</b>
            </div>
            <ul>
              <li>
                Click <b>📎</b> (or drag &amp; drop onto the input bar) to upload CSVs, code, images, or PDFs into <code>workspace/</code>.
              </li>
              <li>
                Use the right panel tabs: <b>Output</b> (clean answer), <b>History</b> (past runs), <b>Sources</b> (links), and <b>Activity</b> (live steps).
              </li>
              <li>
                Press <b>Ctrl + K</b> anytime for the quick Command Palette.
              </li>
            </ul>
          </div>

          <div className="guide-card">
            <div className="guide-card-head">
              <Layers3 size={14} /> <b>4. Try an Example Prompt</b>
            </div>
            <div className="guide-examples">
              {EXAMPLES.map((ex) => (
                <button
                  key={ex.label}
                  className="guide-try-btn"
                  onClick={() => {
                    onTryExample(ex.prompt, ex.mode, ex.tier);
                    onClose();
                  }}
                >
                  <Sparkles size={12} />
                  <span>
                    <b>{ex.label}:</b> {ex.prompt}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
