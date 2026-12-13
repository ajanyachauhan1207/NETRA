import { useEffect, useRef } from 'react';
import { mithiEngine } from './MithiBehaviourEngine';

const RENDER_SIZE = 96;
const HITBOX_SIZE = 74;

/**
 * Full-viewport transparent Canvas overlay + decoupled interactive hitbox for MITHI.
 * - Single requestAnimationFrame loop driving pixel-perfect Canvas rendering
 * - Nearest-neighbor sampling (ctx.imageSmoothingEnabled = false)
 * - Pointer capture on hitbox for rock-solid dragging and petting without blocking NETRA HUD
 */
export function MithiSprite() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const hitboxRef = useRef<HTMLDivElement | null>(null);
  const bubbleRef = useRef<HTMLDivElement | null>(null);
  const badgeRef = useRef<HTMLSpanElement | null>(null);

  useEffect(() => {
    mithiEngine.init();

    const canvas = canvasRef.current;
    const ctx = canvas?.getContext('2d', { alpha: true }) ?? null;

    const syncCanvasSize = () => {
      if (!canvas) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.max(1, window.innerWidth);
      const h = Math.max(1, window.innerHeight);
      if (canvas.width !== Math.floor(w * dpr) || canvas.height !== Math.floor(h * dpr)) {
        canvas.width = Math.floor(w * dpr);
        canvas.height = Math.floor(h * dpr);
      }
      if (ctx) {
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.imageSmoothingEnabled = false;
      }
    };

    syncCanvasSize();

    let rafId = 0;
    let lastTime = performance.now();
    let lastBubble: string | null = null;
    let lastBadge: string | null = null;

    const tick = (now: number) => {
      const dt = Math.min(0.05, Math.max(0.001, (now - lastTime) / 1000));
      lastTime = now;

      if (!document.hidden && canvas && ctx) {
        const view = mithiEngine.step(dt);
        ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);

        if (view.frame) {
          const drawX = Math.round(view.x);
          const drawY = Math.round(view.y - RENDER_SIZE * 0.42);
          ctx.save();
          ctx.imageSmoothingEnabled = false;
          ctx.translate(drawX, drawY);
          if (view.tiltDeg !== 0) {
            ctx.rotate((view.tiltDeg * Math.PI) / 180);
          }
          if (view.facingLeft) {
            ctx.scale(-1, 1);
          }
          ctx.drawImage(
            view.frame.atlas,
            view.frame.sx,
            view.frame.sy,
            view.frame.sw,
            view.frame.sh,
            -RENDER_SIZE / 2,
            -RENDER_SIZE / 2,
            RENDER_SIZE,
            RENDER_SIZE,
          );
          ctx.restore();
        }

        if (hitboxRef.current) {
          const hx = Math.round(view.x - HITBOX_SIZE / 2);
          const hy = Math.round(view.y - HITBOX_SIZE + 8);
          hitboxRef.current.style.transform = `translate3d(${hx}px, ${hy}px, 0)`;
        }

        if (bubbleRef.current && view.bubbleText !== lastBubble) {
          lastBubble = view.bubbleText;
          if (view.bubbleText) {
            bubbleRef.current.textContent = view.bubbleText;
            bubbleRef.current.style.display = 'block';
          } else {
            bubbleRef.current.style.display = 'none';
          }
        }

        if (badgeRef.current && view.expressionBadge !== lastBadge) {
          lastBadge = view.expressionBadge;
          if (view.expressionBadge === 'heart') {
            badgeRef.current.textContent = '♥';
            badgeRef.current.className = 'mithi-expr-badge is-heart';
            badgeRef.current.style.display = 'inline-block';
          } else if (view.expressionBadge === 'curious') {
            badgeRef.current.textContent = '?';
            badgeRef.current.className = 'mithi-expr-badge is-curious';
            badgeRef.current.style.display = 'inline-block';
          } else if (view.expressionBadge === 'surprised') {
            badgeRef.current.textContent = '!';
            badgeRef.current.className = 'mithi-expr-badge is-surprised';
            badgeRef.current.style.display = 'inline-block';
          } else if (view.expressionBadge === 'zzz') {
            badgeRef.current.textContent = 'z';
            badgeRef.current.className = 'mithi-expr-badge is-zzz';
            badgeRef.current.style.display = 'inline-block';
          } else {
            badgeRef.current.style.display = 'none';
          }
        }
      }

      rafId = window.requestAnimationFrame(tick);
    };

    rafId = window.requestAnimationFrame(tick);

    const onWindowMove = (e: PointerEvent) => {
      mithiEngine.updateCursor(e.clientX, e.clientY);
    };
    const onResize = () => {
      syncCanvasSize();
      mithiEngine.roaming.handleResize();
    };

    window.addEventListener('pointermove', onWindowMove, { passive: true });
    window.addEventListener('resize', onResize, { passive: true });
    window.addEventListener('scroll', onResize, { passive: true });

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('pointermove', onWindowMove);
      window.removeEventListener('resize', onResize);
      window.removeEventListener('scroll', onResize);
    };
  }, []);

  return (
    <div className="mithi-roaming-layer" aria-hidden="false">
      <canvas ref={canvasRef} className="mithi-overlay-canvas" />
      <div
        ref={hitboxRef}
        className="mithi-hitbox"
        role="button"
        tabIndex={0}
        aria-label="MITHI AI Companion — Click or stroke to pet, drag to move"
        onPointerEnter={() => {
          mithiEngine.interaction.isHovered = true;
        }}
        onPointerLeave={() => {
          mithiEngine.interaction.isHovered = false;
        }}
        onPointerDown={(e) => {
          e.stopPropagation();
          try {
            e.currentTarget.setPointerCapture(e.pointerId);
          } catch {
            // ignore if pointer capture unavailable
          }
          document.body.style.cursor = 'grabbing';
          mithiEngine.interaction.onPointerDown(
            e.clientX,
            e.clientY,
            mithiEngine.roaming.pos.x,
            mithiEngine.roaming.pos.y,
            mithiEngine.interactionCallbacks,
          );
        }}
        onPointerMove={(e) => {
          mithiEngine.interaction.onPointerMove(
            e.clientX,
            e.clientY,
            e.shiftKey,
            mithiEngine.interactionCallbacks,
          );
        }}
        onPointerUp={(e) => {
          e.stopPropagation();
          try {
            if (e.currentTarget.hasPointerCapture(e.pointerId)) {
              e.currentTarget.releasePointerCapture(e.pointerId);
            }
          } catch {
            // ignore
          }
          document.body.style.cursor = '';
          mithiEngine.interaction.onPointerUp(mithiEngine.interactionCallbacks);
        }}
        onPointerCancel={(e) => {
          try {
            if (e.currentTarget.hasPointerCapture(e.pointerId)) {
              e.currentTarget.releasePointerCapture(e.pointerId);
            }
          } catch {
            // ignore
          }
          document.body.style.cursor = '';
          mithiEngine.interaction.onPointerUp(mithiEngine.interactionCallbacks);
        }}
        onDoubleClick={(e) => {
          e.stopPropagation();
          mithiEngine.setState('PLAYING', 2200);
          mithiEngine.sound.play('happy');
        }}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            mithiEngine.interactionCallbacks.onClick();
          }
        }}
      >
        <div ref={bubbleRef} className="mithi-speech-bubble" style={{ display: 'none' }} />
        <span ref={badgeRef} className="mithi-expr-badge" style={{ display: 'none' }} />
      </div>
    </div>
  );
}
