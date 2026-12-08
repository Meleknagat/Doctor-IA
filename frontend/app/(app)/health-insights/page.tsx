'use client';
import { useEffect, useRef, useState } from 'react';
import { Info, Mic, Square, Trash2 } from 'lucide-react';
import { del, post, qs } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT } from '@/lib/i18n';
import { useProfile, useSession } from '@/lib/store';
import { fmtDate, fmtDateTime } from '@/lib/format';
import { VoiceSession, pickEngine } from '@/lib/voice/session';
import type { JournalEntry, Safety, SystemStatus } from '@/lib/types';
import { Badge, Button, Card, CardHeader, ConfirmButton, Empty, ErrorBox, PageHeader, Spinner, Stat, Textarea, TriageBadge, cx } from '@/components/ui';

interface Insights {
  window_days: number; symptom_counts: { concept: string; label: string; count: number }[];
  severity_series: { key: string; label: string; points: { at: string; severity: number; source: string }[] }[];
  observations: { kind: string; text: string; why: string; suggestion: string; count?: number }[];
  adherence: { taken: number; total: number; pct: number } | null; moods: { at: string; mood: number; energy: number | null }[];
  preventive: string[]; counts: { consultations: number; journal: number; labs: number };
}

function LineChart({ series, max, label }: { series: { at: string; v: number }[]; max: number; label: string }) {
  if (series.length < 2) return <p className="text-[13px] text-ink-400">—</p>;
  const t0 = new Date(series[0].at).getTime(), t1 = new Date(series[series.length - 1].at).getTime() || t0 + 1;
  const x = (at: string) => 8 + ((new Date(at).getTime() - t0) / Math.max(1, t1 - t0)) * 284;
  const y = (v: number) => 92 - (v / max) * 80;
  return (
    <svg viewBox="0 0 300 100" className="w-full h-28" role="img" aria-label={label}>
      {[0.25, 0.5, 0.75, 1].map((f) => <line key={f} x1="0" x2="300" y1={y(max * f)} y2={y(max * f)} stroke="#0b1b2b" strokeOpacity="0.07" />)}
      <polyline points={series.map((p) => `${x(p.at)},${y(p.v)}`).join(' ')} fill="none" stroke="#c46a3d" strokeWidth="1.8" strokeLinejoin="round" />
      {series.map((p, i) => <circle key={i} cx={x(p.at)} cy={y(p.v)} r="2.6" fill="#0b1b2b"><title>{`${p.at.slice(0, 10)}: ${p.v}`}</title></circle>)}
    </svg>
  );
}

