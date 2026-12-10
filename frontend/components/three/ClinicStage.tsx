'use client';
import dynamic from 'next/dynamic';
import { Component, useCallback, useEffect, useState, type ReactNode } from 'react';
import { DefaultLoadingManager } from 'three';
import { resolveQuality, type Resolved } from '@/lib/device';
import { usePrefersReducedMotion } from '@/lib/hooks';
import { useSession } from '@/lib/store';
import { useAvatar } from '@/lib/avatar/controller';
import type { ClinicPhase } from './ClinicScene';
import type { AvatarId } from './DoctorAvatar';
import { VoicePresence } from './VoicePresence';

const ClinicScene = dynamic(() => import('./ClinicScene'), { ssr: false });

class GLBoundary extends Component<{ fallback: ReactNode; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(e: unknown) {
    console.warn('[3d] falling back to 2D presence', (e as Error)?.message);
    useAvatar.getState().transition('IDLE');
  }
  render() { return this.state.failed ? this.props.fallback : this.props.children; }
}

const NAMES: Record<AvatarId, string> = { nour: 'Nour', adam: 'Adam', lina: 'Lina' };

export function ClinicStage({ avatar, phase, onArrive, className = '', forceQuality }: {
  avatar: AvatarId; phase: ClinicPhase; onArrive?: () => void; className?: string; forceQuality?: Resolved;
}) {
  const pref = useSession((s) => s.quality);
  const lowBw = useSession((s) => s.me?.user.low_bandwidth ?? false);
  const reduced = usePrefersReducedMotion();
  const [q, setQ] = useState<Resolved | null>(null);
  const [progress, setProgress] = useState(0);

  useEffect(() => { setQ(forceQuality ?? resolveQuality(pref, lowBw)); }, [pref, lowBw, forceQuality]);

  // asset progress from three's loading manager (outside React render), completed by the avatar's ready signal
  useEffect(() => {
    const m = DefaultLoadingManager;
    const prev = m.onProgress;
    m.onProgress = (_u, loaded, total) => setProgress((p) => (p >= 100 ? p : Math.min(95, Math.round((loaded / Math.max(1, total)) * 95))));
    return () => { m.onProgress = prev; };
  }, []);
  useEffect(() => { setProgress(0); }, [avatar]);
  const ready = useCallback(() => setProgress(100), []);

  // 2D presence also stands in for the arrival callback so the flow never stalls
  useEffect(() => { if (q === 'off' && phase !== 'reception') onArrive?.(); }, [q, phase, onArrive]);

  const fallback = <div className={className}><VoicePresence name={NAMES[avatar]} className="size-full" /></div>;
  if (q === null) return <div className={`bg-[#eaf4fa] ${className}`} />;
  if (q === 'off') return fallback;
  return (
    <div className={className} data-quality={q}>
     <div className="relative size-full">
      <GLBoundary fallback={fallback}>
        <ClinicScene avatar={avatar} phase={phase} quality={q} reducedMotion={reduced} onArrive={onArrive} onReady={ready} className="!absolute inset-0" />
      </GLBoundary>
      {progress < 100 && (
        <div className="absolute inset-0 grid place-items-center bg-[#eaf4fa] transition-opacity pointer-events-none" aria-live="polite">
          <div className="w-48">
            <div className="eyebrow text-ink-500 mb-2 text-center">{NAMES[avatar]} · {Math.round(progress)}%</div>
            <div className="h-px bg-ink-900/10"><div className="h-px bg-clay-500 transition-[width]" style={{ width: `${progress}%` }} /></div>
          </div>
        </div>
      )}
     </div>
    </div>
  );
}
