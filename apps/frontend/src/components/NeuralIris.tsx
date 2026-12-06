import { useEffect, useRef, useState } from 'react';
import { Sparkles, Target, Zap } from 'lucide-react';

type Props = {
  accentColor: string;
  accentRgb: string;
  impulseColor: string;
  impulseRgb: string;
  impulseKind: string;
  impulseKey: number;
  running: boolean;
  pluginsCount: number;
  activeName: string;
  onScorePulse?: () => void;
};

type SynapseNode = {
  angle: number;
  radius: number; // 0.34 .. 0.92 of iris radius
  va: number;
  vr: number;
  phase: number;
  isTarget?: boolean;
};

type Spark = {
  x: number;
  y: number;
  vx: number;
  vy: number;
  life: number;
  color: string;
};

export function NeuralIris({
  accentColor,
  accentRgb,
  impulseColor,
  impulseRgb,
  impulseKind,
  impulseKey,
  running,
  pluginsCount,
  activeName,
  onScorePulse,
}: Props) {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const [tilt, setTilt] = useState({ rx: 0, ry: 0, gx: 0, gy: 0 });
  const [score, setScore] = useState(0);
  const [streak, setStreak] = useState(1);
  const [bestScore, setBestScore] = useState(0);
  const [challengeLeft, setChallengeLeft] = useState<number>(0);

  const accentRgbRef = useRef(accentRgb);
  const runningRef = useRef(running);
  const shockRef = useRef(0);
  const sparksRef = useRef<Spark[]>([]);
  const nodesRef = useRef<SynapseNode[]>([]);

  useEffect(() => {
    accentRgbRef.current = accentRgb;
  }, [accentRgb]);

  useEffect(() => {
    runningRef.current = running;
  }, [running]);

  // Trigger radial neural shockwave whenever model/agent switches or impulse fires
  useEffect(() => {
    shockRef.current = 1;
  }, [impulseKey, accentRgb]);

  // Mini-game 20s challenge countdown
  useEffect(() => {
    if (challengeLeft <= 0) return;
    const t = window.setInterval(() => {
      setChallengeLeft((s) => (s <= 1 ? 0 : s - 1));
    }, 1000);
    return () => window.clearInterval(t);
  }, [challengeLeft]);

  // Internal Neural Network + Organic Iris Fibers Canvas
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const size = 260;
    canvas.width = size * 2;
    canvas.height = size * 2;
    ctx.scale(2, 2);

    const cx = size / 2;
    const cy = size / 2;
    const maxR = size / 2 - 4;

    if (nodesRef.current.length === 0) {
      nodesRef.current = Array.from({ length: 42 }, (_, i) => ({
        angle: (i / 42) * Math.PI * 2 + Math.random() * 0.25,
        radius: 0.34 + Math.random() * 0.56,
        va: (Math.random() - 0.5) * 0.0045,
        vr: (Math.random() - 0.5) * 0.0012,
        phase: Math.random() * Math.PI * 2,
        isTarget: i % 14 === 0,
      }));
    }

    let raf = 0;

    function draw(t: number) {
      if (!ctx) return;
      ctx.clearRect(0, 0, size, size);

      const rgb = accentRgbRef.current;
      const shock = shockRef.current;
      shockRef.current = Math.max(0, shock * 0.945);

      ctx.save();
      ctx.beginPath();
      ctx.arc(cx, cy, maxR, 0, Math.PI * 2);
      ctx.clip();

      // 1. Deep organic iris stroma radial fibers (inspired by macro iris reference)
      const fiberCount = 120;
      for (let i = 0; i < fiberCount; i++) {
        const a = (i / fiberCount) * Math.PI * 2 + Math.sin(t * 0.0005 + i) * 0.01;
        const inner = maxR * (0.28 + (i % 3) * 0.03);
        const outer = maxR * (0.88 + ((i * 7) % 5) * 0.025);
        const isGold = i % 5 === 0;
        ctx.strokeStyle = isGold
          ? `rgba(235, 190, 95, ${(0.18 + shock * 0.25).toFixed(3)})`
          : `rgba(${rgb}, ${(0.14 + (i % 4) * 0.04 + shock * 0.2).toFixed(3)})`;
        ctx.lineWidth = i % 4 === 0 ? 1.1 : 0.6;
        ctx.beginPath();
        ctx.moveTo(cx + Math.cos(a) * inner, cy + Math.sin(a) * inner);
        const midA = a + Math.sin(i * 1.7 + t * 0.001) * 0.04;
        const midR = (inner + outer) * 0.52;
        ctx.quadraticCurveTo(
          cx + Math.cos(midA) * midR,
          cy + Math.sin(midA) * midR,
          cx + Math.cos(a) * outer,
          cy + Math.sin(a) * outer
        );
        ctx.stroke();
      }

      // 2. Golden/amber collarette ring around the pupil
      ctx.strokeStyle = `rgba(242, 196, 100, ${(0.36 + shock * 0.35).toFixed(3)})`;
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      for (let i = 0; i <= 64; i++) {
        const a = (i / 64) * Math.PI * 2;
        const wobble = Math.sin(a * 9 + t * 0.002) * 3.5;
        const r = maxR * 0.42 + wobble;
        const x = cx + Math.cos(a) * r;
        const y = cy + Math.sin(a) * r;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.stroke();

      // 3. Update & draw internal Neural Network web inside the iris
      const nodes = nodesRef.current;
      const speed = (runningRef.current ? 2.2 : 1) + shock * 2.4;
      const coords = nodes.map((n) => {
        n.angle += n.va * speed;
        n.radius += n.vr;
        if (n.radius < 0.34 || n.radius > 0.91) n.vr *= -1;
        return {
          x: cx + Math.cos(n.angle) * (n.radius * maxR),
          y: cy + Math.sin(n.angle) * (n.radius * maxR),
          node: n,
        };
      });

      for (let i = 0; i < coords.length; i++) {
        for (let j = i + 1; j < coords.length; j++) {
          const d = Math.hypot(coords[i].x - coords[j].x, coords[i].y - coords[j].y);
          if (d < 46) {
            const alpha = (1 - d / 46) * (0.42 + shock * 0.45);
            ctx.strokeStyle = `rgba(${rgb}, ${alpha.toFixed(3)})`;
            ctx.lineWidth = 0.85 + shock * 0.7;
            ctx.beginPath();
            ctx.moveTo(coords[i].x, coords[i].y);
            ctx.lineTo(coords[j].x, coords[j].y);
            ctx.stroke();
          }
        }
      }

      // Draw neuron nodes + interactive mini-game targets
      for (const c of coords) {
        const pulse = 0.55 + 0.45 * Math.sin(t * 0.004 + c.node.phase);
        if (c.node.isTarget) {
          const tr = 4.6 + pulse * 2.2;
          ctx.fillStyle = 'rgba(255, 214, 112, 0.95)';
          ctx.beginPath();
          ctx.arc(c.x, c.y, tr, 0, Math.PI * 2);
          ctx.fill();

          ctx.strokeStyle = 'rgba(255, 225, 145, 0.75)';
          ctx.lineWidth = 1.2;
          ctx.beginPath();
          ctx.arc(c.x, c.y, tr + 3.5 + pulse * 2.5, 0, Math.PI * 2);
          ctx.stroke();
        } else {
          ctx.fillStyle = `rgba(${rgb}, ${(0.45 + pulse * 0.5).toFixed(3)})`;
          ctx.beginPath();
          ctx.arc(c.x, c.y, 1.6 + shock * 1.1, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      // 4. Radial neural impulse shockwave ring when switching models/agents
      if (shock > 0.03) {
        const waveR = (1 - shock) * maxR * 1.05;
        ctx.strokeStyle = `rgba(${rgb}, ${(shock * 0.9).toFixed(3)})`;
        ctx.lineWidth = 2.6 * shock;
        ctx.beginPath();
        ctx.arc(cx, cy, waveR, 0, Math.PI * 2);
        ctx.stroke();
      }

      // 5. Mini-game click sparks
      sparksRef.current = sparksRef.current.filter((sp) => sp.life > 0.04);
      for (const sp of sparksRef.current) {
        sp.x += sp.vx;
        sp.y += sp.vy;
        sp.life *= 0.9;
        ctx.fillStyle = sp.color;
        ctx.globalAlpha = sp.life;
        ctx.beginPath();
        ctx.arc(sp.x, sp.y, 2.2, 0, Math.PI * 2);
        ctx.fill();
        ctx.globalAlpha = 1;
      }

      ctx.restore();
      raf = requestAnimationFrame(draw);
    }

    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, []);

  function handleCanvasClick(e: React.MouseEvent<HTMLCanvasElement>) {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const scaleX = 260 / rect.width;
    const scaleY = 260 / rect.height;
    const x = (e.clientX - rect.left) * scaleX;
    const y = (e.clientY - rect.top) * scaleY;
    const cx = 130;
    const cy = 130;
    const maxR = 126;

    // Check if user hit any glowing gold target node inside the eye
    let hitTarget = false;
    for (const n of nodesRef.current) {
      if (!n.isTarget) continue;
      const nx = cx + Math.cos(n.angle) * (n.radius * maxR);
      const ny = cy + Math.sin(n.angle) * (n.radius * maxR);
      if (Math.hypot(x - nx, y - ny) < 22) {
        hitTarget = true;
        n.isTarget = false;
        // Respawn a new target elsewhere on the iris web
        const nextIdx = Math.floor(Math.random() * nodesRef.current.length);
        nodesRef.current[nextIdx].isTarget = true;
        break;
      }
    }

    // Spawn burst sparks at click point
    for (let i = 0; i < (hitTarget ? 18 : 8); i++) {
      const a = (i / (hitTarget ? 18 : 8)) * Math.PI * 2;
      const spd = (hitTarget ? 2.8 : 1.5) + Math.random() * 1.8;
      sparksRef.current.push({
        x,
        y,
        vx: Math.cos(a) * spd,
        vy: Math.sin(a) * spd,
        life: 1,
        color: hitTarget ? '#ffd978' : accentColor,
      });
    }

    shockRef.current = 1;
    if (hitTarget) {
      const gained = 10 * streak;
      setScore((s) => {
        const next = s + gained;
        setBestScore((b) => Math.max(b, next));
        return next;
      });
      setStreak((st) => Math.min(8, st + 1));
    } else {
      setStreak(1);
    }
    onScorePulse?.();
  }

  function startChallenge() {
    setScore(0);
    setStreak(1);
    setChallengeLeft(20);
    shockRef.current = 1;
  }

  return (
    <div
      className="iris-panel tilt-3d"
      style={{
        transform: `perspective(1100px) rotateX(${tilt.rx.toFixed(2)}deg) rotateY(${tilt.ry.toFixed(2)}deg)`,
      }}
    >
      <div className="panel-topline">
        <span>01 / PERCEPTION CORE</span>
        <div className="iris-game-hud">
          <span className="hud-pill">
            <Target size={11} /> {score} PTS · x{streak}
          </span>
          {bestScore > 0 && <span className="hud-pill muted-pill">BEST {bestScore}</span>}
          <button className="hud-btn" onClick={startChallenge} title="20s Synapse Reflex Challenge">
            <Zap size={11} /> {challengeLeft > 0 ? `${challengeLeft}s` : '20S GAME'}
          </button>
          <span className="panel-live">
            <i /> {running ? 'PROCESSING' : 'LIVE LINK'}
          </span>
        </div>
      </div>

      <div
        ref={stageRef}
        className={`iris-stage ${running ? 'is-running' : ''} impulse-${impulseKind}`}
        style={{ '--impulse-color': impulseColor, '--impulse-rgb': impulseRgb } as React.CSSProperties}
        onMouseMove={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const nx = (e.clientX - rect.left) / rect.width - 0.5;
          const ny = (e.clientY - rect.top) / rect.height - 0.5;
          setTilt({
            rx: -ny * 10,
            ry: nx * 12,
            gx: nx * 18,
            gy: ny * 18,
          });
        }}
        onMouseLeave={() => setTilt({ rx: 0, ry: 0, gx: 0, gy: 0 })}
      >
        <div className="orbit orbit-a" />
        <div className="orbit orbit-b" />
        <div className="orbit orbit-c" />
        <div className="orbit-tick tick-one" />
        <div className="orbit-tick tick-two" />
        <div className="orbit-tick tick-three" />
        <div className="orbit-tick tick-four" />
        <div className="iris-halo" />

        <div className="neural-burst" key={impulseKey} aria-hidden="true">
          {Array.from({ length: 12 }, (_, i) => (
            <i
              key={i}
              style={{ '--ray': `${i * 30}deg`, '--delay': `${(i % 4) * 55}ms` } as React.CSSProperties}
            />
          ))}
        </div>

        <div className="iris-eye iris-3d-layer">
          <canvas
            ref={canvasRef}
            className="iris-neural-canvas"
            onClick={handleCanvasClick}
            title="Click glowing gold synapses to score!"
          />
          <div className="iris-ring ring-outer" />
          <div className="iris-ring ring-inner" />
          <div
            className="iris-pupil"
            style={{ transform: `translate3d(${tilt.gx.toFixed(1)}px, ${tilt.gy.toFixed(1)}px, 28px)` }}
          >
            <div className="pupil-glint" />
          </div>
          <div className="iris-scan" />
        </div>

        <div className="impulse-wave wave-one" key={`w1-${impulseKey}`} />
        <div className="impulse-wave wave-two" key={`w2-${impulseKey}`} />
        <div className="impulse-wave wave-three" key={`w3-${impulseKey}`} />
        <div className="crosshair crosshair-h" />
        <div className="crosshair crosshair-v" />

        <div className="iris-label label-left">
          <span>SYNAPSE GAME</span>
          <b>CLICK GOLD NODES</b>
        </div>
        <div className="iris-label label-right">
          <span>PLUGINS · FOCUS</span>
          <b>
            {pluginsCount} · {activeName.toUpperCase()}
          </b>
        </div>
      </div>

      <div className="iris-caption">
        <div>
          <span className="micro-label">CENTRAL ORCHESTRATOR</span>
          <h2>{activeName}</h2>
          <p>
            {challengeLeft > 0
              ? `Synapse Challenge active (${challengeLeft}s left) — hit the golden neural nodes!`
              : 'Click glowing gold nodes inside the iris or switch agents to fire a neural impulse.'}
          </p>
        </div>
        <div className="iris-state">
          <Sparkles size={12} /> {running ? 'EXECUTING' : 'READY'}
        </div>
      </div>
    </div>
  );
}