export default function InsightsPage() {
  const t = useT();
  const { locale, me } = useSession();
  const profile = useProfile();
  const [days, setDays] = useState(90);
  const ins = useApi<Insights>(profile ? `/insights${qs({ profile_id: profile.id, days })}` : null);
  const journal = useApi<JournalEntry[]>(profile ? `/journal${qs({ profile_id: profile.id })}` : null);
  const status = useApi<SystemStatus>('/system/status');

  // voice journal
  const [text, setText] = useState('');
  const [mood, setMood] = useState<number | null>(null);
  const [energy, setEnergy] = useState<number | null>(null);
  const [rec, setRec] = useState(false);
  const [src, setSrc] = useState<'text' | 'voice'>('text');
  const [busy, setBusy] = useState(false);
  const [flag, setFlag] = useState<Safety | null>(null);
  const [savedTags, setSavedTags] = useState<string[] | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const vs = useRef<VoiceSession | null>(null);
  const started = useRef(0);
  const engine = status.data ? pickEngine(status.data.stt.available, !!me?.consents.browser_stt?.granted) : 'none';
  const voiceOk = engine !== 'none' && !!me?.consents.voice?.granted;

  useEffect(() => () => vs.current?.stop(), []);

  const toggleRec = async () => {
    if (rec) { vs.current?.stop(); vs.current = null; setRec(false); return; }
    const s = new VoiceSession({
      lang: locale, serverStt: !!status.data?.stt.available, browserSttAllowed: !!me?.consents.browser_stt?.granted,
      onTranscript: (tx) => { setText((p) => (p ? `${p} ${tx}` : tx)); setSrc('voice'); },
      onError: (e) => setErr({ code: e }),
    });
    if (await s.start()) { vs.current = s; setRec(true); started.current = Date.now(); }
  };

  const save = async () => {
    if (!profile) return;
    setBusy(true); setErr(null);
    vs.current?.stop(); vs.current = null; setRec(false);
    try {
      const r = await post<{ id: string; tag_labels: string[]; safety: Safety | null }>('/journal', {
        profile_id: profile.id, transcript: text, mood, energy, source: src, duration_s: src === 'voice' ? Math.min(600, (Date.now() - started.current) / 1000) : null,
      });
      setFlag(r.safety); setSavedTags(r.tag_labels);
      setText(''); setMood(null); setEnergy(null); setSrc('text');
      journal.reload(); ins.reload();
    } catch (e) { setErr(e); } finally { setBusy(false); }
  };

  const d = ins.data;
  return (
    <>
      <PageHeader eyebrow={profile?.display_name} title={t('in.title')}
        actions={<select value={days} onChange={(e) => setDays(+e.target.value)} className="h-9 rounded-full border hairline bg-bone-50 px-3 text-[13px]" aria-label="window">{[30, 90, 365].map((n) => <option key={n} value={n}>{n} d</option>)}</select>} />
      {ins.error ? <ErrorBox error={ins.error} /> : ins.loading || !d ? <Spinner /> : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
            <Stat label={t('nav.consultation')} value={d.counts.consultations} sub={`${d.window_days} d`} />
            <Stat label={t('j.title')} value={d.counts.journal} />
            <Stat label={t('doc.extracted')} value={d.counts.labs} />
            <Stat label={t('in.adherence')} value={d.adherence ? `${d.adherence.pct}%` : '—'} sub={d.adherence ? `${d.adherence.taken}/${d.adherence.total}` : undefined} />
          </div>
          <div className="grid lg:grid-cols-[1.3fr_1fr] gap-6 items-start">
            <Card>
              <CardHeader title={t('d.observations')} />
              <div className="px-5 pb-5 flex flex-col gap-4" data-testid="observations">
                {!d.observations.length && <p className="text-[14px] text-ink-400">{t('c.none')}</p>}
                {d.observations.map((o, i) => (
                  <div key={i} className="rounded-xl border hairline p-4 bg-white/40">
                    <p className="text-[15px] text-ink-900">{o.text}</p>
                    <p className="text-[13px] text-ink-600 mt-1">{o.suggestion}</p>
                    <p className="text-[12px] text-ink-400 mt-2 inline-flex items-center gap-1.5"><Info className="size-3.5" />{t('in.why')}: {o.why}</p>
                  </div>
                ))}
              </div>
            </Card>
            <Card>
              <CardHeader title={t('in.symptoms')} />
              <ul className="px-5 pb-5 flex flex-col gap-2.5">
                {!d.symptom_counts.length && <li className="text-[14px] text-ink-400">{t('c.none')}</li>}
                {d.symptom_counts.map((s) => (
                  <li key={s.concept} className="text-[13.5px]">
                    <div className="flex justify-between"><span className="text-ink-800">{s.label}</span><span className="tabular text-ink-400">{s.count}</span></div>
                    <div className="h-1.5 rounded-full bg-ink-900/8 mt-1"><div className="h-full rounded-full bg-ink-700" style={{ width: `${(s.count / d.symptom_counts[0].count) * 100}%` }} /></div>
                  </li>
                ))}
              </ul>
            </Card>
            <Card>
              <CardHeader title={t('in.severity')} eyebrow="0–10" />
              <div className="px-5 pb-5 flex flex-col gap-5">
                {!d.severity_series.length && <p className="text-[14px] text-ink-400">{t('c.none')}</p>}
                {d.severity_series.map((s) => (
                  <div key={s.key}><div className="text-[13px] text-ink-700 mb-1">{s.label} <span className="text-ink-400">({s.points.length})</span></div><LineChart series={s.points.map((p) => ({ at: p.at, v: p.severity }))} max={10} label={s.label} /></div>
                ))}
              </div>
            </Card>
            <Card>
              <CardHeader title={t('in.mood')} eyebrow="1–5" />
              <div className="px-5 pb-5"><LineChart series={d.moods.map((m) => ({ at: m.at, v: m.mood }))} max={5} label={t('in.mood')} /></div>
              <CardHeader title={t('in.preventive')} className="!pt-1" />
              <ul className="px-5 pb-5 list-disc ps-10 text-[14px] text-ink-700 flex flex-col gap-1.5">{d.preventive.map((p, i) => <li key={i}>{p}</li>)}</ul>
            </Card>
          </div>
        </>
      )}

      <section className="mt-10" id="journal">
        <h2 className="font-display text-3xl text-ink-900 mb-4">{t('j.title')}</h2>
        <div className="grid lg:grid-cols-[1fr_1.2fr] gap-6 items-start">
          <Card className="p-5 flex flex-col gap-4">
            <Textarea value={text} onChange={(e) => setText(e.target.value)} placeholder={t('j.placeholder')} maxLength={5000} dir="auto" aria-label={t('j.placeholder')} data-testid="journal-text" className="min-h-32" />
            <div className="flex flex-wrap gap-6">
              {([['j.mood', mood, setMood], ['j.energy', energy, setEnergy]] as const).map(([k, v, set]) => (
                <div key={k}>
                  <div className="text-[12.5px] text-ink-500 mb-1.5">{t(k)}</div>
                  <div className="flex gap-1">{[1, 2, 3, 4, 5].map((n) => <button key={n} onClick={() => set(v === n ? null : n)} aria-pressed={v === n} className={cx('size-8 rounded-full border text-[13px] tabular', v === n ? 'bg-ink-900 text-bone-50 border-ink-900' : 'hairline text-ink-600')}>{n}</button>)}</div>
                </div>
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Button variant={rec ? 'danger' : 'secondary'} icon={rec ? <Square className="size-4" /> : <Mic className="size-4" />} onClick={toggleRec} disabled={!voiceOk} title={!voiceOk ? t('k.voice_unavail') : undefined} data-testid="journal-record">{rec ? t('j.stop') : t('j.record')}</Button>
              <Button onClick={save} loading={busy} disabled={!text.trim()} className="ms-auto" data-testid="journal-save">{t('c.save')}</Button>
            </div>
            {!voiceOk && <p className="text-[12px] text-ink-400">{t('k.voice_unavail')}</p>}
            <ErrorBox error={err} />
            {savedTags && savedTags.length > 0 && <div className="flex flex-wrap gap-1.5">{savedTags.map((x) => <Badge key={x} tone="clay">{x}</Badge>)}</div>}
            {flag && <div role="alert" className="rounded-xl bg-urgent-bg p-3 text-[14px]"><TriageBadge level={flag.level} /> <span className="ms-2">{flag.headline}</span> {flag.resources[0] && <a className="font-medium text-emergency ms-2" href={`tel:${flag.resources[0].number}`}>{flag.resources[0].number}</a>}</div>}
          </Card>
          <Card>
            {journal.loading ? <Spinner /> : !journal.data?.length ? <Empty>{t('c.none')}</Empty> : (
              <ul className="divide-y divide-ink-900/8" data-testid="journal-list">
                {journal.data.map((j) => (
                  <li key={j.id} className="px-5 py-4">
                    <div className="flex items-center gap-2 text-[12px] text-ink-400 mb-1">{fmtDateTime(j.at, locale)} {j.source === 'voice' && <Mic className="size-3" />}{j.mood && <Badge>{t('j.mood')} {j.mood}/5</Badge>}{j.energy && <Badge>{t('j.energy')} {j.energy}/5</Badge>}
                      <ConfirmButton size="sm" className="ms-auto !h-7" icon={<Trash2 className="size-3.5" />} onConfirm={async () => { await del(`/journal/${j.id}`); journal.reload(); }}>{t('c.delete')}</ConfirmButton>
                    </div>
                    <p className="text-[14.5px] text-ink-800 whitespace-pre-line" dir="auto">{j.transcript}</p>
                    {j.tags.length > 0 && <div className="flex flex-wrap gap-1 mt-2">{j.tags.map((x) => <Badge key={x} tone="clay">{x}</Badge>)}</div>}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
        <p className="text-[12px] text-ink-400 mt-3">{fmtDate(new Date().toISOString(), locale)} · {t('c.not_doctor')}</p>
      </section>
    </>
  );
}
