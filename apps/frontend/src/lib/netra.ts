export type AgentId =
  | 'research'
  | 'code'
  | 'data'
  | 'ml'
  | 'eval'
  | 'vision'
  | 'deploy'
  | 'security';

export type Agent = {
  id: AgentId;
  name: string;
  role: string;
  color: string;
  glow: string;
  state: 'idle' | 'active' | 'complete';
};

export const agents: Agent[] = [
  { id: 'research', name: 'Research', role: 'Knowledge discovery', color: '#68a9ef', glow: '104,169,239', state: 'idle' },
  { id: 'code', name: 'Code', role: 'Build & debug', color: '#e6a34a', glow: '230,163,74', state: 'idle' },
  { id: 'data', name: 'Data', role: 'Data intelligence', color: '#b6a65d', glow: '182,166,93', state: 'idle' },
  { id: 'ml', name: 'ML', role: 'Model operations', color: '#46c28b', glow: '70,194,139', state: 'idle' },
  { id: 'eval', name: 'Evaluation', role: 'Testing & metrics', color: '#aab7c8', glow: '170,183,200', state: 'idle' },
  { id: 'vision', name: 'Vision', role: 'Visual intelligence', color: '#a88ae8', glow: '168,138,232', state: 'idle' },
  { id: 'deploy', name: 'Deploy', role: 'Release & monitor', color: '#a77a58', glow: '167,122,88', state: 'idle' },
  { id: 'security', name: 'Security', role: 'Risk & validation', color: '#d889a3', glow: '216,137,163', state: 'idle' },
];

export type PluginInfo = {
  name: string;
  label: string;
  parent: string | null;
  description: string;
  about?: string;
  keywords: string[];
  chips: string[];
  tools: string[];
  file?: string;
};

export type WorkflowTemplate = {
  template_id: string;
  name: string;
  task: string;
  mode: 'task' | 'plan';
  agents: string[];
  builtin?: boolean;
};

export type JobStatus = {
  job_id: string;
  mode: string;
  task: string;
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
  created_at: string;
  finished_at?: string | null;
  result?: Record<string, unknown> | null;
  error?: string | null;
};

export type PipelineNode = {
  step: number;
  agent: string;
  task: string;
  status: 'ready' | 'working' | 'ok' | 'flagged';
  summary?: string;
};

export type WorkspaceFileItem = {
  path: string;
  bytes: number;
};

export type ApprovalItem = {
  approval_id: string;
  agent: string;
  tool: string;
  args: Record<string, unknown>;
  reason: string;
  task: string;
  status: 'pending' | 'approved' | 'denied';
  note: string;
  created_at: string;
};

export type AuditEntry = {
  audit_id: string;
  principal: string;
  role: string;
  action: string;
  detail: string;
  created_at: string;
};

export type RouterPrediction = {
  agent?: { agent: string; confidence?: number; probs?: Record<string, number> };
  workflow?: { workflow: string; confidence?: number };
  risk?: { sensitive: boolean; confidence?: number };
};

export type MetricsSummary = {
  total_runs: number;
  total_tokens: number;
  avg_seconds: number;
  total_tool_errors: number;
  by_agent: Record<string, number>;
};

export type TelemetryMetric = {
  count: number;
  avg_ms: number;
  p95_ms: number;
  max_ms: number;
  last_ms: number;
};

export type TelemetrySnapshot = {
  uptime_seconds: number;
  latencies: Record<string, TelemetryMetric>;
  counters: {
    tokens_input: number;
    tokens_output: number;
    tokens_total: number;
    retries_total: number;
    requests_total: number;
  };
  caches: Record<string, { hits: number; misses: number; hit_rate: number }>;
  overall_cache_hit_rate: number;
  models_used: Record<string, number>;
  router?: {
    agents: Record<string, number>;
    tiers: Record<string, number>;
    fallbacks: Record<string, number>;
    confidence_bands: Record<string, number>;
  };
  router_model?: {
    trained: boolean;
    version?: string;
    cv_accuracy?: number;
    cv_f1?: number;
    ece?: number;
  };
  router_outcomes?: {
    count: number;
    avg_latency_ms: number;
    success_rate: number;
    quality_avg: number | null;
  };
};

