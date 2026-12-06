import { motion } from 'framer-motion';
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
  { id: 'chat', label: 'Smart Chat', subtitle: 'Auto-routes best agent', agent: null, color: '#00d9ff', icon: MessageSquare },
  { id: 'research', label: 'Web Research', subtitle: 'Live web, arXiv & facts', agent: 'research', color: '#60a5fa', icon: Cpu },
  { id: 'code', label: 'Code & Files', subtitle: 'Write, edit & run Python', agent: 'code', color: '#f59e0b', icon: Code2 },
  { id: 'analysis', label: 'Data & Charts', subtitle: 'CSVs, stats & visuals', agent: 'data', color: '#a855f7', icon: BarChart3 },
  { id: 'vision', label: 'Vision', subtitle: 'Analyze images & plots', agent: 'vision', color: '#c084fc', icon: Eye },
  { id: 'knowledge', label: 'Knowledge Graph', subtitle: 'Entities & relationships', agent: 'research', color: '#38bdf8', icon: BookOpen },
  { id: 'memory', label: 'Saved Memory', subtitle: 'Search past context', agent: null, color: '#34d399', icon: Layers3 },
  { id: 'automation', label: 'Automations', subtitle: 'Schedules & webhooks', agent: null, color: '#fbbf24', icon: CalendarClock },
  { id: 'system', label: 'Security & Admin', subtitle: 'Approvals, audit & router', agent: 'security', color: '#f472b6', icon: Activity },
];

type Props = {
  activeModule: ModuleId;
  onSelectModule: (mod: ModuleDef) => void;
};

export function ModuleNav({ activeModule, onSelectModule }: Props) {
  return (
    <aside className="hud-left-nav hud-fade" aria-label="AI Modules">
      <div className="hud-section-label">SPECIALIST MODELS</div>
      <div className="hud-nav-list">
        {NETRA_MODULES.map((mod) => {
          const Icon = mod.icon;
          const active = activeModule === mod.id;
          return (
            <motion.button
              key={mod.id}
              whileHover={{ x: 4, scale: 1.015 }}
              whileTap={{ scale: 0.985 }}
              className={`hud-nav-item ${active ? 'is-active' : ''}`}
              style={{ '--mod-color': mod.color } as React.CSSProperties}
              onClick={() => onSelectModule(mod)}
            >
              {active && <motion.span layoutId="active-module-rail" className="hud-nav-rail" />}
              <span className="hud-nav-icon">
                <Icon size={15} />
              </span>
              <span className="hud-nav-text">
                <b>{mod.label}</b>
                <small>{mod.subtitle}</small>
              </span>
            </motion.button>
          );
        })}
      </div>
    </aside>
  );
}
