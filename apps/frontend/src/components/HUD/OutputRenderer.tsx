import { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import type { SearchSource } from '../../lib/netra';

type Props = {
  text: string;
  sources?: SearchSource[];
};

function renderInline(line: string, sources: SearchSource[] = []) {
  // Split by inline code `...` or citation [1]
  const parts = line.split(/(`[^`]+`|\[\d+\])/g);
  return parts.map((part, idx) => {
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code key={idx} className="fmt-inline-code">
          {part.slice(1, -1)}
        </code>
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
    // Bold **...**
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

  return (
    <div className="fmt-code-block">
      <div className="fmt-code-head">
        <span>{lang || 'code'}</span>
        <button onClick={copy} title="Copy code">
          {copied ? <Check size={11} /> : <Copy size={11} />}
          <span>{copied ? 'COPIED' : 'COPY'}</span>
        </button>
      </div>
      <pre>{code}</pre>
    </div>
  );
}

export function OutputRenderer({ text, sources = [] }: Props) {
  if (!text.trim()) {
    return (
      <div className="fmt-empty">
        Ask a question or run a task to see a clean, structured response here.
      </div>
    );
  }

  // Split fenced code blocks ```lang ... ```
  const blocks = text.split(/(```[\s\S]*?```)/g);

  return (
    <div className="fmt-root">
      {blocks.map((block, bIdx) => {
        if (block.startsWith('```') && block.endsWith('```')) {
          const inner = block.slice(3, -3);
          const nl = inner.indexOf('\n');
          const lang = nl >= 0 ? inner.slice(0, nl).trim() : '';
          const code = nl >= 0 ? inner.slice(nl + 1) : inner;
          return <CodeBlock key={bIdx} code={code} lang={lang} />;
        }

        const lines = block.split('\n');
        return (
          <div key={bIdx} className="fmt-prose">
            {lines.map((raw, lIdx) => {
              const line = raw.trimEnd();
              if (!line.trim()) return <div key={lIdx} className="fmt-spacer" />;

              if (line.startsWith('### ')) {
                return <h4 key={lIdx}>{renderInline(line.slice(4), sources)}</h4>;
              }
              if (line.startsWith('## ')) {
                return <h3 key={lIdx}>{renderInline(line.slice(3), sources)}</h3>;
              }
              if (line.startsWith('# ')) {
                return <h2 key={lIdx}>{renderInline(line.slice(2), sources)}</h2>;
              }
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
    </div>
  );
}
