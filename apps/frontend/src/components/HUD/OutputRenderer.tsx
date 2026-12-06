import { useRef, useState } from 'react';
import { Check, Copy, Download, Sparkles } from 'lucide-react';
import type { SearchSource } from '../../lib/netra';

export type RefineAction =
  | 'explain'
  | 'rewrite'
  | 'expand'
  | 'simplify'
  | 'verify'
  | 'bullets';

type Props = {
  text: string;
  sources?: SearchSource[];
  streaming?: boolean;
  onRefineSelection?: (selectedText: string, action: RefineAction) => void;
};

const EXT_MAP: Record<string, string> = {
  python: 'py',
  py: 'py',
  typescript: 'ts',
  ts: 'ts',
  javascript: 'js',
  js: 'js',
  json: 'json',
  sql: 'sql',
  bash: 'sh',
  sh: 'sh',
  html: 'html',
  css: 'css',
};

function renderInline(line: string, sources: SearchSource[] = []) {
  const parts = line.split(/(`[^`]+`|\$[^$\n]+\$|\[\d+\])/g);
  return parts.map((part, idx) => {
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code key={idx} className="fmt-inline-code">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith('$') && part.endsWith('$') && part.length > 2) {
      return (
        <span key={idx} className="fmt-math-inline">
          {part.slice(1, -1)}
        </span>
      );
    }
    const citeMatch = part.match(/^\[(\d+)\]$/);
    if (citeMatch) {
      const n = Number(citeMatch[1]);
      const src = sources[n - 1];
      if (src?.url) {
        return (
          <a
            key={idx}
            href={src.url}
            target="_blank"
            rel="noreferrer"
            className="fmt-cite"
            title={`${src.title} — ${src.url}`}
          >
            [{n}]
          </a>
        );
      }
      return (
        <span key={idx} className="fmt-cite">
          [{n}]
        </span>
      );
    }
    const boldParts = part.split(/(\*\*[^*]+\*\*)/g);
    return boldParts.map((bp, bIdx) => {
      if (bp.startsWith('**') && bp.endsWith('**') && bp.length > 4) {
        return <strong key={`${idx}-${bIdx}`}>{bp.slice(2, -2)}</strong>;
      }
      return <span key={`${idx}-${bIdx}`}>{bp}</span>;
    });
  });
}

function CodeBlock({ code, lang }: { code: string; lang: string }) {
  const [copied, setCopied] = useState(false);

  function copy() {
    navigator.clipboard?.writeText(code);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  }

  function downloadCode() {
    const ext = EXT_MAP[lang.toLowerCase()] || 'txt';
    const blob = new Blob([code], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `netra-snippet.${ext}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const lines = code.replace(/\n$/, '').split('\n');

  return (
    <div className="fmt-code-block">
      <div className="fmt-code-head">
        <span>{lang || 'code'} · {lines.length} lines</span>
        <div className="fmt-code-actions">
          <button onClick={downloadCode} title="Download code file">
            <Download size={11} />
            <span>SAVE</span>
          </button>
          <button onClick={copy} title="Copy code">
            {copied ? <Check size={11} /> : <Copy size={11} />}
            <span>{copied ? 'COPIED' : 'COPY'}</span>
          </button>
        </div>
      </div>
      <div className="fmt-code-scroll">
        {lines.map((ln, idx) => (
          <div key={idx} className="fmt-code-line">
            <span className="fmt-ln">{idx + 1}</span>
            <code>{ln || ' '}</code>
          </div>
        ))}
      </div>
    </div>
  );
}

export function OutputRenderer({ text, sources = [], streaming = false, onRefineSelection }: Props) {
  const rootRef = useRef<HTMLDivElement | null>(null);
  const [selectionMenu, setSelectionMenu] = useState<{ text: string; top: number; left: number } | null>(null);

  function handleMouseUp() {
    if (!onRefineSelection) return;
    const sel = window.getSelection();
    const selected = sel?.toString().trim() || '';
    if (selected.length < 8 || !rootRef.current || !sel?.rangeCount) {
      setSelectionMenu(null);
      return;
    }
    const rect = sel.getRangeAt(0).getBoundingClientRect();
    const hostRect = rootRef.current.getBoundingClientRect();
    setSelectionMenu({
      text: selected,
      top: Math.max(4, rect.top - hostRect.top - 40),
      left: Math.max(0, Math.min(hostRect.width - 280, rect.left - hostRect.left)),
    });
  }

  if (!text.trim()) {
    return (
      <div className="fmt-empty">
        {streaming
          ? 'Generating response…'
          : 'Ask a question or run a task to see a clean, structured response here.'}
      </div>
    );
  }

  const blocks = text.split(/(```[\s\S]*?```|\$\$[\s\S]*?\$\$)/g);

  return (
    <div ref={rootRef} className="fmt-root" onMouseUp={handleMouseUp}>
      {selectionMenu && onRefineSelection && (
        <div
          className="fmt-selection-bar"
          style={{ top: selectionMenu.top, left: selectionMenu.left }}
          onMouseDown={(e) => e.preventDefault()}
        >
          <Sparkles size={11} />
          {(['explain', 'simplify', 'expand', 'verify', 'bullets', 'rewrite'] as RefineAction[]).map((act) => (
            <button
              key={act}
              onClick={() => {
                onRefineSelection(selectionMenu.text, act);
                setSelectionMenu(null);
              }}
            >
              {act}
            </button>
          ))}
          <button
            onClick={() => {
              navigator.clipboard?.writeText(selectionMenu.text);
              setSelectionMenu(null);
            }}
          >
            copy
          </button>
        </div>
      )}

      {blocks.map((block, bIdx) => {
        if (block.startsWith('```') && block.endsWith('```')) {
          const inner = block.slice(3, -3);
          const nl = inner.indexOf('\n');
          const lang = nl >= 0 ? inner.slice(0, nl).trim() : '';
          const code = nl >= 0 ? inner.slice(nl + 1) : inner;
          return <CodeBlock key={bIdx} code={code} lang={lang} />;
        }

        if (block.startsWith('$$') && block.endsWith('$$')) {
          return (
            <div key={bIdx} className="fmt-math-block">
              {block.slice(2, -2).trim()}
            </div>
          );
        }

        const lines = block.split('\n');
        return (
          <div key={bIdx} className="fmt-prose">
            {lines.map((raw, lIdx) => {
              const line = raw.trimEnd();
              if (!line.trim()) return <div key={lIdx} className="fmt-spacer" />;

              if (line.startsWith('### ')) return <h4 key={lIdx}>{renderInline(line.slice(4), sources)}</h4>;
              if (line.startsWith('## ')) return <h3 key={lIdx}>{renderInline(line.slice(3), sources)}</h3>;
              if (line.startsWith('# ')) return <h2 key={lIdx}>{renderInline(line.slice(2), sources)}</h2>;

              if (line.startsWith('> ')) {
                return (
                  <blockquote key={lIdx} className="fmt-quote">
                    {renderInline(line.slice(2), sources)}
                  </blockquote>
                );
              }
              if (line.startsWith('|') && line.endsWith('|')) {
                const cells = line
                  .slice(1, -1)
                  .split('|')
                  .map((c) => c.trim());
                if (cells.every((c) => /^[-:]+$/.test(c))) return null;
                return (
                  <div key={lIdx} className="fmt-table-row">
                    {cells.map((cell, cIdx) => (
                      <span key={cIdx}>{renderInline(cell, sources)}</span>
                    ))}
                  </div>
                );
              }
              if (/^[-*]\s+/.test(line.trimStart())) {
                const content = line.trimStart().replace(/^[-*]\s+/, '');
                return (
                  <div key={lIdx} className="fmt-li">
                    <span className="fmt-bullet">•</span>
                    <div>{renderInline(content, sources)}</div>
                  </div>
                );
              }
              const numMatch = line.trimStart().match(/^(\d+)\.\s+(.*)$/);
              if (numMatch) {
                return (
                  <div key={lIdx} className="fmt-li">
                    <span className="fmt-num">{numMatch[1]}.</span>
                    <div>{renderInline(numMatch[2], sources)}</div>
                  </div>
                );
              }
              return <p key={lIdx}>{renderInline(line, sources)}</p>;
            })}
          </div>
        );
      })}
      {streaming && <span className="fmt-cursor" />}
    </div>
  );
}
