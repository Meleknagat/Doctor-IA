'use client';
import { useState } from 'react';
import { AlertTriangle, ExternalLink, Pill, Plus, Trash2, X } from 'lucide-react';
import { ApiError, del, patch, post, qs } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT } from '@/lib/i18n';
import { useProfile } from '@/lib/store';
import type { Medication } from '@/lib/types';
import { Badge, Button, Card, CardHeader, ConfirmButton, Empty, ErrorBox, Field, Input, Modal, PageHeader, Spinner, cx } from '@/components/ui';
import { MedsToday } from '@/components/records/MedsToday';

export default function MedicationsPage() {
  const t = useT();
  const profile = useProfile();
  const meds = useApi<Medication[]>(profile ? `/medications${qs({ profile_id: profile.id })}` : null);
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ name: '', strength: '', instructions: '', prescriber: '', time: '08:00' });
  const [times, setTimes] = useState<string[]>(['08:00']);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  const [added, setAdded] = useState<Medication | null>(null);

  const add = async () => {
    if (!profile) return;
    setBusy(true); setErr(null);
    try {
      const m = await post<Medication>('/medications', { profile_id: profile.id, name: f.name, strength: f.strength || null, instructions: f.instructions || null, prescriber: f.prescriber || null, reminder_times: times });
      setAdded(m);
      setOpen(false);
      setF({ name: '', strength: '', instructions: '', prescriber: '', time: '08:00' }); setTimes(['08:00']);
      meds.reload();
    } catch (e) { setErr(e as ApiError); } finally { setBusy(false); }
  };

  const toggle = async (m: Medication) => { await patch(`/medications/${m.id}`, { active: !m.active }); meds.reload(); };

  return (
    <div className="max-w-5xl">
      <PageHeader eyebrow={profile?.display_name} title={t('med.title')} lead={t('med.pharm')} actions={<Button icon={<Plus className="size-4" />} onClick={() => setOpen(true)} data-testid="med-add">{t('med.add')}</Button>} />
      {added && added.allergy_warnings.length > 0 && (
        <div role="alert" className="mb-6 rounded-2xl border border-urgent/30 bg-urgent-bg p-4 flex gap-3 text-[14px]">
          <AlertTriangle className="size-5 text-urgent shrink-0" />
          <div><div className="font-medium text-ink-900">{t('med.allergy')}: {added.name}</div><div className="text-ink-600">{added.allergy_warnings.map((w) => w.reason.startsWith('class:') ? `${w.allergy} (${t('med.same_class')})` : w.allergy).join(', ')} — {t('med.pharm')}</div></div>
        </div>
      )}
      <div className="grid lg:grid-cols-[1fr_1.3fr] gap-6 items-start">
        <Card><CardHeader title={t('d.meds_today')} />{meds.loading ? <Spinner /> : <MedsToday meds={meds.data ?? []} onChange={meds.reload} />}</Card>
        <Card>
          <CardHeader title={t('med.title')} />
          {meds.error ? <div className="p-5"><ErrorBox error={meds.error} /></div> : meds.loading ? <Spinner /> : !meds.data?.length ? <Empty scene="prescriptions">{t('c.none')}</Empty> : (
            <ul className="divide-y divide-ink-900/8" data-testid="med-list">
              {meds.data.map((m) => {
                const week = m.logs.length;
                const taken = m.logs.filter((l) => l.status === 'taken').length;
                return (
                  <li key={m.id} className={cx('px-5 py-4', !m.active && 'opacity-60')}>
                    <div className="flex items-start gap-3">
                      <div className="flex-1 min-w-0">
                        <div className="text-[15px] text-ink-900 font-medium">{m.name} {m.strength && <span className="font-normal text-ink-500">· {m.strength}</span>}</div>
                        {m.instructions && <div className="text-[13px] text-ink-600">{m.instructions}</div>}
                        <div className="flex flex-wrap items-center gap-1.5 mt-2">
                          <Badge tone={m.source === 'dispensed' ? 'ok' : 'neutral'}>
                            {m.source === 'dispensed' ? t('med.source_dispensed') : t('med.source_record')}
                          </Badge>
                          {m.reminder_times.map((x) => <Badge key={x} className="font-mono">{x}</Badge>)}
                          {week > 0 && <Badge tone="ok">{taken}/{week} · 7d</Badge>}
                          {!m.active && <Badge>{m.stopped_on}</Badge>}
                        </div>
                        {m.allergy_warnings.length > 0 && <p className="mt-2 text-[12.5px] text-urgent flex items-center gap-1.5"><AlertTriangle className="size-3.5" /> {t('med.allergy')}: {m.allergy_warnings.map((w) => w.allergy).join(', ')}</p>}
                        <a href={m.info_url} target="_blank" rel="noopener noreferrer" className="mt-2 inline-flex items-center gap-1 text-[12.5px] text-clay-600 hover:underline">{t('med.info')} <ExternalLink className="size-3" /></a>
                      </div>
                      <div className="flex flex-col items-end gap-1">
                        <Button size="sm" variant="secondary" onClick={() => toggle(m)}>{m.active ? t('med.stop') : t('med.resume')}</Button>
                        <ConfirmButton size="sm" icon={<Trash2 className="size-3.5" />} onConfirm={async () => { await del(`/medications/${m.id}`); meds.reload(); }}>{t('c.delete')}</ConfirmButton>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title={t('med.add')}>
        <div className="flex flex-col gap-4">
          <Field label={t('med.name')}>{(id) => <Input id={id} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} maxLength={120} data-testid="med-name" />}</Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label={t('med.strength')} hint={t('c.optional')}>{(id) => <Input id={id} value={f.strength} onChange={(e) => setF({ ...f, strength: e.target.value })} maxLength={60} />}</Field>
            <Field label="Prescriber" hint={t('c.optional')}>{(id) => <Input id={id} value={f.prescriber} onChange={(e) => setF({ ...f, prescriber: e.target.value })} maxLength={120} />}</Field>
          </div>
          <Field label={t('med.instructions')} hint={t('c.optional')}>{(id) => <Input id={id} value={f.instructions} onChange={(e) => setF({ ...f, instructions: e.target.value })} maxLength={300} />}</Field>
          <Field label={t('med.times')}>{(id) => (
            <div className="flex flex-wrap items-center gap-2">
              {times.map((x) => <Badge key={x} className="font-mono">{x}<button onClick={() => setTimes(times.filter((y) => y !== x))} aria-label={`remove ${x}`}><X className="size-3" /></button></Badge>)}
              <Input id={id} type="time" value={f.time} onChange={(e) => setF({ ...f, time: e.target.value })} className="!w-32" />
              <Button size="sm" variant="secondary" onClick={() => f.time && !times.includes(f.time) && setTimes([...times, f.time].sort())}>{t('c.add')}</Button>
            </div>
          )}</Field>
          <p className="text-[12.5px] text-ink-400">{t('med.pharm')}</p>
          <ErrorBox error={err} />
          <div className="flex justify-end gap-2"><Button variant="ghost" onClick={() => setOpen(false)}>{t('c.cancel')}</Button><Button onClick={add} loading={busy} disabled={!f.name.trim()} data-testid="med-save">{t('c.save')}</Button></div>
        </div>
      </Modal>
    </div>
  );
}
