import { useEffect, useRef, useState } from 'react';
import { Sparkles, Target, Zap } from 'lucide-react';

type Props = {
  accentColor: string;
  accentRgb: string;
  impulseColor: string;
  impulseRgb: string;
  impulseKind: string;
  impulseKey: number;
  typingPulse: number;
  isTyping: boolean;
  running: boolean;
  pluginsCount: number;
  activeName: string;
  onScorePulse?: () => void;
};

type SynapseNode = {
  angle: number;
  radius: number;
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
  typingPulse,
  isTyping,
  running,
  pluginsCount,
  activeName,
  onScorePulse,
}: Props) {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const [tilt, setTilt] = useState({ rx: 0, ry: 0, gx: 0, gy: 0 });
  const [blinking, setBlinking] = useState(false);
  const [score, setScore] = useState(0);
  const [streak, setStreak] = useState(1);
  const [bestScore, setBestScore] = useState(0);
  const [challengeLeft, setChallengeLeft] = useState<number>(0);

  const accentRgbRef = useRef(accentRgb);
  const accentColorRef = useRef(accentColor);
  const runningRef = useRef(running);
  const shockRef = useRef(0);
  const sparksRef = useRef<Spark[]>([]);
  const nodesRef = useRef<SynapseNode[]>([]);

  useEffect(() => {
    accentRgbRef.current = accentRgb;
    accentColorRef.current = accentColor;
  }, [accentRgb, accentColor]);

  useEffect(() => {
    runningRef.current = running;
  }, [running]);

  // Radial neural shockwave when switching models/agents
  useEffect(() => {
    shockRef.current = 1;
  }, [impulseKey, accentRgb]);

  // Typing in search bar fires micro-synapses inside the eye!
  useEffect(() => {
    if (typingPulse === 0) return;
    const cx = 170;
    const cy = 170;
    for (let i = 0; i < 4; i++) {
      const a = Math.random() * Math.PI * 2;
      const spd = 1.4 + Math.random() * 1.8;
      sparksRef.current.push({
        x: cx + Math.cos(a) * 34,
        y: cy + Math.sin(a) * 34,
        vx: Math.cos(a) * spd,
        vy: Math.sin(a) * spd,
        life: 0.85,
        color: accentColorRef.current,
      });
    }
    shockRef.current = Math.max(shockRef.current, 0.42);
  }, [typingPulse]);

  // Natural autonomous eyelid blink (like the video reference)
  useEffect(() => {
    let timeoutId = 0;
    let closeId = 0;
    function scheduleBlink() {
      const delay = 3600 + Math.random() * 2800;
      timeoutId = window.setTimeout(() => {
        setBlinking(true);
        closeId = window.setTimeout(() => {
          setBlinking(false);
          scheduleBlink();
        }, 190);
      }, delay);
    }
    scheduleBlink();
    return () => {
      window.clearTimeout(timeoutId);
      window.clearTimeout(closeId);
    };
  }, []);

  // Mini-game 20s challenge countdown
  useEffect(() => {
    if (challengeLeft <= 0) return;
    const t = window.setInterval(() => {
      setChallengeLeft((s) => (s <= 1 ? 0 : s - 1));
    }, 1000);
    return () => window.clearInterval(t);
  }, [challengeLeft]);

  // High-DPI Internal Neural Network + Organic Macro Iris Stroma
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const size = 340;
    canvas.width = size * 2;
    canvas.height = size * 2;
    ctx.scale(2, 2);

    const cx = size / 2;
    const cy = size / 2;
    const maxR = size / 2 - 4;

    if (nodesRef.current.length === 0) {
      nodesRef.current = Array.from({ length: 56 }, (_, i) => ({
        angle: (i / 56) * Math.PI * 2 + Math.random() * 0.2,
        radius: 0.32 + Math.random() * 0.59,
        va: (Math.random() - 0.5) * 0.0042,
        vr: (Math.random() - 0.5) * 0.0011,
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

      // Deep 3D spherical iris base gradient
      const bg = ctx.createRadialGradient(cx, cy, maxR * 0.18, cx, cy, maxR);
      bg.addColorStop(0, '#04070b');
      bg.addColorStop(0.38, `rgba(${rgb}, 0.22)`);
      bg.addColorStop(0.75, `rgba(${rgb}, 0.11)`);
      bg.addColorStop(1, '#020406');
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, size, size);

      // 1. Dense macro iris stroma fibers & crypts
      const fiberCount = 160;
      for (let i = 0; i < fiberCount; i++) {
        const a = (i / fiberCount) * Math.PI * 2 + Math.sin(t * 0.00045 + i) * 0.012;
        const inner = maxR * (0.27 + (i % 3) * 0.028);
        const outer = maxR * (0.87 + ((i * 7) % 5) * 0.025);
        const isGold = i % 5 === 0;
        ctx.strokeStyle = isGold
          ? `rgba(238, 192, 92, ${(0.22 + shock * 0.28).toFixed(3)})`
          : `rgba(${rgb}, ${(0.16 + (i % 4) * 0.05 + shock * 0.24).toFixed(3)})`;
        ctx.lineWidth = i % 4 === 0 ? 1.25 : 0.65;
        ctx.beginPath();
        ctx.moveTo(cx + Math.cos(a) * inner, cy + Math.sin(a) * inner);
        const midA = a + Math.sin(i * 1.9 + t * 0.001) * 0.045;
        const midR = (inner + outer) * 0.52;
        ctx.quadraticCurveTo(
          cx + Math.cos(midA) * midR,
          cy + Math.sin(midA) * midR,
          cx + Math.cos(a) * outer,
          cy + Math.sin(a) * outer
        );
        ctx.stroke();
      }

      // 2. Golden collarette ring around pupil
      ctx.strokeStyle = `rgba(246, 200, 102, ${(0.42 + shock * 0.35).toFixed(3)})`;
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      for (let i = 0; i <= 72; i++) {
        const a = (i / 72) * Math.PI * 2;
        const wobble = Math.sin(a * 11 + t * 0.002) * 4.2;
        const r = maxR * 0.4 + wobble;
        const x = cx + Math.cos(a) * r;
        const y = cy + Math.sin(a) * r;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.stroke();

      // 3. Internal glowing Neural Network web
      const nodes = nodesRef.current;
      const speed = (runningRef.current ? 2.4 : 1) + shock * 2.6;
      const coords = nodes.map((n) => {
        n.angle += n.va * speed;
        n.radius += n.vr;
        if (n.radius < 0.32 || n.radius > 0.91) n.vr *= -1;
        return {
          x: cx + Math.cos(n.angle) * (n.radius * maxR),
          y: cy + Math.sin(n.angle) * (n.radius * maxR),
          node: n,
        };
      });

      for (let i = 0; i < coords.length; i++) {
        for (let j = i + 1; j < coords.length; j++) {
          const d = Math.hypot(coords[i].x - coords[j].x, coords[i].y - coords[j].y);
          if (d < 54) {
            const alpha = (1 - d / 54) * (0.45 + shock * 0.45);
            ctx.strokeStyle = `rgba(${rgb}, ${alpha.toFixed(3)})`;
            ctx.lineWidth = 0.9 + shock * 0.75;
            ctx.beginPath();
            ctx.moveTo(coords[i].x, coords[i].y);
            ctx.lineTo(coords[j].x, coords[j].y);
            ctx.stroke();
          }
        }
      }

      for (const c of coords) {
        const pulse = 0.55 + 0.45 * Math.sin(t * 0.004 + c.node.phase);
        if (c.node.isTarget) {
          const tr = 5.4 + pulse * 2.4;
          ctx.fillStyle = 'rgba(255, 218, 118, 0.98)';
          ctx.beginPath();
          ctx.arc(c.x, c.y, tr, 0, Math.PI * 2);
          ctx.fill();

          ctx.strokeStyle = 'rgba(255, 228, 150, 0.8)';
          ctx.lineWidth = 1.3;
          ctx.beginPath();
          ctx.arc(c.x, c.y, tr + 4 + pulse * 2.8, 0, Math.PI * 2);
          ctx.stroke();
        } else {
          ctx.fillStyle = `rgba(${rgb}, ${(0.48 + pulse * 0.5).toFixed(3)})`;
          ctx.beginPath();
          ctx.arc(c.x, c.y, 1.8 + shock * 1.2, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      // 4. Radial neural impulse shockwave
      if (shock > 0.03) {
        const waveR = (1 - shock) * maxR * 1.08;
        ctx.strokeStyle = `rgba(${rgb}, ${(shock * 0.95).toFixed(3)})`;
        ctx.lineWidth = 3 * shock;
        ctx.beginPath();
        ctx.arc(cx, cy, waveR, 0, Math.PI * 2);
        ctx.stroke();
      }

      // 5. Sparks
      sparksRef.current = sparksRef.current.filter((sp) => sp.life > 0.04);
      for (const sp of sparksRef.current) {
        sp.x += sp.vx;
        sp.y += sp.vy;
        sp.life *= 0.9;
        ctx.fillStyle = sp.color;
        ctx.globalAlpha = sp.life;
        ctx.beginPath();
        ctx.arc(sp.x, sp.y, 2.4, 0, Math.PI * 2);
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
    const scaleX = 340 / rect.width;
    const scaleY = 340 / rect.height;
    const x = (e.clientX - rect.left) * scaleX;
    const y = (e.clientY - rect.top) * scaleY;
    const cx = 170;
    const cy = 170;
    const maxR = 166;

    let hitTarget = false;
    for (const n of nodesRef.current) {
      if (!n.isTarget) continue;
      const nx = cx + Math.cos(n.angle) * (n.radius * maxR);
      const ny = cy + Math.sin(n.angle) * (n.radius * maxR);
      if (Math.hypot(x - nx, y - ny) < 26) {
        hitTarget = true;
        n.isTarget = false;
        const nextIdx = Math.floor(Math.random() * nodesRef.current.length);
        nodesRef.current[nextIdx].isTarget = true;
        break;
      }
    }

    for (let i = 0; i < (hitTarget ? 22 : 9); i++) {
      const a = (i / (hitTarget ? 22 : 9)) * Math.PI * 2;
      const spd = (hitTarget ? 3.2 : 1.7) + Math.random() * 2;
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

  // When typing in the search bar, the eye looks down toward the command dock & dilates!
  const effectiveGx = isTyping ? tilt.gx * 0.4 : tilt.gx;
  const effectiveGy = isTyping ? 13 : tilt.gy;
  const effectiveRx = isTyping ? -7 : tilt.rx;
  const effectiveRy = isTyping ? tilt.ry * 0.4 : tilt.ry;
  const pupilScale = running ? 1.18 : isTyping ? 1.14 : 1;

  return (
    <div
      className="iris-panel iris-panel-hero tilt-3d"
      style={{
        transform: `perspective(1200px) rotateX(${effectiveRx.toFixed(2)}deg) rotateY(${effectiveRy.toFixed(2)}deg)`,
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
            <i /> {running ? 'PROCESSING' : isTyping ? 'LISTENING' : 'LIVE LINK'}
          </span>
        </div>
      </div>

      <div
        ref={stageRef}
        className={`iris-stage iris-stage-lg ${running ? 'is-running' : ''} ${blinking ? 'is-blinking' : ''} impulse-${impulseKind}`}
        style={{ '--impulse-color': impulseColor, '--impulse-rgb': impulseRgb } as React.CSSProperties}
        onMouseMove={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const nx = (e.clientX - rect.left) / rect.width - 0.5;
          const ny = (e.clientY - rect.top) / rect.height - 0.5;
          setTilt({
            rx: -ny * 13,
            ry: nx * 15,
            gx: nx * 22,
            gy: ny * 22,
          });
        }}
        onMouseLeave={() => setTilt({ rx: 0, ry: 0, gx: 0, gy: 0 })}
        onDoubleClick={() => {
          setBlinking(true);
          window.setTimeout(() => setBlinking(false), 200);
        }}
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

        <div className="iris-eye iris-3d-layer iris-eye-lg">
          <canvas
            ref={canvasRef}
            className="iris-neural-canvas"
            onClick={handleCanvasClick}
            title="Click glowing gold synapses to score! Double-click stage to blink."
          />
          <div className="iris-dome-gloss" />
          <div className="iris-ring ring-outer" />
          <div className="iris-ring ring-inner" />
          <div
            className="iris-pupil iris-pupil-lg"
            style={{
              transform: `translate3d(${effectiveGx.toFixed(1)}px, ${effectiveGy.toFixed(1)}px, 34px) scale(${pupilScale})`,
            }}
          >
            <div className="pupil-glint" />
          </div>
          <div className="iris-scan" />
          <div className="eyelid eyelid-top" />
          <div className="eyelid eyelid-bottom" />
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
              : isTyping
                ? 'Eye locked onto your directive — neural pathways priming…'
                : 'Click glowing gold nodes inside the iris or switch agents to fire a neural impulse.'}
          </p>
        </div>
        <div className="iris-state">
          <Sparkles size={12} /> {running ? 'EXECUTING' : isTyping ? 'TRACKING' : 'READY'}
        </div>
      </div>
    </div>
  );
}
