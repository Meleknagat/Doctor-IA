'use client';
import { ExternalLink, Info, Phone } from 'lucide-react';
import { useT } from '@/lib/i18n';
import type { Assessment } from '@/lib/types';
import { ProvenanceTag, TriageBadge, cx } from '@/components/ui';

const LEVEL_BG: Record<string, string> = { routine: 'border-routine/30 bg-routine-bg/50', soon: 'border-soon/30 bg-soon-bg/50', urgent: 'border-urgent/30 bg-urgent-bg/60', emergency: 'border-emergency/40 bg-emergency-bg' };

/** Structured, provenance-labelled summary. Never shows a diagnosis; hypotheses are visually separated and labelled. */
export function AssessmentView({ a, compact }: { a: Assessment; compact?: boolean }) {
  const t = useT();
  const dir = a.language === 'ar' ? 'rtl' : 'ltr';
  return (
    <div dir={dir} lang={a.language} className="flex flex-col gap-5" data-testid="assessment">
      <div className={cx('rounded-2xl border p-5', LEVEL_BG[a.triage.level])}>
        <div className="flex flex-wrap items-center gap-3 mb-2">
          <TriageBadge level={a.triage.level} />
          {a.chief_complaint.label && <span className="text-[13px] text-ink-600">{a.chief_complaint.label}</span>}
        </div>
        <p className="font-display text-[1.45rem] leading-snug text-ink-900">{a.triage.headline}</p>
        {a.triage.resources?.length > 0 && (a.triage.level === 'emergency' || a.triage.level === 'urgent') && (
          <div className="flex flex-wrap gap-2 mt-4">
            {a.triage.resources.filter((r) => r.kind === 'medical' || r.primary).map((r) => (
              <a key={r.number} href={`tel:${r.number}`} className="inline-flex items-center gap-2 h-10 px-4 rounded-full bg-emergency text-white text-[14px] font-medium"><Phone className="size-4" /> {r.number} · {r.label}</a>
            ))}
          </div>
        )}
        <details className="mt-3 group">
          <summary className="cursor-pointer text-[13px] text-ink-600 inline-flex items-center gap-1.5"><Info className="size-3.5" /> {t('k.why')}</summary>
          <p className="text-[13px] text-ink-600 mt-2">{a.triage.explanation}</p>
          {a.triage.drivers.length > 0 && (
            <ul className="mt-2 text-[12.5px] text-ink-600 list-disc ps-5">
              {a.triage.drivers.map((d) => <li key={d.rule_id}><span className="font-mono text-[11px] text-ink-400">{d.rule_id}</span> {d.title}{d.findings.length ? ` — ${d.findings.join(', ')}` : ''}</li>)}
            </ul>
          )}
          <p className="text-[11.5px] text-ink-400 mt-2 font-mono">protocol {a.triage.protocol_version}{a.triage.clinically_reviewed ? '' : ' · not yet clinically validated'}</p>
        </details>
      </div>

      <section>
        <h3 className="eyebrow text-ink-400 mb-2">{t('k.next')}</h3>
        <ol className="flex flex-col gap-2">
          {a.next_steps.map((s, i) => <li key={i} className="flex gap-3 text-[14.5px] text-ink-800"><span className="font-display text-clay-500 tabular">{i + 1}</span>{s}</li>)}
        </ol>
      </section>

      <div className={cx('grid gap-5', !compact && 'md:grid-cols-2')}>
        <FindingList title={t('k.reported')} items={a.reported_findings} />
        <FindingList title={t('k.negatives')} items={a.pertinent_negatives} muted />
      </div>

      {a.details.length > 0 && (
        <section>
          <h3 className="eyebrow text-ink-400 mb-2">{t('k.details')}</h3>
          <dl className="grid sm:grid-cols-2 gap-x-6 gap-y-2">
            {a.details.map((d) => (
              <div key={d.id} className="flex items-baseline justify-between gap-3 border-b hairline py-1.5">
                <dt className="text-[13px] text-ink-500">{d.label}</dt>
                <dd className="text-[14px] text-ink-900 text-end flex items-center gap-2">{d.value} <ProvenanceTag kind={d.provenance} label={d.provenance_label} /></dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      {a.unknown.length > 0 && <FindingList title={t('k.unknown')} items={a.unknown} muted />}

      <section className="rounded-2xl border border-dashed border-clay-400/60 p-4">
        <h3 className="eyebrow text-clay-700 mb-1">{t('k.hyp')}</h3>
        <p className="text-[13px] text-ink-500">{a.hypotheses_note}</p>
        {a.hypotheses.length > 0 && (
          <ul className="mt-3 flex flex-col gap-3">
            {a.hypotheses.map((h, i) => (
              <li key={i} className="text-[14px]">
                <div className="flex items-center gap-2"><span className="text-ink-900 font-medium">{h.label}</span><ProvenanceTag kind="model_hypothesis" label="model hypothesis" /></div>
                <p className="text-ink-600 text-[13px] mt-0.5">{h.why}</p>
                {h.what_would_help && <p className="text-ink-400 text-[12.5px]">→ {h.what_would_help}</p>}
              </li>
            ))}
          </ul>
        )}
      </section>

      {a.education.length > 0 && (
        <section>
          <h3 className="eyebrow text-ink-400 mb-2">{t('k.learn')}</h3>
          <ul className="flex flex-col gap-3">
            {a.education.map((e) => (
              <li key={e.url} className="rounded-xl border hairline p-3.5 bg-white/40" dir="ltr" lang="en">
                <a href={e.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 text-[14.5px] text-ink-900 font-medium hover:text-clay-600">{e.title} <ExternalLink className="size-3.5" /></a>
                <p className="text-[13px] text-ink-600 mt-1 line-clamp-3">{e.excerpt}</p>
                <p className="text-[11px] text-ink-400 mt-1.5 font-mono">{e.publisher} · {e.license} · retrieved {e.retrieved_on}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <p className="text-[12.5px] text-ink-400 border-t hairline pt-3">{a.disclaimer}</p>
    </div>
  );
}

function FindingList({ title, items, muted }: { title: string; items: Assessment['reported_findings']; muted?: boolean }) {
  if (!items.length) return null;
  return (
    <section>
      <h3 className="eyebrow text-ink-400 mb-2">{title}</h3>
      <ul className="flex flex-wrap gap-2">
        {items.map((f) => (
          <li key={f.id} className={cx('inline-flex items-center gap-2 rounded-full border hairline ps-3 pe-1.5 py-1 text-[13.5px]', muted ? 'text-ink-500 bg-transparent' : 'text-ink-900 bg-white/60')}>
            {f.label}
            <ProvenanceTag kind={f.provenance} label={f.provenance_label} />
            {f.note && <span className="text-[11px] text-urgent">({f.note})</span>}
          </li>
        ))}
      </ul>
    </section>
  );
}
