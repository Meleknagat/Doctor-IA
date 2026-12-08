'use client';
import { useState } from 'react';
import { CalendarClock, MapPin, Plus, Trash2, UserRound } from 'lucide-react';
import { del, patch, post, qs } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT } from '@/lib/i18n';
import { useProfile, useSession } from '@/lib/store';
import { fmtDateTime } from '@/lib/format';
import type { Appointment, Report } from '@/lib/types';
import { Badge, Button, Card, ConfirmButton, Empty, ErrorBox, Field, Input, Modal, PageHeader, Select, Spinner, Textarea, cx } from '@/components/ui';

function localInput(d: Date) {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}

export default function AppointmentsPage() {
  const t = useT();
  const locale = useSession((s) => s.locale);
  const profile = useProfile();
  const appts = useApi<Appointment[]>(profile ? `/appointments${qs({ profile_id: profile.id })}` : null);
  const reports = useApi<Report[]>(profile ? `/reports${qs({ profile_id: profile.id })}` : null);
  const clinicians = useApi<{ id: string; display_name: string }[]>('/clinicians');
  const [open, setOpen] = useState(false);
  const tomorrow = new Date(Date.now() + 86400000); tomorrow.setHours(10, 0, 0, 0);
  const [f, setF] = useState({ title: '', clinician_name: '', location: '', starts_at: localInput(tomorrow), notes: '', report_id: '', handoff: '' });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<unknown>(null);

  const add = async () => {
    if (!profile) return;
    setBusy(true); setErr(null);
    try {
      await post('/appointments', {
        profile_id: profile.id, title: f.title, clinician_name: f.clinician_name || null, location: f.location || null,
        starts_at: new Date(f.starts_at).toISOString(), notes: f.notes || null, report_id: f.report_id || null, handoff_clinician_id: f.handoff || null,
      });
      if (f.handoff && f.report_id) await post(`/reports/${f.report_id}/share`, { clinician_id: f.handoff, message: f.title });
      setOpen(false);
      setF({ ...f, title: '', clinician_name: '', location: '', notes: '', report_id: '', handoff: '' });
      appts.reload();
    } catch (e) { setErr(e); } finally { setBusy(false); }
  };
  const setStatus = async (a: Appointment, status: Appointment['status']) => { await patch(`/appointments/${a.id}`, { status }); appts.reload(); };

  const now = Date.now();
  const upcoming = (appts.data ?? []).filter((a) => a.status === 'planned' && new Date(a.starts_at).getTime() >= now - 3600000);
  const past = (appts.data ?? []).filter((a) => !upcoming.includes(a)).reverse();

  const card = (a: Appointment) => (
    <Card key={a.id} as="article" className={cx('p-5', a.status === 'cancelled' && 'opacity-60')}>
      <div className="flex flex-wrap items-start gap-3">
        <div className="rounded-xl bg-ink-900 text-bone-50 px-3 py-2 text-center min-w-16">
          <div className="text-[11px] eyebrow !tracking-[0.06em] text-bone-200">{new Date(a.starts_at).toLocaleDateString(locale === 'ar' ? 'ar-TN' : locale, { month: 'short' })}</div>
          <div className="font-display text-2xl leading-none tabular">{new Date(a.starts_at).getDate()}</div>
        </div>
        <div className="flex-1 min-w-48">
          <h3 className="font-display text-xl text-ink-900">{a.title}</h3>
          <div className="text-[13px] text-ink-500 flex flex-wrap gap-x-4 gap-y-1 mt-1">
            <span className="inline-flex items-center gap-1"><CalendarClock className="size-3.5" />{fmtDateTime(a.starts_at, locale)}</span>
            {a.clinician_name && <span className="inline-flex items-center gap-1"><UserRound className="size-3.5" />{a.clinician_name}</span>}
            {a.location && <span className="inline-flex items-center gap-1"><MapPin className="size-3.5" />{a.location}</span>}
          </div>
          {a.notes && <p className="text-[13.5px] text-ink-600 mt-2">{a.notes}</p>}
        </div>
        <Badge tone={a.status === 'done' ? 'ok' : a.status === 'cancelled' ? 'neutral' : 'clay'}>{a.status}</Badge>
      </div>
      {a.prep_questions.length > 0 && a.status === 'planned' && (
        <div className="mt-4 border-t hairline pt-3">
          <div className="eyebrow text-ink-400 mb-2">{t('ap.prep')}</div>
          <ol className="flex flex-col gap-1.5 text-[14px] text-ink-800 list-decimal ps-5">{a.prep_questions.map((q, i) => <li key={i}>{q}</li>)}</ol>
        </div>
      )}
      <div className="flex flex-wrap gap-2 mt-4">
        {a.status === 'planned' && <Button size="sm" variant="secondary" onClick={() => setStatus(a, 'done')}>{t('ap.done')}</Button>}
        {a.status === 'planned' && <Button size="sm" variant="ghost" onClick={() => setStatus(a, 'cancelled')}>{t('ap.cancel')}</Button>}
        {a.report_id && <a href={`/reports?id=${a.report_id}`} className="text-[13px] text-clay-600 underline self-center">{t('nav.reports')}</a>}
        <ConfirmButton size="sm" icon={<Trash2 className="size-3.5" />} className="ms-auto" onConfirm={async () => { await del(`/appointments/${a.id}`); appts.reload(); }}>{t('c.delete')}</ConfirmButton>
      </div>
    </Card>
  );

  return (
    <div className="max-w-4xl">
      <PageHeader eyebrow={profile?.display_name} title={t('ap.title')} actions={<Button icon={<Plus className="size-4" />} onClick={() => setOpen(true)} data-testid="appt-add">{t('ap.add')}</Button>} />
      {appts.error ? <ErrorBox error={appts.error} /> : appts.loading ? <Spinner /> : !appts.data?.length ? <Card><Empty icon={<CalendarClock className="size-6" />}>{t('c.none')}</Empty></Card> : (
        <div className="flex flex-col gap-4" data-testid="appt-list">
          {upcoming.map(card)}
          {past.length > 0 && <h2 className="eyebrow text-ink-400 mt-6">History</h2>}
          {past.map(card)}
        </div>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title={t('ap.add')}>
        <div className="flex flex-col gap-4">
          <Field label={t('tl.what')}>{(id) => <Input id={id} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} maxLength={120} data-testid="appt-title" />}</Field>
          <div className="grid sm:grid-cols-2 gap-3">
            <Field label={t('ap.when')}>{(id) => <Input id={id} type="datetime-local" value={f.starts_at} onChange={(e) => setF({ ...f, starts_at: e.target.value })} />}</Field>
            <Field label={t('ap.with')} hint={t('c.optional')}>{(id) => <Input id={id} value={f.clinician_name} onChange={(e) => setF({ ...f, clinician_name: e.target.value })} maxLength={120} />}</Field>
          </div>
          <Field label={t('ap.where')} hint={t('c.optional')}>{(id) => <Input id={id} value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} maxLength={200} />}</Field>
          <Field label={t('ap.attach')} hint={t('c.optional')}>{(id) => (
            <Select id={id} value={f.report_id} onChange={(e) => setF({ ...f, report_id: e.target.value })}>
              <option value="">—</option>
              {reports.data?.map((r) => <option key={r.id} value={r.id}>{r.title} · {r.created_at.slice(0, 10)}</option>)}
            </Select>
          )}</Field>
          {f.report_id && (
            <Field label={t('ap.handoff')} hint={t('c.optional')}>{(id) => (
              <Select id={id} value={f.handoff} onChange={(e) => setF({ ...f, handoff: e.target.value })}>
                <option value="">—</option>
                {clinicians.data?.map((c) => <option key={c.id} value={c.id}>{c.display_name}</option>)}
              </Select>
            )}</Field>
          )}
          <Field label="Notes" hint={t('c.optional')}>{(id) => <Textarea id={id} value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} maxLength={1000} />}</Field>
          <ErrorBox error={err} />
          <div className="flex justify-end gap-2"><Button variant="ghost" onClick={() => setOpen(false)}>{t('c.cancel')}</Button><Button onClick={add} loading={busy} disabled={!f.title.trim() || !f.starts_at} data-testid="appt-save">{t('c.save')}</Button></div>
        </div>
      </Modal>
    </div>
  );
}
