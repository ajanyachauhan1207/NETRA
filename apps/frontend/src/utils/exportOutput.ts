import type { SearchSource } from '../lib/netra';

function downloadBlob(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function slug(title: string): string {
  return (title || 'netra-output')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .slice(0, 48) || 'netra-output';
}

export function exportMarkdown(title: string, meta: string, body: string, sources: SearchSource[]) {
  const refs =
    sources.length > 0
      ? '\n\n---\n\n## References\n' +
        sources.map((s, i) => `${i + 1}. **${s.title}**${s.url ? ` — ${s.url}` : ''}`).join('\n')
      : '';
  const md = `# ${title || 'NETRA Output'}\n\n_${meta}_\n\n${body}${refs}\n`;
  downloadBlob(`${slug(title)}.md`, md, 'text/markdown;charset=utf-8');
}

export function exportPlainText(title: string, meta: string, body: string, sources: SearchSource[]) {
  const refs =
    sources.length > 0
      ? '\n\nReferences:\n' + sources.map((s, i) => `[${i + 1}] ${s.title} ${s.url}`).join('\n')
      : '';
  const txt = `${title || 'NETRA Output'}\n${meta}\n${'='.repeat(40)}\n\n${body}${refs}\n`;
  downloadBlob(`${slug(title)}.txt`, txt, 'text/plain;charset=utf-8');
}

export function exportCsvFromText(title: string, body: string) {
  const tableRows = body
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => l.startsWith('|') && l.endsWith('|'))
    .map((l) =>
      l
        .slice(1, -1)
        .split('|')
        .map((c) => c.trim())
    )
    .filter((cells) => !cells.every((c) => /^[-:]+$/.test(c)));

  const csv =
    tableRows.length > 0
      ? tableRows.map((r) => r.map((c) => `"${c.replace(/"/g, '""')}"`).join(',')).join('\n')
      : body
          .split('\n')
          .filter((l) => l.trim())
          .map((l, i) => `${i + 1},"${l.replace(/"/g, '""')}"`)
          .join('\n');

  downloadBlob(`${slug(title)}.csv`, csv, 'text/csv;charset=utf-8');
}

export function exportDocxHtml(title: string, meta: string, body: string, sources: SearchSource[]) {
  const escaped = body
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/\n/g, '<br/>');
  const refs =
    sources.length > 0
      ? `<h3>References</h3><ol>${sources
          .map((s) => `<li><b>${s.title}</b> ${s.url ? `(${s.url})` : ''}</li>`)
          .join('')}</ol>`
      : '';
  const doc = `<!DOCTYPE html><html><head><meta charset="utf-8"><title>${title}</title></head><body style="font-family:Calibri,Arial,sans-serif;line-height:1.5;max-width:760px;margin:24px auto;"><h1>${title || 'NETRA Output'}</h1><p style="color:#555;font-size:12px;">${meta}</p><hr/><div>${escaped}</div>${refs}</body></html>`;
  downloadBlob(`${slug(title)}.doc`, doc, 'application/msword');
}

export function exportPdfPrint() {
  window.print();
}
