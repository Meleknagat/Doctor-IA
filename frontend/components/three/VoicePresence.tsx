'use client';
/** 2D fallback presence for low-power / no-WebGL / low-bandwidth: an animated voice field driven by the same
 *  avatar state machine and lip-sync channel as the 3D rig (never a static picture). */
import { useEffect, useRef } from 'react';
import { performanceChannel, useAvatar } from '@/lib/avatar/controller';

const COLORS: Record<string, string> = { IDLE: '#c9d3de', LISTENING: '#d98b62', PROCESSING: '#9fb1c4', SPEAKING: '#f6f1e8', INTERRUPTED: '#e7b294', ERROR: '#e08a80' };

export function VoicePresence({ name, className }: { name: string; className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const state = useAvatar((s) => s.state);
  useEffect(() => {
    const cv = ref.current!;
    const g = cv.getContext('2d')!;
    let raf = 0;
    let amp = 0;
    const draw = () => {
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const w = cv.clientWidth, h = cv.clientHeight;
      if (cv.width !== w * dpr) { cv.width = w * dpr; cv.height = h * dpr; }
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, w, h);
      const s = useAvatar.getState().state;
      const ch = performanceChannel;
      const target = s === 'SPEAKING' ? ch.amplitude : s === 'LISTENING' ? ch.userLevel : 0;
      amp += (target - amp) * 0.25;
      const t = performance.now() / 1000;
      const cx = w / 2, cy = h / 2, r0 = Math.min(w, h) * 0.22;
      g.strokeStyle = COLORS[s];
      for (let ring = 0; ring < 4; ring++) {
        g.globalAlpha = 0.85 - ring * 0.2;
        g.lineWidth = 1.5;
        g.beginPath();
        for (let i = 0; i <= 120; i++) {
          const a = (i / 120) * Math.PI * 2;
          const wob = Math.sin(a * (3 + ring) + t * (1.2 + ring * 0.4)) * (2 + amp * 18) + (s === 'PROCESSING' ? Math.sin(a * 8 - t * 6) * 3 : 0);
          const r = r0 + ring * 14 + wob + (s === 'IDLE' ? Math.sin(t * 1.3) * 3 : 0);
          const x = cx + Math.cos(a) * r, y = cy + Math.sin(a) * r;
          i ? g.lineTo(x, y) : g.moveTo(x, y);
        }
        g.closePath();
        g.stroke();
      }
      g.globalAlpha = 1;
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, []);
  return (
    <div className={`relative bg-ink-900 grain ${className || ''}`} data-testid="voice-presence" data-state={state}>
      <canvas ref={ref} className="absolute inset-0 size-full" aria-hidden />
      <div className="absolute inset-0 grid place-items-center pointer-events-none">
        <span className="font-display text-5xl text-bone-50/90">{name[0]}</span>
      </div>
      <div className="absolute bottom-4 inset-x-0 text-center eyebrow text-bone-200/70">{name} · 2D</div>
    </div>
  );
}
