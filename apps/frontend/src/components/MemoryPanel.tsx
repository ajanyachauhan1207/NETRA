import { useEffect, useMemo, useState } from 'react';
import { Layers3, Network, Radar, Search, ZoomIn, ZoomOut, RotateCcw, Upload, Trash2, Database } from 'lucide-react';
import { netraApi, type GraphSummary, type MemoryHit, type RAGDocument, type RAGSearchResponse } from '../lib/netra';

type Props = {
  memoryStats: { total_chunks: number; by_kind: Record<string, number> } | null;
  graph: GraphSummary | null;
  onRefresh: () => void;
};

type NodePos = { id: string; x: number; y: number; degree: number };

export function MemoryPanel({ memoryStats, graph, onRefresh }: Props) {
  const [query, setQuery] = useState('');
  const [hits, setHits] = useState<MemoryHit[]>([]);
  const [searching, setSearching] = useState(false);

  const [graphFilter, setGraphFilter] = useState('');
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [zoom, setZoom] = useState(1);

  const [ragDocs, setRagDocs] = useState<RAGDocument[]>([]);
  const [ragNs, setRagNs] = useState('knowledge_rag');
  const [ragQuery, setRagQuery] = useState('');
  const [ragResult, setRagResult] = useState<RAGSearchResponse | null>(null);
  const [ragBusy, setRagBusy] = useState(false);

  async function refreshRagDocs(ns = ragNs) {
    try {
      const res = await netraApi.listRagDocs(ns === 'all' ? undefined : ns);
      setRagDocs(res.documents || []);
    } catch {
      setRagDocs([]);
    }
  }

  useEffect(() => {
    void refreshRagDocs(ragNs);
  }, [ragNs]);

  async function handleRagUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setRagBusy(true);
    try {
      const buf = await file.arrayBuffer();
      const bytes = new Uint8Array(buf);
      let bin = '';
      for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
      const b64 = btoa(bin);
      await netraApi.uploadRagDoc(file.name, b64, ragNs === 'all' ? 'knowledge_rag' : ragNs);
      await refreshRagDocs(ragNs);
    } finally {
      setRagBusy(false);
      e.target.value = '';
    }
  }

  async function handleRagSearch() {
    if (!ragQuery.trim()) return;
    setRagBusy(true);
    try {
      const res = await netraApi.searchRag(ragQuery.trim(), 'research', 5);
      setRagResult(res);
    } finally {
      setRagBusy(false);
    }
  }

  async function handleSearch() {
    if (!query.trim()) return;
    setSearching(true);
    try {
      const res = await netraApi.searchMemory(query.trim(), 8);
      setHits(res.hits || []);
    } catch {
      setHits([]);
    } finally {
      setSearching(false);
    }
  }

  const recentEdges = useMemo(() => {
    const all = graph?.recent || [];
    const f = graphFilter.trim().toLowerCase();
    if (!f) return all;
    return all.filter(
      (e) =>
        e.src.toLowerCase().includes(f) ||
        e.dst.toLowerCase().includes(f) ||
        e.relation.toLowerCase().includes(f)
    );
  }, [graph, graphFilter]);

  // Deterministic radial/layered layout for the SVG knowledge graph
  const layout = useMemo(() => {
    const deg = new Map<string, number>();
    for (const e of recentEdges) {
      deg.set(e.src, (deg.get(e.src) || 0) + 1);
      deg.set(e.dst, (deg.get(e.dst) || 0) + 1);
    }
    const ids = Array.from(deg.keys()).sort((a, b) => (deg.get(b) || 0) - (deg.get(a) || 0));
    const W = 720;
    const H = 340;
    const cx = W / 2;
    const cy = H / 2;
    const pos = new Map<string, NodePos>();

    ids.forEach((id, idx) => {
      if (idx === 0 && ids.length > 2) {
        pos.set(id, { id, x: cx, y: cy, degree: deg.get(id) || 1 });
        return;
      }
      const ring = idx <= 6 ? 1 : 2;
      const ringIdx = ring === 1 ? idx - 1 : idx - 7;
      const ringTotal = ring === 1 ? Math.min(6, Math.max(1, ids.length - 1)) : Math.max(1, ids.length - 7);
      const radiusX = ring === 1 ? 155 : 285;
      const radiusY = ring === 1 ? 95 : 138;
      const angle = (ringIdx / ringTotal) * Math.PI * 2 - Math.PI / 2;
      pos.set(id, {
        id,
        x: cx + Math.cos(angle) * radiusX,
        y: cy + Math.sin(angle) * radiusY,
        degree: deg.get(id) || 1,
      });
    });

    return { nodes: Array.from(pos.values()), pos, W, H };
  }, [recentEdges]);

  const connectedEdges = useMemo(() => {
    if (!selectedNode) return [];
    return recentEdges.filter((e) => e.src === selectedNode || e.dst === selectedNode);
  }, [recentEdges, selectedNode]);

  return (
    <section className="alternate-panel">
      <div className="files-head">
        <div className="eyebrow">04 / SHARED INTELLIGENCE</div>
        <button className="text-link" onClick={onRefresh}>
          REFRESH MEMORY
        </button>
      </div>
      <h2>A memory beyond a single agent.</h2>
      <p>
        Live hybrid memory across PostgreSQL/SQLite persistence, Qdrant semantic vectors, and NETRA’s NetworkX knowledge graph.
      </p>

      <div className="infra-grid">
        <div>
          <Layers3 />
          <b>{memoryStats?.total_chunks ?? 0} Memory Chunks</b>
          <small>
            {memoryStats && Object.keys(memoryStats.by_kind).length > 0
              ? Object.entries(memoryStats.by_kind)
                  .map(([k, v]) => `${k}: ${v}`)
                  .join(' · ')
              : 'Persistent store ready'}
          </small>
        </div>
        <div>
          <Radar />
          <b>Semantic Retrieval</b>
          <small>Hybrid TF-IDF / Qdrant RAG</small>
        </div>
        <div>
          <Network />
          <b>
            {graph?.nodes ?? 0} Nodes · {graph?.edges ?? 0} Edges
          </b>
          <small>NetworkX Knowledge Graph</small>
        </div>
      </div>

      {/* Memory Search */}
      <div className="memory-search-box">
        <div className="dock-input">
          <Search size={14} className="muted" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') handleSearch();
            }}
            placeholder="Search shared memory chunks, prior decisions, or dataset facts…"
          />
          <button className="send-button" onClick={handleSearch} disabled={searching || !query.trim()}>
            {searching ? 'SEARCHING…' : 'SEARCH'}
          </button>
        </div>

        {hits.length > 0 && (
          <div className="memory-hits">
            {hits.map((h, i) => (
              <div key={`${h.chunk_id || i}`} className="memory-hit-card">
                <div className="hit-meta">
                  <span>{(h.kind || 'chunk').toUpperCase()}</span>
                  {typeof h.score === 'number' && <small>score {h.score.toFixed(3)}</small>}
                </div>
                <p>{h.text}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Interactive Knowledge Graph Canvas */}
      <div className="systems-card graph-canvas-card">
        <div className="files-head" style={{ flexWrap: 'wrap', gap: 10 }}>
          <span className="micro-label">INTERACTIVE KNOWLEDGE GRAPH ({layout.nodes.length} NODES)</span>
          <div className="graph-controls">
            <input
              className="graph-filter-input"
              value={graphFilter}
              onChange={(e) => setGraphFilter(e.target.value)}
              placeholder="Filter nodes or relations…"
            />
            <button className="btn-ghost" onClick={() => setZoom((z) => Math.min(1.6, +(z + 0.15).toFixed(2)))} title="Zoom in">
              <ZoomIn size={13} />
            </button>
            <button className="btn-ghost" onClick={() => setZoom((z) => Math.max(0.6, +(z - 0.15).toFixed(2)))} title="Zoom out">
              <ZoomOut size={13} />
            </button>
            <button
              className="btn-ghost"
              onClick={() => {
                setZoom(1);
                setSelectedNode(null);
                setGraphFilter('');
              }}
              title="Reset view"
            >
              <RotateCcw size={13} />
            </button>
          </div>
        </div>

        {layout.nodes.length === 0 ? (
          <div className="empty-state">No knowledge graph edges yet. Run tasks or plans to populate entity relationships.</div>
        ) : (
          <div className="graph-svg-wrap">
            <svg viewBox={`0 0 ${layout.W} ${layout.H}`} className="graph-svg">
              <g transform={`translate(${layout.W / 2}, ${layout.H / 2}) scale(${zoom}) translate(${-layout.W / 2}, ${-layout.H / 2})`}>
                {recentEdges.map((edge, idx) => {
                  const s = layout.pos.get(edge.src);
                  const d = layout.pos.get(edge.dst);
                  if (!s || !d) return null;
                  const active = !selectedNode || edge.src === selectedNode || edge.dst === selectedNode;
                  const mx = (s.x + d.x) / 2;
                  const my = (s.y + d.y) / 2;
                  return (
                    <g key={idx} opacity={active ? 0.92 : 0.18}>
                      <line
                        x1={s.x}
                        y1={s.y}
                        x2={d.x}
                        y2={d.y}
                        stroke={active && selectedNode ? 'var(--accent)' : '#3d5160'}
                        strokeWidth={active && selectedNode ? 1.8 : 1.1}
                      />
                      <text x={mx} y={my - 4} textAnchor="middle" className="graph-edge-label">
                        {edge.relation}
                      </text>
                    </g>
                  );
                })}
                {layout.nodes.map((node) => {
                  const isSel = selectedNode === node.id;
                  const isRelated =
                    !selectedNode ||
                    isSel ||
                    connectedEdges.some((e) => e.src === node.id || e.dst === node.id);
                  const r = Math.min(20, 10 + node.degree * 2);
                  return (
                    <g
                      key={node.id}
                      className="graph-node"
                      opacity={isRelated ? 1 : 0.25}
                      onClick={() => setSelectedNode(isSel ? null : node.id)}
                    >
                      <circle
                        cx={node.x}
                        cy={node.y}
                        r={r}
                        fill={isSel ? 'var(--accent)' : '#0f1821'}
                        stroke="var(--accent)"
                        strokeWidth={isSel ? 2.5 : 1.4}
                      />
                      <text x={node.x} y={node.y + r + 13} textAnchor="middle" className="graph-node-label">
                        {node.id.length > 22 ? `${node.id.slice(0, 20)}…` : node.id}
                      </text>
                    </g>
                  );
                })}
              </g>
            </svg>
          </div>
        )}

        {selectedNode && (
          <div className="graph-inspector">
            <div className="micro-label">SELECTED ENTITY: {selectedNode}</div>
            <div className="relations-grid">
              {connectedEdges.map((rel, i) => (
                <div key={i} className="relation-chip">
                  <b>{rel.src}</b>
                  <span>—[{rel.relation}]→</span>
                  <b>{rel.dst}</b>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Knowledge Intelligence — Hybrid Agentic RAG */}
      <div className="graph-inspector" style={{ marginTop: 14 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
          <div className="micro-label" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <Database size={13} /> KNOWLEDGE INTELLIGENCE (HYBRID RAG · {ragDocs.length} DOCS)
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            <select value={ragNs} onChange={(e) => setRagNs(e.target.value)} className="hud-select">
              <option value="knowledge_rag">Knowledge RAG</option>
              <option value="project_rag">Project RAG</option>
              <option value="conversation_memory">Conversation Memory</option>
              <option value="all">All Layers</option>
            </select>
            <label className="hud-btn" style={{ cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <Upload size={12} /> Upload Doc
              <input type="file" hidden onChange={handleRagUpload} disabled={ragBusy} />
            </label>
            <button
              type="button"
              className="hud-btn"
              disabled={ragBusy}
              onClick={async () => {
                setRagBusy(true);
                try {
                  await netraApi.indexProjectRag();
                  await refreshRagDocs(ragNs);
                } finally {
                  setRagBusy(false);
                }
              }}
            >
              Index Project
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 8, marginTop: 10 }}>
          <input
            value={ragQuery}
            onChange={(e) => setRagQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && void handleRagSearch()}
            placeholder="Hybrid RAG search (BM25 + dense vector + RRF citations)..."
            className="hud-input"
            style={{ flex: 1 }}
          />
          <button type="button" className="hud-btn" onClick={() => void handleRagSearch()} disabled={ragBusy}>
            <Search size={12} /> Retrieve
          </button>
        </div>

        {ragResult && (
          <div style={{ marginTop: 10, fontSize: 12 }}>
            <div className="micro-label">
              RETRIEVAL: {ragResult.retrieval_method} · {ragResult.chunks_retrieved} CHUNKS · {ragResult.latency_ms} ms
              {ragResult.cache_hit ? ' · CACHE HIT' : ''}
            </div>
            {ragResult.citations.map((c, idx) => (
              <div key={idx} className="relation-chip" style={{ display: 'block', marginTop: 6 }}>
                <b>[{idx + 1}] {c.filename}</b> ({c.section} · score={c.score}) — {c.excerpt}
              </div>
            ))}
          </div>
        )}

        {ragDocs.length > 0 && (
          <div style={{ marginTop: 10, display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {ragDocs.slice(0, 12).map((d) => (
              <span key={d.doc_id} className="relation-chip" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                {d.filename} (v{d.version}, {d.chunk_count}c)
                <button
                  type="button"
                  title="Delete document"
                  onClick={async () => {
                    await netraApi.deleteRagDoc(d.doc_id);
                    await refreshRagDocs(ragNs);
                  }}
                  style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', padding: 0 }}
                >
                  <Trash2 size={11} />
                </button>
              </span>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
