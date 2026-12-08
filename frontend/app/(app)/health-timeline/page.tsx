'use client';
import Link from 'next/link';
import { useState } from 'react';
import { CalendarClock, ClipboardList, FileText, FlaskConical, NotebookPen, Pill, Plus, Share2, ShieldAlert, ShieldCheck, Stethoscope } from 'lucide-react';
import { post, qs } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT } from '@/lib/i18n';
import { useProfile, useSession } from '@/lib/store';
import { fmtDate, fmtDateTime } from '@/lib/format';
import type { Safety, TimelineEvent } from '@/lib/types';
import { Button, Card, Empty, ErrorBox, Field, Input, Modal, PageHeader, Spinner, Textarea, TriageBadge, cx } from '@/components/ui';

const ICONS: Record<string, typeof FileText> = {
  consultation: Stethoscope, safety: ShieldAlert, report: FileText, share: Share2, review: ShieldCheck, document: FlaskConical, medication: Pill,
  appointment: CalendarClock, journal: NotebookPen, symptom: ClipboardList, note: NotebookPen, followup: CalendarClock,
};
const KINDS = ['consultation', 'symptom', 'safety', 'report', 'review', 'document', 'medication', 'appointment', 'journal'];

function href(e: TimelineEvent) {
  if (e.ref_type === 'consultation') return `/consultation?id=${e.ref_id}`;
  if (e.ref_type === 'report') return `/reports?id=${e.ref_id}`;
  if (e.ref_type === 'document') return `/medical-documents?id=${e.ref_id}`;
  if (e.ref_type === 'medication') return '/medications';
  if (e.ref_type === 'appointment') return '/appointments';
  if (e.ref_type === 'journal') return '/health-insights';
  return null;
}

export default function TimelinePage() {
  const t = useT();
  const locale = useSession((s) => s.locale);
  const profile = useProfile();
  const [kind, setKind] = useState('');
  const tl = useApi<TimelineEvent[]>(profile ? `/timeline${qs({ profile_id: profile.id, kind })}` : null);
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState('');
  const [detail, setDetail] = useState('');
  const [sev, setSev] = useState(3);
  const [busy, setBusy] = useState(false);
  const [flag, setFlag] = useState<Safety | null>(null);
  const [err, setErr] = useState<unknown>(null);

  const add = async () => {
    if (!profile) return;
    setBusy(true); setErr(null);
    try {
      const r = await post<{ id: string; safety: Safety | null }>('/timeline', { profile_id: profile.id, title, detail: detail || null, kind: 'symptom', severity: sev });
      setFlag(r.safety);
      setOpen(false); setTitle(''); setDetail(''); setSev(3);
      tl.reload();
    } catch (e) { setErr(e); } finally { setBusy(false); }
  };

  // group by day
  const groups: [string, TimelineEvent[]][] = [];
  for (const e of tl.data ?? []) {
    const day = e.at.slice(0, 10);
    const g = groups.find((x) => x[0] === day);
    if (g) g[1].push(e); else groups.push([day, [e]]);
  }

  return (
    <div className="max-w-4xl">
      <PageHeader eyebrow={profile?.display_name} title={t('tl.title')} actions={<Button icon={<Plus className="size-4" />} onClick={() => setOpen(true)} data-testid="timeline-add">{t('tl.add')}</Button>} />
      {flag && (
        <div role="alert" className="mb-6 rounded-2xl border border-urgent/30 bg-urgent-bg p-4 flex flex-wrap items-center gap-3">
          <TriageBadge level={flag.level} /><span className="text-[14px] text-ink-900 flex-1">{flag.headline}</span>
          {flag.resources.slice(0, 1).map((r) => <a key={r.number} href={`tel:${r.number}`} className="font-medium text-emergency">{r.number} · {r.label}</a>)}
          <Link href="/consultation"><Button size="sm">{t('l.cta')}</Button></Link>
        </div>
      )}
      <div className="flex flex-wrap gap-1.5 mb-6">
        {['', ...KINDS].map((k) => (
          <button key={k || 'all'} onClick={() => setKind(k)} aria-pressed={kind === k} className={cx('h-8 px-3 rounded-full text-[13px] border transition', kind === k ? 'bg-ink-900 text-bone-50 border-ink-900' : 'hairline text-ink-600 hover:bg-ink-900/5')}>{k || t('c.filter_all')}</button>
        ))}
      </div>
      {tl.error ? <ErrorBox error={tl.error} onRetry={tl.reload} /> : tl.loading ? <Spinner /> : !groups.length ? <Card><Empty>{t('c.none')}</Empty></Card> : (
        <ol className="relative border-s-2 border-ink-900/10 ms-3" data-testid="timeline">
          {groups.map(([day, evs]) => (
            <li key={day} className="mb-8 ps-6">
              <div className="eyebrow text-ink-400 mb-3 -ms-6 ps-6 relative"><span className="absolute -start-[7px] top-0.5 size-3 rounded-full bg-bone-100 border-2 border-clay-500" />{fmtDate(day, locale, { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' })}</div>
              <ul className="flex flex-col gap-2">
                {evs.map((e) => {
                  const I = ICONS[e.kind] ?? FileText;
                  const link = href(e);
                  const body = (
                    <div className={cx('flex items-start gap-3 rounded-2xl border hairline bg-bone-50 px-4 py-3', link && 'hover:border-ink-300 transition', e.kind === 'safety' && 'border-emergency/30 bg-emergency-bg/40')}>
                      <I className={cx('size-4 mt-0.5 shrink-0', e.kind === 'safety' ? 'text-emergency' : 'text-ink-400')} strokeWidth={1.7} />
                      <div className="min-w-0 flex-1">
                        <div className="text-[14.5px] text-ink-900">{e.title}</div>
                        {e.detail && <div className="text-[13px] text-ink-500 mt-0.5 line-clamp-2" dir="auto">{e.detail}</div>}
                      </div>
                      <div className="text-end shrink-0">
                        <div className="text-[11.5px] text-ink-400">{fmtDateTime(e.at, locale).split(' ').slice(-1)[0]}</div>
                        {e.severity != null && e.kind !== 'safety' && <div className="text-[11.5px] text-ink-500 tabular">{e.severity}/10</div>}
                      </div>
                    </div>
                  );
                  return <li key={e.id}>{link ? <Link href={link}>{body}</Link> : body}</li>;
                })}
              </ul>
            </li>
          ))}
        </ol>
      )}

      <Modal open={open} onClose={() => setOpen(false)} title={t('tl.add')}>
        <div className="flex flex-col gap-4">
          <Field label={t('tl.what')}>{(id) => <Input id={id} value={title} onChange={(e) => setTitle(e.target.value)} maxLength={160} dir="auto" data-testid="timeline-title" />}</Field>
          <Field label={t('tl.detail')} hint={t('c.optional')}>{(id) => <Textarea id={id} value={detail} onChange={(e) => setDetail(e.target.value)} maxLength={1000} dir="auto" />}</Field>
          <Field label={`${t('tl.severity')}: ${sev}/10`}>{(id) => <input id={id} type="range" min={0} max={10} value={sev} onChange={(e) => setSev(+e.target.value)} className="accent-clay-500" />}</Field>
          <ErrorBox error={err} />
          <div className="flex justify-end gap-2"><Button variant="ghost" onClick={() => setOpen(false)}>{t('c.cancel')}</Button><Button onClick={add} loading={busy} disabled={!title.trim()} data-testid="timeline-save">{t('c.save')}</Button></div>
        </div>
      </Modal>
    </div>
  );
}
