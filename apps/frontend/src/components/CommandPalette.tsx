import { useEffect, useMemo, useState } from 'react';
import { ArrowUpRight, Command, Search, X } from 'lucide-react';
import { agents, type AgentId, type PluginInfo, type WorkflowTemplate } from '../lib/netra';

type Props = {
  open: boolean;
  onClose: () => void;
  plugins: PluginInfo[];
  templates: WorkflowTemplate[];
  onNavigate: (view: 'overview' | 'agents' | 'workspace' | 'memory' | 'automations' | 'systems') => void;
  onSelectAgent: (id: AgentId | 'core', pluginName?: string | null) => void;
  onRunTemplate: (tpl: WorkflowTemplate) => void;
};

export function CommandPalette({
  open,
  onClose,
  plugins,
  templates,
  onNavigate,
  onSelectAgent,
  onRunTemplate,
}: Props) {
  const [q, setQ] = useState('');

  useEffect(() => {
    if (!open) setQ('');
  }, [open]);

  const items = useMemo(() => {
    const query = q.trim().toLowerCase();
    const list: Array<{ id: string; group: string; title: string; subtitle: string; run: () => void }> = [
      { id: 'v-overview', group: 'VIEW', title: 'Overview', subtitle: 'Perception Core & Signal', run: () => onNavigate('overview') },
      { id: 'v-agents', group: 'VIEW', title: 'Agent Field', subtitle: '8 Core Agents & Sub-domains', run: () => onNavigate('agents') },
      { id: 'v-workspace', group: 'VIEW', title: 'Workspace', subtitle: 'Pipeline, Templates & Files', run: () => onNavigate('workspace') },
      { id: 'v-memory', group: 'VIEW', title: 'Memory', subtitle: 'Hybrid RAG & Knowledge Graph', run: () => onNavigate('memory') },
      { id: 'v-automations', group: 'VIEW', title: 'Automations', subtitle: 'Schedules & Webhook Builder', run: () => onNavigate('automations') },
      { id: 'v-systems', group: 'VIEW', title: 'Systems', subtitle: 'Neural Router, Approvals & Audit', run: () => onNavigate('systems') },
      ...agents.map((a) => ({
        id: `ag-${a.id}`,
        group: 'AGENT',
        title: a.name,
        subtitle: a.role,
        run: () => {
          onSelectAgent(a.id, null);
          onNavigate('agents');
        },
      })),
      ...plugins.map((p) => ({
        id: `pl-${p.name}`,
        group: 'PLUGIN',
        title: p.label,
        subtitle: p.description,
        run: () => {
          const parent = agents.some((a) => a.id === p.parent) ? (p.parent as AgentId) : 'core';
          onSelectAgent(parent, p.name);
          onNavigate('workspace');
        },
      })),
      ...templates.map((t) => ({
        id: `tp-${t.template_id}`,
        group: 'TEMPLATE',
        title: t.name,
        subtitle: t.task,
        run: () => onRunTemplate(t),
      })),
    ];
    if (!query) return list.slice(0, 12);
    return list
      .filter((x) => x.title.toLowerCase().includes(query) || x.subtitle.toLowerCase().includes(query) || x.group.toLowerCase().includes(query))
      .slice(0, 12);
  }, [q, plugins, templates, onNavigate, onSelectAgent, onRunTemplate]);

  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card palette-card" onClick={(e) => e.stopPropagation()}>
        <div className="palette-input-row">
          <Search size={15} />
          <input
            autoFocus
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Jump to view, agent, sub-domain, or workflow template…"
            onKeyDown={(e) => {
              if (e.key === 'Escape') onClose();
              if (e.key === 'Enter' && items[0]) {
                items[0].run();
                onClose();
              }
            }}
          />
          <button className="icon-button" onClick={onClose} aria-label="Close palette">
            <X size={15} />
          </button>
        </div>
        <div className="palette-list">
          {items.map((item) => (
            <button
              key={item.id}
              className="palette-item"
              onClick={() => {
                item.run();
                onClose();
              }}
            >
              <span className="palette-group">{item.group}</span>
              <span className="palette-text">
                <b>{item.title}</b>
                <small>{item.subtitle}</small>
              </span>
              <ArrowUpRight size={13} />
            </button>
          ))}
          {items.length === 0 && <div className="empty-state">No matching commands.</div>}
        </div>
        <div className="palette-foot">
          <span>
            <Command size={11} /> K to toggle · Enter to run
          </span>
        </div>
      </div>
    </div>
  );
}
