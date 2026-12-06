import { useEffect, useRef } from 'react';

type Props = {
  triggerKey: string;
  accentRgb: string;
};

type Grain = {
  x: number;
  y: number;
  z: number;
  tx: number;
  ty: number;
  vx: number;
  vy: number;
  vz: number;
  size: number;
  alpha: number;
};

export function SandTransition({ triggerKey, accentRgb }: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const firstRender = useRef(true);
  const rgbRef = useRef(accentRgb);

  useEffect(() => {
    rgbRef.current = accentRgb;
  }, [accentRgb]);

  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }

    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    const w = (canvas.width = window.innerWidth);
    const h = (canvas.height = window.innerHeight);
    const cx = w / 2;
    const cy = h / 2;

    // Generate 360 sand/neural grains distributed over the center stage
    const grains: Grain[] = Array.from({ length: 360 }, () => {
      const rx = cx + (Math.random() - 0.5) * Math.min(w * 0.78, 980);
      const ry = cy + (Math.random() - 0.5) * Math.min(h * 0.72, 620);
      const angle = Math.atan2(ry - cy, rx - cx) + (Math.random() - 0.5) * 0.7;
      const speed = 4 + Math.random() * 14;
      return {
        x: rx,
        y: ry,
        z: 1,
        tx: rx + (Math.random() - 0.5) * 60,
        ty: ry + (Math.random() - 0.5) * 60,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed,
        vz: (Math.random() - 0.3) * 0.08,
        size: 1.2 + Math.random() * 2.4,
        alpha: 0.5 + Math.random() * 0.5,
      };
    });

    const start = performance.now();
    const duration = 680; // ms: 0..320 dismember outward, 320..680 reassemble inward
    let raf = 0;

    function frame(now: number) {
      if (!ctx) return;
      const elapsed = now - start;
      const t = Math.min(1, elapsed / duration);
      ctx.clearRect(0, 0, w, h);

      const rgb = rgbRef.current;
      const reassembling = t > 0.45;

      for (const g of grains) {
        if (!reassembling) {
          // Dismember into 3D sand grains & neural sparks
          g.x += g.vx;
          g.y += g.vy;
          g.z = Math.max(0.25, g.z + g.vz);
          g.vx *= 0.96;
          g.vy *= 0.96;
        } else {
          // Converge back together into the new view
          const pull = 0.16;
          g.x += (g.tx - g.x) * pull;
          g.y += (g.ty - g.y) * pull;
          g.z += (1 - g.z) * 0.18;
        }

        const fade = t < 0.2 ? t / 0.2 : t > 0.78 ? (1 - t) / 0.22 : 1;
        const a = Math.max(0, Math.min(1, g.alpha * fade));
        const r = Math.max(0.6, g.size * g.z);

        ctx.fillStyle = `rgba(${rgb}, ${a.toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(g.x, g.y, r, 0, Math.PI * 2);
        ctx.fill();
      }

      if (t < 1) {
        raf = requestAnimationFrame(frame);
      } else {
        ctx.clearRect(0, 0, w, h);
      }
    }

    raf = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(raf);
  }, [triggerKey]);

  return <canvas ref={canvasRef} className="sand-transition-canvas" aria-hidden="true" />;
}
