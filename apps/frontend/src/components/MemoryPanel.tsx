import { useState } from 'react';
import { Layers3, Network, Radar, Search } from 'lucide-react';
import { netraApi, type GraphSummary, type MemoryHit } from '../lib/netra';

type Props = {
  memoryStats: { total_chunks: number; by_kind: Record<string, number> } | null;
  graph: GraphSummary | null;
  onRefresh: () => void;
};

export function MemoryPanel({ memoryStats, graph, onRefresh }: Props) {
  const [query, setQuery] = useState('');
  const [hits, setHits] = useState<MemoryHit[]>([]);
  const [searching, setSearching] = useState(false);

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

      {/* Knowledge Graph Relations */}
      {graph?.relations && graph.relations.length > 0 && (
        <div className="graph-relations">
          <div className="micro-label">RECENT KNOWLEDGE GRAPH RELATIONS</div>
          <div className="relations-grid">
            {graph.relations.slice(0, 12).map((rel, i) => (
              <div key={i} className="relation-chip">
                <b>{rel.source}</b>
                <span>—[{rel.relation}]→</span>
                <b>{rel.target}</b>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
