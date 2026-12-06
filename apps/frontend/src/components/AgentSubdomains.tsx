import { ArrowUpRight, Puzzle, Sparkles } from 'lucide-react';
import type { AgentId, PluginInfo } from '../lib/netra';

type Props = {
  activeAgent: AgentId | 'core';
  plugins: PluginInfo[];
  selectedPlugin: string | null;
  onSelectPlugin: (name: string | null) => void;
  onPickPrompt: (prompt: string, targetAgent: string) => void;
};

export function AgentSubdomains({
  activeAgent,
  plugins,
  selectedPlugin,
  onSelectPlugin,
  onPickPrompt,
}: Props) {
  const filtered =
    activeAgent === 'core'
      ? plugins
      : plugins.filter((p) => (p.parent || '').toLowerCase() === activeAgent);

  if (filtered.length === 0) return null;

  return (
    <section className="subdomain-section">
      <div className="section-heading">
        <div>
          <div className="eyebrow">
            02B / {activeAgent === 'core' ? 'ALL ECOSYSTEM SUB-DOMAINS' : `${activeAgent.toUpperCase()} SUB-DOMAINS & PLUGINS`}
          </div>
          <h2>
            Specialized extensions. <span>{filtered.length} loaded</span>
          </h2>
        </div>
        {selectedPlugin && (
          <button className="text-link" onClick={() => onSelectPlugin(null)}>
            CLEAR SUB-AGENT
          </button>
        )}
      </div>

      <div className="subdomain-grid">
        {filtered.map((p) => {
          const isSelected = selectedPlugin === p.name;
          return (
            <div
              key={p.name}
              className={`subdomain-card ${isSelected ? 'subdomain-selected' : ''}`}
              onClick={() => onSelectPlugin(isSelected ? null : p.name)}
            >
              <div className="subdomain-head">
                <span className="subdomain-badge">
                  <Puzzle size={12} /> {p.parent ? `${p.parent.toUpperCase()} / ` : ''}
                  {p.name.toUpperCase()}
                </span>
                <span className="subdomain-tools">{p.tools.length} tools</span>
              </div>
              <b>{p.label}</b>
              <p>{p.description}</p>
              {p.chips.length > 0 && (
                <div className="chip-row" onClick={(e) => e.stopPropagation()}>
                  {p.chips.slice(0, 3).map((chip) => (
                    <button
                      key={chip}
                      className="prompt-chip"
                      onClick={() => onPickPrompt(chip, p.name)}
                    >
                      <Sparkles size={10} />
                      <span>{chip}</span>
                      <ArrowUpRight size={10} />
                    </button>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
