'use client';
/** Text-only interview (no 3D): same backend engine, used by the symptom checker. */
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { ArrowUp, FileText, Flag } from 'lucide-react';
import { post } from '@/lib/api';
import { useT } from '@/lib/i18n';
import type { Assessment, Consultation, Message, Progress, Report, Safety, TurnOut } from '@/lib/types';
import { AssessmentView } from './AssessmentView';
import { SafetyTakeover } from './SafetyTakeover';
import { Button, Card, ErrorBox, TriageBadge, cx } from '@/components/ui';

export function CompactInterview({ consult, initial, sent }: { consult: Consultation; initial: TurnOut | null; sent?: string }) {
  const t = useT();
  const router = useRouter();
  const [c, setC] = useState(consult);
  const [messages, setMessages] = useState<Message[]>(() => [
    ...(consult.messages ?? []),
    // the questionnaire answers that opened this interview, shown as the patient's first message
    ...(sent ? [{ id: 'l-first', seq: 0, role: 'patient', text: sent, input_mode: 'questionnaire', meta: {}, at: consult.created_at } as Message] : []),
    ...(initial?.messages ?? []),
  ]);
  const [progress, setProgress] = useState<Progress | null>(initial?.progress ?? consult.progress);
  const [safety, setSafety] = useState<Safety | null>(initial?.safety ?? null);
  const [assessment, setAssessment] = useState<Assessment | null>(initial?.assessment ?? null);
  const [takeover, setTakeover] = useState(!!initial?.safety.halt);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }, [messages, assessment]);
  useEffect(() => { if (initial) setC((x) => ({ ...x, status: initial.status })); }, [initial]);

  const send = async (v: string) => {
    if (!v.trim() || busy || c.status !== 'active') return;
    setBusy(true); setErr(null);
    setMessages((m) => [...m, { id: `l${Date.now()}`, seq: 0, role: 'patient', text: v, input_mode: 'questionnaire', meta: {}, at: new Date().toISOString() }]);
    try {
      const r = await post<TurnOut>(`/consultations/${c.id}/turn`, { text: v, input_mode: 'questionnaire' });
      setMessages((m) => [...m, ...r.messages]);
      setProgress(r.progress); setSafety(r.safety); setC({ ...c, status: r.status });
      if (r.assessment) setAssessment(r.assessment);
      if (r.safety.halt) setTakeover(true);
    } catch (e) { setErr(e); } finally { setBusy(false); }
  };
  const finish = async () => {
    setBusy(true);
    try { const r = await post<{ assessment: Assessment; status: Consultation['status'] }>(`/consultations/${c.id}/finish`); setAssessment(r.assessment); setC({ ...c, status: r.status }); }
    catch (e) { setErr(e); } finally { setBusy(false); }
  };
  const report = async () => { const r = await post<Report>('/reports', { consultation_id: c.id }); router.push(`/reports?id=${r.id}`); };
  const last = [...messages].reverse().find((m) => m.role === 'assistant');
  const active = c.status === 'active';

  return (
    <Card className="overflow-hidden">
      <div className="flex items-center gap-3 px-5 py-3 border-b hairline">
        <span className="text-[14px] text-ink-900 font-medium flex-1">{c.chief_complaint ?? t('nav.symptom')}</span>
        {progress && progress.total > 0 && <span className="text-[12px] text-ink-400 tabular">{progress.covered}/{progress.total}</span>}
        <TriageBadge level={safety?.level ?? c.triage_level} />
      </div>
      <div className="max-h-[56vh] overflow-y-auto scroll-thin p-5 flex flex-col gap-3" data-testid="compact-transcript">
        {messages.filter((m) => m.meta?.kind !== 'assessment').map((m) => (
          <div key={m.id} dir="auto" data-role={m.role} className={cx('max-w-[85%] rounded-2xl px-4 py-2.5 text-[14.5px]', m.role === 'patient' ? 'self-end bg-ink-900 text-bone-50' : m.role === 'safety' ? 'self-start bg-emergency-bg text-emergency' : 'self-start bg-white border hairline')}>{m.text}</div>
        ))}
        {assessment && <div className="mt-2"><AssessmentView a={assessment} compact /></div>}
        <div ref={end} />
      </div>
      <ErrorBox error={err} />
      <div className="border-t hairline p-3">
        {active ? (
          <>
            {last?.meta?.chips && !busy && <div className="flex flex-wrap gap-1.5 mb-2">{last.meta.chips.map((x) => <button key={x} onClick={() => send(x)} className="h-8 px-3 rounded-full border hairline bg-white text-[13px]">{x}</button>)}</div>}
            <form onSubmit={(e) => { e.preventDefault(); const v = text; setText(''); void send(v); }} className="flex gap-2">
              <input value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} dir="auto" placeholder={t('k.type')} aria-label={t('k.type')} className="flex-1 h-10 rounded-full border hairline bg-white px-4 text-[14.5px] outline-none focus:border-clay-400" data-testid="compact-input" />
              <button type="submit" disabled={busy || !text.trim()} aria-label={t('c.send')} className="size-10 rounded-full bg-ink-900 text-bone-50 grid place-items-center disabled:opacity-40"><ArrowUp className="size-4" /></button>
              <Button type="button" variant="secondary" onClick={finish} disabled={busy} icon={<Flag className="size-3.5" />}>{t('k.finish')}</Button>
            </form>
          </>
        ) : (
          <div className="flex flex-wrap gap-2 items-center">
            <span className="text-[13px] text-ink-500 me-auto">{t('k.ended')}</span>
            <Button variant="clay" icon={<FileText className="size-4" />} onClick={report} data-testid="compact-report">{t('k.create_report')}</Button>
            <Link href={`/consultation?id=${c.id}`}><Button variant="secondary">{t('c.open')}</Button></Link>
          </div>
        )}
      </div>
      {takeover && safety && <SafetyTakeover safety={safety} onAcknowledge={() => { setTakeover(false); void post(`/consultations/${c.id}/acknowledge-safety`); }} />}
    </Card>
  );
}
