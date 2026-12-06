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

type Tendril = {
  baseAngle: number;
  seed: number;
  width: number;
  isGoldArc: boolean;
  isTargetArc: boolean;
  energy: number;
};

type SurgeArc = {
  angle: number;
  life: number;
  gold: boolean;
};

export function NeuralIris({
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
  const [score, setScore] = useState(0);
  const [streak, setStreak] = useState(1);
  const [bestScore, setBestScore] = useState(0);
  const [challengeLeft, setChallengeLeft] = useState<number>(0);

  const accentRgbRef = useRef(accentRgb);
  const runningRef = useRef(running);
  const shockRef = useRef(0);
  const tendrilsRef = useRef<Tendril[]>([]);
  const surgesRef = useRef<SurgeArc[]>([]);

  useEffect(() => {
    accentRgbRef.current = accentRgb;
  }, [accentRgb]);

  useEffect(() => {
    runningRef.current = running;
  }, [running]);

  // Radial neural impulse surge when switching models/agents
  useEffect(() => {
    shockRef.current = 1;
    for (const td of tendrilsRef.current) {
      td.energy = 1;
    }
  }, [impulseKey, accentRgb]);

  // Typing in search bar sends electric tendril surges inside the iris
  useEffect(() => {
    if (typingPulse === 0) return;
    surgesRef.current.push({
      angle: Math.random() * Math.PI * 2,
      life: 1,
      gold: Math.random() > 0.5,
    });
    shockRef.current = Math.max(shockRef.current, 0.45);
  }, [typingPulse]);

  // Mini-game 20s challenge countdown
  useEffect(() => {
    if (challengeLeft <= 0) return;
    const t = window.setInterval(() => {
      setChallengeLeft((s) => (s <= 1 ? 0 : s - 1));
    }, 1000);
    return () => window.clearInterval(t);
  }, [challengeLeft]);

  // Bioluminescent Dendrite Tendrils + Macro Iris Crypts (no dot particles)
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

    if (tendrilsRef.current.length === 0) {
      tendrilsRef.current = Array.from({ length: 44 }, (_, i) => ({
        baseAngle: (i / 44) * Math.PI * 2,
        seed: i * 1.73 + 0.4,
        width: i % 6 === 0 ? 1.85 : i % 3 === 0 ? 1.1 : 0.65,
        isGoldArc: i % 7 === 0,
        isTargetArc: i === 5 || i === 21 || i === 34,
        energy: 0.3,
      }));
    }

    let raf = 0;

    function drawDendrite(
      angle: number,
      seed: number,
      t: number,
      rStart: number,
      rEnd: number,
      steps: number,
      amp: number,
      strokeStyle: string,
      lineWidth: number,
      glowColor?: string
    ) {
      if (!ctx) return;
      ctx.save();
      if (glowColor) {
        ctx.shadowColor = glowColor;
        ctx.shadowBlur = 10;
      }
      ctx.strokeStyle = strokeStyle;
      ctx.lineWidth = lineWidth;
      ctx.lineCap = 'round';
      ctx.beginPath();
      for (let s = 0; s <= steps; s++) {
        const u = s / steps;
        const r = rStart + (rEnd - rStart) * u;
        const wave =
          Math.sin(u * 9 + seed + t * 0.0014) * amp * u +
          Math.cos(u * 17 - seed * 1.4 + t * 0.002) * (amp * 0.45) * u;
        const a = angle + wave;
        const x = cx + Math.cos(a) * r;
        const y = cy + Math.sin(a) * r;
        if (s === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.restore();
    }

    function draw(t: number) {
      if (!ctx) return;
      ctx.clearRect(0, 0, size, size);

      const rgb = accentRgbRef.current;
      const shock = shockRef.current;
      shockRef.current = Math.max(0, shock * 0.945);
      const speedMult = runningRef.current ? 2.1 : 1;

      ctx.save();
      ctx.beginPath();
      ctx.arc(cx, cy, maxR, 0, Math.PI * 2);
      ctx.clip();

      // Deep oceanic/neural iris depth gradient
      const bg = ctx.createRadialGradient(cx, cy, maxR * 0.16, cx, cy, maxR);
      bg.addColorStop(0, '#020408');
      bg.addColorStop(0.32, `rgba(${rgb}, 0.28)`);
      bg.addColorStop(0.68, `rgba(${rgb}, 0.12)`);
      bg.addColorStop(0.92, '#040811');
      bg.addColorStop(1, '#010204');
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, size, size);

      // 1. Macro radial iris crypts & fibrous ridges (from video iris reference)
      const fiberCount = 150;
      for (let i = 0; i < fiberCount; i++) {
        const a = (i / fiberCount) * Math.PI * 2 + Math.sin(t * 0.0004 + i) * 0.01;
        const inner = maxR * (0.26 + (i % 4) * 0.024);
        const outer = maxR * (0.86 + ((i * 7) % 5) * 0.025);
        ctx.strokeStyle =
          i % 6 === 0
            ? `rgba(225, 185, 110, ${(0.16 + shock * 0.24).toFixed(3)})`
            : `rgba(${rgb}, ${(0.12 + (i % 5) * 0.035 + shock * 0.2).toFixed(3)})`;
        ctx.lineWidth = i % 5 === 0 ? 1.1 : 0.55;
        ctx.beginPath();
        ctx.moveTo(cx + Math.cos(a) * inner, cy + Math.sin(a) * inner);
        const midA = a + Math.sin(i * 1.7 + t * 0.0009 * speedMult) * 0.05;
        const midR = (inner + outer) * 0.52;
        ctx.quadraticCurveTo(
          cx + Math.cos(midA) * midR,
          cy + Math.sin(midA) * midR,
          cx + Math.cos(a) * outer,
          cy + Math.sin(a) * outer
        );
        ctx.stroke();
      }

      // 2. Organic wavy collarette ring around pupil
      ctx.strokeStyle = `rgba(246, 198, 98, ${(0.42 + shock * 0.35).toFixed(3)})`;
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      for (let i = 0; i <= 80; i++) {
        const a = (i / 80) * Math.PI * 2;
        const wobble = Math.sin(a * 12 + t * 0.0018) * 4.5 + Math.cos(a * 7 - t * 0.0012) * 2.5;
        const r = maxR * 0.38 + wobble;
        const x = cx + Math.cos(a) * r;
        const y = cy + Math.sin(a) * r;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.stroke();

      // 3. Bioluminescent sinuous neural tendrils & fiery golden filaments (from neural reference)
      for (const td of tendrilsRef.current) {
        td.energy = Math.max(0.25, td.energy * 0.96);
        const pulse = 0.65 + 0.35 * Math.sin(t * 0.0025 * speedMult + td.seed);
        const a = td.baseAngle + Math.sin(t * 0.0006 + td.seed) * 0.08;

        if (td.isTargetArc) {
          // Bright interactive golden lightning filament for the Synapse mini-game
          drawDendrite(
            a,
            td.seed,
            t * speedMult,
            maxR * 0.31,
            maxR * 0.93,
            22,
            0.22,
            `rgba(255, 214, 102, ${(0.78 + pulse * 0.22).toFixed(3)})`,
            2.4,
            'rgba(255, 196, 70, 0.95)'
          );
        } else if (td.isGoldArc) {
          drawDendrite(
            a,
            td.seed,
            t * speedMult,
            maxR * 0.34,
            maxR * 0.88,
            18,
            0.18,
            `rgba(248, 178, 86, ${(0.36 + td.energy * 0.35).toFixed(3)})`,
            td.width,
            'rgba(248, 178, 86, 0.55)'
          );
        } else {
          drawDendrite(
            a,
            td.seed,
            t * speedMult,
            maxR * 0.29,
            maxR * 0.95,
            18,
            0.16,
            `rgba(${rgb}, ${(0.28 + pulse * 0.25 + shock * 0.4).toFixed(3)})`,
            td.width,
            shock > 0.3 ? `rgba(${rgb}, 0.7)` : undefined
          );
          // Secondary branching filament
          drawDendrite(
            a + 0.09,
            td.seed + 2.1,
            t * speedMult,
            maxR * 0.5,
            maxR * 0.94,
            12,
            0.13,
            `rgba(${rgb}, ${(0.18 + shock * 0.3).toFixed(3)})`,
            0.65
          );
        }
      }

      // 4. Electric surge arcs from typing or clicks
      surgesRef.current = surgesRef.current.filter((sg) => sg.life > 0.05);
      for (const sg of surgesRef.current) {
        sg.life *= 0.91;
        drawDendrite(
          sg.angle,
          sg.angle * 5,
          t * 1.8,
          maxR * 0.28,
          maxR * 0.95,
          20,
          0.26,
          sg.gold
            ? `rgba(255, 224, 128, ${sg.life.toFixed(3)})`
            : `rgba(${rgb}, ${sg.life.toFixed(3)})`,
          2.2 * sg.life,
          sg.gold ? 'rgba(255, 200, 80, 0.9)' : `rgba(${rgb}, 0.9)`
        );
      }

      // 5. Radial neural impulse shockwave when switching models/agents
      if (shock > 0.03) {
        const waveR = (1 - shock) * maxR * 1.08;
        ctx.strokeStyle = `rgba(${rgb}, ${(shock * 0.95).toFixed(3)})`;
        ctx.lineWidth = 3 * shock;
        ctx.beginPath();
        ctx.arc(cx, cy, waveR, 0, Math.PI * 2);
        ctx.stroke();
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
    const clickAngle = Math.atan2(y - cy, x - cx);

    // Check if click angle aligns with any glowing golden target tendril
    let hitTarget = false;
    for (const td of tendrilsRef.current) {
      if (!td.isTargetArc) continue;
      let diff = Math.abs(((clickAngle - td.baseAngle + Math.PI * 3) % (Math.PI * 2)) - Math.PI);
      if (diff < 0.34) {
        hitTarget = true;
        td.isTargetArc = false;
        const nextIdx = Math.floor(Math.random() * tendrilsRef.current.length);
        tendrilsRef.current[nextIdx].isTargetArc = true;
        break;
      }
    }

    surgesRef.current.push({ angle: clickAngle, life: 1, gold: hitTarget });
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
        className={`iris-stage iris-stage-lg ${running ? 'is-running' : ''} impulse-${impulseKind}`}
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
            title="Click glowing golden neural filaments to score!"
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
        </div>

        <div className="impulse-wave wave-one" key={`w1-${impulseKey}`} />
        <div className="impulse-wave wave-two" key={`w2-${impulseKey}`} />
        <div className="impulse-wave wave-three" key={`w3-${impulseKey}`} />
        <div className="crosshair crosshair-h" />
        <div className="crosshair crosshair-v" />

        <div className="iris-label label-left">
          <span>SYNAPSE GAME</span>
          <b>HIT GOLD FILAMENTS</b>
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
              ? `Synapse Challenge active (${challengeLeft}s left) — strike the golden neural filaments!`
              : isTyping
                ? 'Eye locked onto your directive — neural tendrils priming…'
                : 'Strike glowing golden neural filaments inside the iris or switch agents to fire an impulse.'}
          </p>
        </div>
        <div className="iris-state">
          <Sparkles size={12} /> {running ? 'EXECUTING' : isTyping ? 'TRACKING' : 'READY'}
        </div>
      </div>
    </div>
  );
}
