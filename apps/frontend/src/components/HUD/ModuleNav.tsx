import {
  Activity,
  BarChart3,
  BookOpen,
  CalendarClock,
  Code2,
  Cpu,
  Eye,
  Layers3,
  MessageSquare,
} from 'lucide-react';
import type { ModuleId } from '../../engine/StateManager';

export type ModuleDef = {
  id: ModuleId;
  label: string;
  subtitle: string;
  agent: string | null;
  color: string;
  icon: typeof MessageSquare;
};

export const NETRA_MODULES: ModuleDef[] = [
  { id: 'chat', label: 'Chat', subtitle: 'Core Orchestrator', agent: null, color: '#00d9ff', icon: MessageSquare },
  { id: 'knowledge', label: 'Knowledge Engine', subtitle: 'Graph & Corpus', agent: 'research', color: '#38bdf8', icon: BookOpen },
  { id: 'analysis', label: 'Analysis', subtitle: 'Data & Metrics', agent: 'data', color: '#a855f7', icon: BarChart3 },
  { id: 'automation', label: 'Automation', subtitle: 'Schedules & Hooks', agent: null, color: '#fbbf24', icon: CalendarClock },
  { id: 'vision', label: 'Vision', subtitle: 'Visual Perception', agent: 'vision', color: '#c084fc', icon: Eye },
  { id: 'code', label: 'Code Assistant', subtitle: 'Build & Debug', agent: 'code', color: '#f59e0b', icon: Code2 },
  { id: 'research', label: 'Research', subtitle: 'Deep Discovery', agent: 'research', color: '#60a5fa', icon: Cpu },
  { id: 'memory', label: 'Memory', subtitle: 'Vector & Graph', agent: null, color: '#34d399', icon: Layers3 },
  { id: 'system', label: 'System', subtitle: 'Router & Security', agent: 'security', color: '#f472b6', icon: Activity },
];

type Props = {
  activeModule: ModuleId;
  onSelectModule: (mod: ModuleDef) => void;
};

export function ModuleNav({ activeModule, onSelectModule }: Props) {
  return (
    <aside className="hud-left-nav hud-fade" aria-label="AI Modules">
      <div className="hud-section-label">MODULES</div>
      <div className="hud-nav-list">
        {NETRA_MODULES.map((mod) => {
          const Icon = mod.icon;
          const active = activeModule === mod.id;
          return (
            <button
              key={mod.id}
              className={`hud-nav-item ${active ? 'is-active' : ''}`}
              style={{ '--mod-color': mod.color } as React.CSSProperties}
              onClick={() => onSelectModule(mod)}
            >
              <span className="hud-nav-icon">
                <Icon size={15} />
              </span>
              <span className="hud-nav-text">
                <b>{mod.label}</b>
                <small>{mod.subtitle}</small>
              </span>
            </button>
          );
        })}
      </div>
    </aside>
  );
}
