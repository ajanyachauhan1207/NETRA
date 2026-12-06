import { useMemo, useRef, useState } from 'react';
import {
  ArrowUpRight,
  BookmarkPlus,
  CheckCircle2,
  Download,
  FileText,
  FolderOpen,
  Image as ImageIcon,
  Loader2,
  Play,
  Trash2,
  UploadCloud,
  AlertTriangle,
  X,
} from 'lucide-react';
import {
  netraApi,
  type AgentId,
  type PipelineNode,
  type WorkflowTemplate,
  type WorkspaceFileItem,
} from '../lib/netra';

type Props = {
  prompt: string;
  setPrompt: (v: string) => void;
  mode: 'task' | 'plan';
  setMode: (m: 'task' | 'plan') => void;
  activeAgent: AgentId | 'core';
  selectedPlugin: string | null;
  running: boolean;
  notice: string;
  history: string[];
  templates: WorkflowTemplate[];
  pipeline: PipelineNode[];
  resultText: string;
  files: WorkspaceFileItem[];
  onSubmit: () => void;
  onRefreshTemplates: () => void;
  onRefreshFiles: () => void;
  onNotify: (msg: string) => void;
};

export function WorkspacePanel({
  prompt,
  setPrompt,
  mode,
  setMode,
  activeAgent,
  selectedPlugin,
  running,
  notice,
  history,
  templates,
  pipeline,
  resultText,
  files,
  onSubmit,
  onRefreshTemplates,
  onRefreshFiles,
  onNotify,
}: Props) {
  const [tplName, setTplName] = useState('');
  const [savingTpl, setSavingTpl] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [previewPath, setPreviewPath] = useState<string | null>(null);
  const [previewText, setPreviewText] = useState<string>('');
  const [comparePath, setComparePath] = useState<string>('');
  const [compareText, setCompareText] = useState<string>('');
  const [lightbox, setLightbox] = useState<{ path: string; url: string } | null>(null);
  const snapshotsRef = useRef<Record<string, string>>({});

  const isImageFile = (path: string) => /\.(png|jpe?g|webp|gif)$/i.test(path);

  async function handleSaveTemplate() {
    const cleanPrompt = prompt.trim();
    const name = tplName.trim() || cleanPrompt.slice(0, 32);
    if (!cleanPrompt || !name) return;
    setSavingTpl(true);
    try {
      await netraApi.saveTemplate(name, cleanPrompt, mode, selectedPlugin ? [selectedPlugin] : []);
      setTplName('');
      onRefreshTemplates();
      onNotify(`Saved template "${name}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to save template');
    } finally {
      setSavingTpl(false);
    }
  }

  async function handleDeleteTemplate(id: string) {
    try {
      await netraApi.deleteTemplate(id);
      onRefreshTemplates();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Cannot delete template');
    }
  }

  async function handleFilesUpload(fileList: FileList | null) {
    if (!fileList || fileList.length === 0) return;
    for (const file of Array.from(fileList)) {
      try {
        const buf = await file.arrayBuffer();
        const bytes = new Uint8Array(buf);
        let binary = '';
        for (let i = 0; i < bytes.length; i++) binary += String.fromCharCode(bytes[i]);
        const b64 = window.btoa(binary);
        await netraApi.uploadWorkspaceFile(file.name, b64);
        onNotify(`Uploaded ${file.name} (${file.size} bytes)`);
      } catch (err) {
        onNotify(err instanceof Error ? err.message : `Upload failed for ${file.name}`);
      }
    }
    onRefreshFiles();
  }

  async function openPreview(path: string) {
    if (isImageFile(path)) {
      try {
        const url = await netraApi.fetchWorkspaceBlobUrl(path);
        setLightbox({ path, url });
      } catch (err) {
        onNotify(err instanceof Error ? err.message : 'Failed to load image');
      }
      return;
    }
    setPreviewPath(path);
    setPreviewText('Loading…');
    setComparePath('');
    setCompareText('');
    try {
      const txt = (await netraApi.fetchWorkspaceText(path)).slice(0, 6000);
      if (snapshotsRef.current[path] && snapshotsRef.current[path] !== txt) {
        setComparePath(`${path} (previous)`);
        setCompareText(snapshotsRef.current[path]);
      }
      snapshotsRef.current[path] = txt;
      setPreviewText(txt);
    } catch (err) {
      setPreviewText(err instanceof Error ? err.message : 'Failed to preview file');
    }
  }

  async function handleCompareChange(otherPath: string) {
    setComparePath(otherPath);
    if (!otherPath) {
      setCompareText('');
      return;
    }
    try {
      const txt = await netraApi.fetchWorkspaceText(otherPath);
      setCompareText(txt.slice(0, 6000));
    } catch {
      setCompareText('');
    }
  }

  const diffLines = useMemo(() => {
    if (!comparePath || !compareText) return null;
    const a = compareText.split('\n');
    const b = previewText.split('\n');
    const maxLen = Math.max(a.length, b.length);
    const rows: Array<{ kind: 'same' | 'add' | 'del'; left: string; right: string; num: number }> = [];
    for (let i = 0; i < Math.min(maxLen, 200); i++) {
      const l = a[i] ?? '';
      const r = b[i] ?? '';
      rows.push({ kind: l === r ? 'same' : r && !l ? 'add' : l && !r ? 'del' : 'add', left: l, right: r, num: i + 1 });
    }
    return rows;
  }, [comparePath, compareText, previewText]);

  return (
    <section className="alternate-panel workspace-layout">
      <div className="eyebrow">03 / TASK INTERFACE & LIVE PIPELINE</div>
      <h2>What should NETRA understand?</h2>
      <p>
        Target:{' '}
        <strong className="accent-text">
          {(selectedPlugin || activeAgent).toUpperCase()}
        </strong>{' '}
        · Choose single-agent <code>task</code> or multi-agent <code>plan</code> mode with live SSE pipeline tracking.
      </p>

      {/* Saved Workflow Templates Bar */}
      <div className="templates-strip">
        <div className="micro-label">WORKFLOW TEMPLATES</div>
        <div className="templates-row">
          {templates.map((tpl) => (
            <div key={tpl.template_id} className="template-pill">
              <button
                className="template-apply"
                onClick={() => {
                  setPrompt(tpl.task);
                  setMode(tpl.mode === 'task' ? 'task' : 'plan');
                }}
                title={tpl.task}
              >
                <Play size={11} />
                <span>{tpl.name}</span>
                <small>{tpl.mode}</small>
              </button>
              {!tpl.builtin && (
                <button
                  className="template-del"
                  onClick={() => handleDeleteTemplate(tpl.template_id)}
                  title="Delete template"
                >
                  <Trash2 size={11} />
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Directive Composer */}
      <div className="command-box">
        <div className="mode-toggle-row">
          <div className="mode-pills">
            <button
              className={`mode-pill ${mode === 'plan' ? 'active' : ''}`}
              onClick={() => setMode('plan')}
            >
              MULTI-AGENT PLAN
            </button>
            <button
              className={`mode-pill ${mode === 'task' ? 'active' : ''}`}
              onClick={() => setMode('task')}
            >
              DIRECT TASK
            </button>
          </div>
          <div className="save-tpl-inline">
            <input
              value={tplName}
              onChange={(e) => setTplName(e.target.value)}
              placeholder="Template name…"
            />
            <button
              className="btn-ghost"
              onClick={handleSaveTemplate}
              disabled={!prompt.trim() || savingTpl}
              title="Save current prompt as template"
            >
              <BookmarkPlus size={13} /> SAVE
            </button>
          </div>
        </div>
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Describe a goal, ask a question, or assign a multi-step task…"
        />
        <button className="send-button" onClick={onSubmit} disabled={!prompt.trim() || running}>
          {running ? 'ROUTING…' : 'TRANSMIT'} <ArrowUpRight size={15} />
        </button>
      </div>

      {notice && <p className="notice">{notice}</p>}

      {/* Live Visual Pipeline */}
      {pipeline.length > 0 && (
        <div className="pipeline-panel">
          <div className="micro-label">LIVE EXECUTION PIPELINE</div>
          <div className="pipeline-nodes">
            {pipeline.map((node) => (
              <div key={`${node.step}-${node.agent}`} className={`pipe-node pipe-${node.status}`}>
                <div className="pipe-head">
                  <span className="pipe-step">0{node.step}</span>
                  <span className="pipe-agent">{node.agent.toUpperCase()}</span>
                  <span className="pipe-icon">
                    {node.status === 'working' ? (
                      <Loader2 size={13} className="spin-icon" />
                    ) : node.status === 'ok' ? (
                      <CheckCircle2 size={13} />
                    ) : node.status === 'flagged' ? (
                      <AlertTriangle size={13} />
                    ) : null}
                  </span>
                </div>
                <div className="pipe-task">{node.task}</div>
                {node.summary && <div className="pipe-summary">{node.summary}</div>}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Result Output */}
      {resultText && (
        <div className="result-panel">
          <div className="micro-label">EXECUTION OUTPUT</div>
          <pre>{resultText}</pre>
        </div>
      )}

      {/* Workspace Dropzone + File Explorer */}
      <div className="workspace-split">
        <div
          className={`dropzone ${dragging ? 'is-dragging' : ''}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            handleFilesUpload(e.dataTransfer.files);
          }}
        >
          <UploadCloud size={22} />
          <b>Drop files into workspace/</b>
          <small>CSV, Python, JSON, images, or PDFs (max 10 MB)</small>
          <label className="btn-ghost upload-label">
            BROWSE FILES
            <input
              type="file"
              multiple
              hidden
              onChange={(e) => handleFilesUpload(e.target.files)}
            />
          </label>
        </div>

        <div className="files-card">
          <div className="files-head">
            <span className="micro-label">
              <FolderOpen size={12} /> WORKSPACE ARTIFACTS ({files.length})
            </span>
            <button className="text-link" onClick={onRefreshFiles}>
              REFRESH
            </button>
          </div>
          <div className="files-list">
            {files.length === 0 ? (
              <div className="empty-state">Workspace is empty.</div>
            ) : (
              files.slice(0, 20).map((f) => (
                <div key={f.path} className="file-row">
                  <button className="file-name" onClick={() => openPreview(f.path)}>
                    {isImageFile(f.path) ? <ImageIcon size={13} /> : <FileText size={13} />}
                    <span>{f.path}</span>
                  </button>
                  <small>{(f.bytes / 1024).toFixed(1)} KB</small>
                  <a
                    className="icon-button"
                    href={netraApi.workspaceFileUrl(f.path, true)}
                    title="Download"
                  >
                    <Download size={13} />
                  </a>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {previewPath && (
        <div className="result-panel">
          <div className="files-head" style={{ flexWrap: 'wrap', gap: 10 }}>
            <span className="micro-label">PREVIEW · {previewPath}</span>
            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <select
                className="diff-select"
                value={comparePath}
                onChange={(e) => handleCompareChange(e.target.value)}
              >
                <option value="">Single View</option>
                {files
                  .filter((f) => f.path !== previewPath && !isImageFile(f.path))
                  .slice(0, 20)
                  .map((f) => (
                    <option key={f.path} value={f.path}>
                      Diff vs {f.path}
                    </option>
                  ))}
              </select>
              <button className="text-link" onClick={() => setPreviewPath(null)}>
                CLOSE
              </button>
            </div>
          </div>
          {diffLines ? (
            <div className="diff-grid">
              <div className="diff-col">
                <div className="micro-label">{comparePath}</div>
                <div className="diff-lines">
                  {diffLines.map((row) => (
                    <div key={`l-${row.num}`} className={`diff-line ${row.left !== row.right ? 'diff-del' : ''}`}>
                      <span>{row.num}</span>
                      <code>{row.left}</code>
                    </div>
                  ))}
                </div>
              </div>
              <div className="diff-col">
                <div className="micro-label">{previewPath}</div>
                <div className="diff-lines">
                  {diffLines.map((row) => (
                    <div key={`r-${row.num}`} className={`diff-line ${row.left !== row.right ? 'diff-add' : ''}`}>
                      <span>{row.num}</span>
                      <code>{row.right}</code>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <pre>{previewText}</pre>
          )}
        </div>
      )}

      {lightbox && (
        <div
          className="modal-backdrop"
          onClick={() => {
            URL.revokeObjectURL(lightbox.url);
            setLightbox(null);
          }}
        >
          <div className="modal-card lightbox-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <span className="modal-title">
                <ImageIcon size={15} /> {lightbox.path}
              </span>
              <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
                <a
                  className="btn-ghost"
                  href={netraApi.workspaceFileUrl(lightbox.path, true)}
                  title="Download image"
                >
                  <Download size={13} /> DOWNLOAD
                </a>
                <button
                  className="icon-button"
                  onClick={() => {
                    URL.revokeObjectURL(lightbox.url);
                    setLightbox(null);
                  }}
                >
                  <X size={16} />
                </button>
              </div>
            </div>
            <div className="lightbox-body">
              <img src={lightbox.url} alt={lightbox.path} />
            </div>
          </div>
        </div>
      )}

      <div className="history-list">
        <div className="micro-label">RECENT SIGNALS</div>
        {history.map((line, i) => (
          <div className="history-row" key={`${line}-${i}`}>
            <span className="history-dot" />
            <span>{line}</span>
            <span className="history-time">{i === 0 ? 'JUST NOW' : 'LOGGED'}</span>
          </div>
        ))}
      </div>
    </section>
  );
}
