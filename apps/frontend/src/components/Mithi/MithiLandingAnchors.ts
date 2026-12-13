import type { MithiAnchorCategory, MithiLandingAnchor } from '../../types/mithi';

const SPRITE_HALF_W = 34;

function clampToViewport(x: number, y: number): { x: number; y: number } {
  const vw = typeof window !== 'undefined' ? window.innerWidth : 1280;
  const vh = typeof window !== 'undefined' ? window.innerHeight : 720;
  return {
    x: Math.max(46, Math.min(vw - 46, x)),
    y: Math.max(54, Math.min(vh - 38, y)),
  };
}

/**
 * Dynamically scans NETRA's live HUD DOM elements to discover safe perching
 * ledges (CommandBar, Specialist Models, TopBar, ActivityPanel, Eye perimeter)
 * without covering text or interactive buttons.
 */
export class MithiLandingAnchors {
  public scan(): MithiLandingAnchor[] {
    if (typeof document === 'undefined' || typeof window === 'undefined') {
      return [{ id: 'fallback', label: 'Workspace', category: 'viewport', x: 640, y: 360 }];
    }

    const anchors: MithiLandingAnchor[] = [];
    const vw = window.innerWidth;
    const vh = window.innerHeight;

    // 1. Search / Command Bar top edge
    const cmdBar = document.querySelector('.hud-command-bar');
    if (cmdBar) {
      const r = cmdBar.getBoundingClientRect();
      if (r.width > 120 && r.top > 70) {
        const y = r.top - 10;
        anchors.push({
          id: 'command-bar-left',
          label: 'Search Bar',
          category: 'command_bar',
          x: r.left + Math.min(110, r.width * 0.22),
          y,
          walkMinX: r.left + SPRITE_HALF_W,
          walkMaxX: r.right - SPRITE_HALF_W,
        });
        anchors.push({
          id: 'command-bar-right',
          label: 'Command Dock',
          category: 'command_bar',
          x: r.right - Math.min(120, r.width * 0.22),
          y,
          walkMinX: r.left + SPRITE_HALF_W,
          walkMaxX: r.right - SPRITE_HALF_W,
        });
      }
    }

    // 2. Specialist Models panel top edge & active item
    const leftNav = document.querySelector('.hud-left-nav');
    if (leftNav) {
      const r = leftNav.getBoundingClientRect();
      if (r.width > 60 && r.top > 60) {
        anchors.push({
          id: 'specialist-top',
          label: 'Specialist Models',
          category: 'specialist',
          x: r.left + r.width * 0.55,
          y: r.top - 10,
          walkMinX: r.left + SPRITE_HALF_W,
          walkMaxX: r.right - SPRITE_HALF_W,
        });
      }
    }

    const activeSpecialist = document.querySelector('.hud-nav-item.is-active');
    if (activeSpecialist) {
      const r = activeSpecialist.getBoundingClientRect();
      if (r.width > 40) {
        anchors.push({
          id: 'specialist-active',
          label: 'Active Specialist',
          category: 'specialist',
          x: Math.min(vw - 50, r.right + 18),
          y: r.top + r.height * 0.55,
        });
      }
    }

    // 3. Activity / Results Panel top edge
    const activity = document.querySelector('.hud-compact-dock, .hud-right-panel');
    if (activity) {
      const r = activity.getBoundingClientRect();
      if (r.width > 60 && r.top > 70) {
        anchors.push({
          id: 'activity-edge',
          label: 'Results Panel',
          category: 'activity',
          x: r.left + r.width * 0.5,
          y: r.top - 10,
          walkMinX: r.left + SPRITE_HALF_W,
          walkMaxX: r.right - SPRITE_HALF_W,
        });
      }
    }

    // 4. TopBar edge (rest near status/clock)
    const topBar = document.querySelector('.hud-topbar');
    if (topBar) {
      const r = topBar.getBoundingClientRect();
      if (r.width > 200) {
        anchors.push({
          id: 'topbar-ledge',
          label: 'Top Status Bar',
          category: 'topbar',
          x: r.left + r.width * 0.34,
          y: r.bottom + 34,
        });
      }
    }

    // 5. NETRA Eye perimeter perches (upper-right & lower-left orbital rim, never blocking center pupil)
    const eyeRadius = Math.min(vw, vh) * 0.25;
    const eyePerches: Array<{ id: string; x: number; y: number }> = [
      { id: 'eye-upper-right', x: vw * 0.5 + eyeRadius * 0.85, y: vh * 0.48 - eyeRadius * 0.72 },
      { id: 'eye-upper-left', x: vw * 0.5 - eyeRadius * 0.85, y: vh * 0.48 - eyeRadius * 0.72 },
      { id: 'eye-lower-right', x: vw * 0.5 + eyeRadius * 0.9, y: vh * 0.52 + eyeRadius * 0.62 },
    ];
    eyePerches.forEach((p) => {
      const clamped = clampToViewport(p.x, p.y);
      anchors.push({
        id: p.id,
        label: 'NETRA Eye Rim',
        category: 'eye_edge',
        x: clamped.x,
        y: clamped.y,
      });
    });

    if (anchors.length === 0) {
      anchors.push({
        id: 'default-perch',
        label: 'Interface',
        category: 'viewport',
        x: vw * 0.72,
        y: vh * 0.72,
      });
    }

    return anchors;
  }

  public pickByCategory(
    category: MithiAnchorCategory,
    excludeId?: string | null,
  ): MithiLandingAnchor | null {
    const all = this.scan();
    const filtered = all.filter((a) => a.category === category && a.id !== excludeId);
    const pool = filtered.length > 0 ? filtered : all.filter((a) => a.category === category);
    if (pool.length === 0) return all[0] ?? null;
    return pool[Math.floor(Math.random() * pool.length)];
  }

  public pickRandom(excludeId?: string | null): MithiLandingAnchor {
    const all = this.scan();
    const pool = all.filter((a) => a.id !== excludeId);
    const list = pool.length > 0 ? pool : all;
    return list[Math.floor(Math.random() * list.length)];
  }

  public findNearest(x: number, y: number): MithiLandingAnchor {
    const all = this.scan();
    let best = all[0];
    let bestDist = Infinity;
    for (const a of all) {
      const d = Math.hypot(a.x - x, a.y - y);
      if (d < bestDist) {
        bestDist = d;
        best = a;
      }
    }
    return best;
  }
}