export type NICStatus = {
  deployment_mode: 'shadow' | 'assisted' | 'active';
  multitask_loaded: boolean;
  calibration_loaded: boolean;
  performance_trained: boolean;
  bandit_loaded: boolean;
  shadow: {
    count: number;
    agent_agreement: number;
    tier_agreement: number;
    avg_routing_ms: number;
  };
};

export type MemoryHit = {
  chunk_id?: string;
  kind?: string;
  text: string;
  score?: number;
};

export type RAGDocument = {
  doc_id: string;
  filename: string;
  doc_type: string;
  namespace: string;
  version: number;
  chunk_count: number;
  bytes: number;
  status: string;
  created_at: string;
};

export type RAGCitation = {
  doc_id: string;
  filename: string;
  section: string;
  page?: number | null;
  excerpt: string;
  score: number;
  namespace: string;
};

export type RAGSearchResponse = {
  query: string;
  chunks_retrieved: number;
  iterations_used: number;
  retrieval_method: string;
  sufficient_evidence: boolean;
  citations: RAGCitation[];
  latency_ms: number;
  cache_hit: boolean;
};

export type GraphEdge = {
  src: string;
  relation: string;
  dst: string;
  meta?: Record<string, unknown>;
};

export type GraphSummary = {
  nodes?: number;
  edges?: number;
  recent?: GraphEdge[];
};

export type SearchSource = {
  title: string;
  url: string;
  snippet: string;
  source: 'web' | 'memory';
};

export type SearchResponse = {
  query: string;
  answer: string;
  sources: SearchSource[];
  tier: string;
};

export type ScheduleItem = {
  schedule_id: string;
  name: string;
  task: string;
  mode: string;
  cron: string;
  created_at?: string;
  last_run?: string | null;
};

const KEY_STORAGE = 'netra_api_key';
const BASE_URL = (import.meta.env.VITE_NETRA_API_URL ?? '').replace(/\/$/, '');

export function getStoredApiKey(): string {
  try {
    return window.localStorage.getItem(KEY_STORAGE) || '';
  } catch {
    return '';
  }
}

