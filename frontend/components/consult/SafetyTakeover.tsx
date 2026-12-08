'use client';
import { useEffect, useRef } from 'react';
import { Phone, ShieldAlert } from 'lucide-react';
import { useT } from '@/lib/i18n';
import type { Safety } from '@/lib/types';
import { Button } from '@/components/ui';

/** Emergency takeover: cannot be dismissed with Escape or by clicking outside; requires an explicit acknowledgement. */
export function SafetyTakeover({ safety, onAcknowledge }: { safety: Safety; onAcknowledge: () => void }) {
  const t = useT();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { if (!ref.current?.open) ref.current?.showModal(); }, []);
  const primary = safety.resources.filter((r) => r.primary || r.kind === 'medical');
  const others = safety.resources.filter((r) => !primary.includes(r));
  const lang = /[؀-ۿ]/.test(safety.headline) ? 'ar' : undefined;
  return (
    <dialog ref={ref} onCancel={(e) => e.preventDefault()} aria-labelledby="sos-title" data-testid="safety-takeover"
      className="m-0 max-w-none max-h-none w-full h-full bg-emergency text-white p-0 backdrop:bg-emergency">
      <div className="min-h-full flex flex-col max-w-2xl mx-auto px-6 py-10 md:py-16" dir={lang === 'ar' ? 'rtl' : 'ltr'} lang={lang}>
        <ShieldAlert className="size-10 mb-6" strokeWidth={1.6} />
        <h1 id="sos-title" className="font-display text-[2.2rem] md:text-[2.8rem] leading-[1.05]">{safety.headline}</h1>
        <div className="mt-8 flex flex-col gap-3">
          {primary.map((r) => (
            <a key={r.number} href={`tel:${r.number}`} className="flex items-center gap-4 rounded-2xl bg-white text-emergency px-6 py-5 shadow-lift">
              <Phone className="size-7" />
              <span className="font-display text-5xl tabular">{r.number}</span>
              <span className="text-[15px] font-medium leading-tight">{r.label}</span>
            </a>
          ))}
          <div className="flex flex-wrap gap-2">
            {others.map((r) => (
              <a key={r.number} href={`tel:${r.number}`} className="inline-flex items-center gap-2 rounded-full border border-white/40 px-4 h-10 text-[14px]"><Phone className="size-4" /> {r.number} · {r.label}</a>
            ))}
          </div>
        </div>
        {safety.instructions.length > 0 && (
          <ul className="mt-8 flex flex-col gap-2 text-[16px] leading-relaxed list-disc ps-5">
            {safety.instructions.map((s, i) => <li key={i}>{s}</li>)}
          </ul>
        )}
        <div className="mt-auto pt-10 flex flex-col gap-3">
          <p className="text-[12.5px] text-white/70">{safety.disclaimer} {safety.resources[0]?.verified_on && <>· {t('e.verified')} {safety.resources[0].verified_on}</>}</p>
          <Button variant="secondary" size="lg" onClick={() => { ref.current?.close(); onAcknowledge(); }} className="self-start !bg-white/10 !text-white !border-white/40" data-testid="safety-ack">{t('k.safety_ack')}</Button>
        </div>
      </div>
    </dialog>
  );
}
