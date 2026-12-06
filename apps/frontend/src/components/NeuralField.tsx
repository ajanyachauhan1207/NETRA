import { useEffect, useRef } from 'react';

type Props = {
  accentRgb: string;
  impulseKey: number;
  running: boolean;
};

type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
  r: number;
  phase: number;
};

export function NeuralField({ accentRgb, impulseKey, running }: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const pulseRef = useRef(0);
  const mouseRef = useRef<{ x: number; y: number; active: boolean }>({ x: 0, y: 0, active: false });
  const colorRef = useRef(accentRgb);
  const runningRef = useRef(running);

  useEffect(() => {
    colorRef.current = accentRgb;
  }, [accentRgb]);

  useEffect(() => {
    runningRef.current = running;
  }, [running]);

  useEffect(() => {
    pulseRef.current = 1;
  }, [impulseKey]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced) return;

    let raf = 0;
    let w = (canvas.width = window.innerWidth);
    let h = (canvas.height = window.innerHeight);

    const count = Math.min(58, Math.max(26, Math.floor((w * h) / 28000)));
    const particles: Particle[] = Array.from({ length: count }, () => ({
      x: Math.random() * w,
      y: Math.random() * h,
      vx: (Math.random() - 0.5) * 0.42,
      vy: (Math.random() - 0.5) * 0.42,
      r: 1.1 + Math.random() * 1.8,
      phase: Math.random() * Math.PI * 2,
    }));

    function onResize() {
      if (!canvas) return;
      w = canvas.width = window.innerWidth;
      h = canvas.height = window.innerHeight;
    }

    function onMove(e: MouseEvent) {
      mouseRef.current = { x: e.clientX, y: e.clientY, active: true };
    }

    function onLeave() {
      mouseRef.current.active = false;
    }

    window.addEventListener('resize', onResize);
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseleave', onLeave);

    function frame(t: number) {
      if (!ctx) return;
      ctx.clearRect(0, 0, w, h);

      const rgb = colorRef.current;
      const speedMult = (runningRef.current ? 2.1 : 1) + pulseRef.current * 1.6;
      pulseRef.current = Math.max(0, pulseRef.current * 0.94);

      for (const p of particles) {
        p.x += p.vx * speedMult;
        p.y += p.vy * speedMult;

        if (mouseRef.current.active) {
          const dx = mouseRef.current.x - p.x;
          const dy = mouseRef.current.y - p.y;
          const dist = Math.hypot(dx, dy);
          if (dist < 190 && dist > 18) {
            p.x += (dx / dist) * 0.35;
            p.y += (dy / dist) * 0.35;
          }
        }

        if (p.x < -10) p.x = w + 10;
        if (p.x > w + 10) p.x = -10;
        if (p.y < -10) p.y = h + 10;
        if (p.y > h + 10) p.y = -10;
      }

      // Draw synaptic links
      for (let i = 0; i < particles.length; i++) {
        const a = particles[i];
        for (let j = i + 1; j < particles.length; j++) {
          const b = particles[j];
          const d = Math.hypot(a.x - b.x, a.y - b.y);
          if (d < 145) {
            const alpha = (1 - d / 145) * (0.14 + pulseRef.current * 0.2);
            ctx.strokeStyle = `rgba(${rgb}, ${alpha.toFixed(3)})`;
            ctx.lineWidth = 0.8;
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.stroke();
          }
        }
        if (mouseRef.current.active) {
          const dm = Math.hypot(a.x - mouseRef.current.x, a.y - mouseRef.current.y);
          if (dm < 170) {
            const alpha = (1 - dm / 170) * 0.28;
            ctx.strokeStyle = `rgba(${rgb}, ${alpha.toFixed(3)})`;
            ctx.lineWidth = 0.9;
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(mouseRef.current.x, mouseRef.current.y);
            ctx.stroke();
          }
        }
      }

      // Draw glowing nodes
      for (const p of particles) {
        const twinkle = 0.45 + 0.4 * Math.sin(t * 0.002 + p.phase);
        const alpha = Math.min(0.95, twinkle + pulseRef.current * 0.35);
        ctx.fillStyle = `rgba(${rgb}, ${alpha.toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r + pulseRef.current * 0.8, 0, Math.PI * 2);
        ctx.fill();
      }

      raf = requestAnimationFrame(frame);
    }

    raf = requestAnimationFrame(frame);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('resize', onResize);
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseleave', onLeave);
    };
  }, []);

  return <canvas ref={canvasRef} className="neural-field-canvas" aria-hidden="true" />;
}