export function setStoredApiKey(key: string): void {
  try {
    if (key.trim()) {
      window.localStorage.setItem(KEY_STORAGE, key.trim());
    } else {
      window.localStorage.removeItem(KEY_STORAGE);
    }
  } catch {
    // ignore storage errors
  }
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers || {});
  const key = getStoredApiKey();
  if (key && !headers.has('X-API-Key')) {
    headers.set('X-API-Key', key);
  }
  if (init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const res = await fetch(`${BASE_URL}${path}`, { ...init, headers });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      if (err?.detail) detail = String(err.detail);
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const netraApi = {
  getHealth: () => apiFetch<{ status: string }>('/health'),
  runTask: (task: string, agent?: string | null, tier = 'balanced', depth = 'balanced') =>
    apiFetch<{ task: string; agent: string; result: string; status: string; approval_id?: string | null }>(
      '/task',
      {
        method: 'POST',
        body: JSON.stringify({
          task,
          agent: agent && agent !== 'core' ? agent : null,
          tier,
          depth,
          require_approval: false,
        }),
      }
    ),
  searchEngine: (query: string, tier = 'balanced', depth = 'balanced', max_results = 6) =>
    apiFetch<SearchResponse>('/search', {
      method: 'POST',
      body: JSON.stringify({ query, tier, depth, max_results }),
    }),
  refineOutput: (text: string, action: string, instruction = '', tier = 'balanced') =>
    apiFetch<{ action: string; result: string; tier: string }>('/output/refine', {
      method: 'POST',
      body: JSON.stringify({ text, action, instruction, tier }),
    }),
  submitJob: (task: string, mode: 'task' | 'plan' = 'plan') =>
    apiFetch<JobStatus>('/jobs', {
      method: 'POST',
      body: JSON.stringify({ task, mode }),
    }),
  getJob: (jobId: string) => apiFetch<JobStatus>(`/jobs/${encodeURIComponent(jobId)}`),
  cancelJob: (jobId: string) => apiFetch<JobStatus>(`/jobs/${encodeURIComponent(jobId)}/cancel`, { method: 'POST' }),
  listPlugins: () => apiFetch<{ plugins: PluginInfo[]; count: number }>('/plugins'),
  listTemplates: () => apiFetch<{ templates: WorkflowTemplate[] }>('/templates'),
  saveTemplate: (name: string, task: string, mode: 'task' | 'plan' = 'plan', agentsList: string[] = []) =>
    apiFetch<WorkflowTemplate>('/templates', {
      method: 'POST',
      body: JSON.stringify({ name, task, mode, agents: agentsList }),
    }),
  deleteTemplate: (id: string) =>
    apiFetch<{ deleted: string }>(`/templates/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  listWorkspaceFiles: () => apiFetch<{ files: WorkspaceFileItem[]; count: number }>('/workspace/files'),
  uploadWorkspaceFile: (filename: string, content_b64: string) =>
    apiFetch<{ path: string; bytes: number }>('/workspace/upload', {
      method: 'POST',
      body: JSON.stringify({ filename, content_b64 }),
    }),
  workspaceFileUrl: (path: string, download = false) =>
    `${BASE_URL}/workspace/file?path=${encodeURIComponent(path)}${download ? '&download=true' : ''}`,
  fetchWorkspaceText: async (path: string) => {
    const key = getStoredApiKey();
    const res = await fetch(`${BASE_URL}/workspace/file?path=${encodeURIComponent(path)}`, {
      headers: key ? { 'X-API-Key': key } : undefined,
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.text();
  },
  fetchWorkspaceBlobUrl: async (path: string) => {
    const key = getStoredApiKey();
    const res = await fetch(`${BASE_URL}/workspace/file?path=${encodeURIComponent(path)}`, {
      headers: key ? { 'X-API-Key': key } : undefined,
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  },
  listSchedules: () => apiFetch<{ schedules: ScheduleItem[] }>('/schedules'),
  createSchedule: (name: string, task: string, mode: 'task' | 'plan' = 'plan', cron = 'daily') =>
    apiFetch<ScheduleItem>('/schedules', {
      method: 'POST',
      body: JSON.stringify({ name, task, mode, cron }),
    }),
  runSchedule: (id: string) =>
    apiFetch<Record<string, unknown>>(`/schedules/${encodeURIComponent(id)}/run`, { method: 'POST' }),
  deleteSchedule: (id: string) =>
    apiFetch<{ deleted: string }>(`/schedules/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  triggerWebhook: (hookName: string, body: { task?: string; template_id?: string; mode?: string }) =>
    apiFetch<{ hook: string; job_id: string; status: string; mode: string }>(
      `/webhooks/${encodeURIComponent(hookName)}`,
      { method: 'POST', body: JSON.stringify(body) }
    ),
  getMemoryStats: () => apiFetch<{ total_chunks: number; by_kind: Record<string, number> }>('/memory/stats'),
  searchMemory: (q: string, k = 6) =>
    apiFetch<{ query: string; hits: MemoryHit[] }>(`/memory/search?q=${encodeURIComponent(q)}&k=${k}`),
  getGraph: () => apiFetch<GraphSummary>('/graph'),
  getMetrics: () => apiFetch<MetricsSummary>('/metrics'),
  getTelemetry: () => apiFetch<TelemetrySnapshot>('/telemetry'),
  getNicStatus: () => apiFetch<NICStatus>('/nic/status'),
  getRouterStatus: () => apiFetch<Record<string, unknown>>('/router/status'),
  predictRouter: (task: string) => apiFetch<RouterPrediction>(`/router/predict?task=${encodeURIComponent(task)}`),
  trainRouter: () => apiFetch<Record<string, unknown>>('/router/train', { method: 'POST' }),
  listApprovals: () => apiFetch<ApprovalItem[]>('/approvals'),
  decideApproval: (id: string, approved: boolean, note = '') =>
    apiFetch<ApprovalItem>(`/approvals/${encodeURIComponent(id)}`, {
      method: 'POST',
      body: JSON.stringify({ approved, note }),
    }),
  listAudit: (limit = 40) => apiFetch<{ entries: AuditEntry[] }>(`/admin/audit?limit=${limit}`),
  listRagDocs: (namespace?: string) =>
    apiFetch<{ documents: RAGDocument[]; count: number }>(
      namespace ? `/rag/documents?namespace=${encodeURIComponent(namespace)}` : '/rag/documents'
    ),
  uploadRagDoc: (filename: string, content_b64: string, namespace = 'knowledge_rag') =>
    apiFetch<{ document: RAGDocument; duplicate: boolean }>('/rag/upload', {
      method: 'POST',
      body: JSON.stringify({ filename, content_b64, namespace }),
    }),
  deleteRagDoc: (docId: string) =>
    apiFetch<{ deleted: boolean; doc_id: string }>(`/rag/documents/${encodeURIComponent(docId)}`, {
      method: 'DELETE',
    }),
  searchRag: (query: string, agent_id = 'research', top_k = 5) =>
    apiFetch<RAGSearchResponse>('/rag/search', {
      method: 'POST',
      body: JSON.stringify({ query, agent_id, top_k }),
    }),
  indexProjectRag: () => apiFetch<{ indexed: number; skipped: number }>('/rag/index-project', { method: 'POST' }),
};

export function streamJob(
  jobId: string,
  handlers: {
    onProgress?: (ev: { event?: string; step?: number; agent?: string; task?: string; status?: string; summary?: string }) => void;
    onUpdate?: (job: JobStatus) => void;
    onError?: (err: Error) => void;
  }
): () => void {
  const controller = new AbortController();
  const key = getStoredApiKey();
  (async () => {
    try {
      const res = await fetch(`${BASE_URL}/jobs/${encodeURIComponent(jobId)}/stream`, {
        headers: key ? { 'X-API-Key': key } : undefined,
        signal: controller.signal,
      });
      if (!res.ok || !res.body) {
        throw new Error(`Stream error: HTTP ${res.status}`);
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const chunks = buffer.split('\n\n');
        buffer = chunks.pop() || '';
        for (const chunk of chunks) {
          let eventType = 'message';
          let dataLine = '';
          for (const line of chunk.split('\n')) {
            if (line.startsWith('event:')) eventType = line.slice(6).trim();
            if (line.startsWith('data:')) dataLine += line.slice(5).trim();
          }
          if (!dataLine) continue;
          const parsed = JSON.parse(dataLine);
          if (eventType === 'progress') {
            handlers.onProgress?.(parsed);
          } else {
            handlers.onUpdate?.(parsed as JobStatus);
          }
        }
      }
    } catch (err) {
      if (!controller.signal.aborted) {
        handlers.onError?.(err instanceof Error ? err : new Error(String(err)));
      }
    }
  })();
  return () => controller.abort();
}

export function streamSearch(
  query: string,
  tier = 'balanced',
  depth = 'balanced',
  handlers: {
    onSources?: (sources: SearchSource[]) => void;
    onChunk?: (delta: string) => void;
    onDone?: () => void;
    onError?: (err: Error) => void;
  }
): () => void {
  const controller = new AbortController();
  const key = getStoredApiKey();
  (async () => {
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (key) headers['X-API-Key'] = key;
      const res = await fetch(`${BASE_URL}/search/stream`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ query, tier, depth, max_results: 5 }),
        signal: controller.signal,
      });
      if (res.status === 404) {
        const fallback = await netraApi.searchEngine(query, tier, depth, 5);
        handlers.onSources?.(fallback.sources ?? []);
        if (fallback.answer) handlers.onChunk?.(fallback.answer);
        handlers.onDone?.();
        return;
      }
      if (!res.ok || !res.body) {
        throw new Error(`Stream error: HTTP ${res.status}`);
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const chunks = buffer.split('\n\n');
        buffer = chunks.pop() || '';
        for (const chunk of chunks) {
          let eventType = 'message';
          let dataLine = '';
          for (const line of chunk.split('\n')) {
            if (line.startsWith('event:')) eventType = line.slice(6).trim();
            if (line.startsWith('data:')) dataLine += line.slice(5).trim();
          }
          if (!dataLine) continue;
          const parsed = JSON.parse(dataLine) as { data?: unknown };
          if (eventType === 'sources') {
            handlers.onSources?.((parsed.data as SearchSource[]) ?? []);
          } else if (eventType === 'chunk') {
            if (typeof parsed.data === 'string' && parsed.data.length > 0) {
              handlers.onChunk?.(parsed.data);
            }
          } else if (eventType === 'done') {
            handlers.onDone?.();
            return;
          }
        }
      }
      handlers.onDone?.();
    } catch (err) {
      if (!controller.signal.aborted) {
        handlers.onError?.(err instanceof Error ? err : new Error(String(err)));
      }
    }
  })();
  return () => controller.abort();
}
