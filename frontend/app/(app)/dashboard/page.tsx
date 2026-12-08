'use client';
import Link from 'next/link';
import { ArrowRight, CalendarClock, FlaskConical, Stethoscope } from 'lucide-react';
import { qs } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT } from '@/lib/i18n';
import { useProfile, useSession } from '@/lib/store';
import { labLabel } from '@/lib/labs';
import { fmtDate, fmtDateTime, fmtRange, fmtRelative, isOut } from '@/lib/format';
import type { Appointment, Consultation, LabSeries, Medication } from '@/lib/types';
import { Badge, Button, Card, CardHeader, Empty, ErrorBox, PageHeader, Spinner, TriageBadge } from '@/components/ui';
import { MedsToday } from '@/components/records/MedsToday';

interface Insights { observations: { kind: string; text: string; why: string; suggestion: string }[] }

export default function Dashboard() {
  const t = useT();
  const locale = useSession((s) => s.locale);
  const me = useSession((s) => s.me);
  const profile = useProfile();
  const pid = profile?.id;
  const consults = useApi<Consultation[]>(pid ? `/consultations${qs({ profile_id: pid })}` : null);
  const appts = useApi<Appointment[]>(pid ? `/appointments${qs({ profile_id: pid })}` : null);
  const meds = useApi<Medication[]>(pid ? `/medications${qs({ profile_id: pid })}` : null);
  const labs = useApi<LabSeries[]>(pid ? `/labs${qs({ profile_id: pid })}` : null);
  const ins = useApi<Insights>(pid ? `/insights${qs({ profile_id: pid })}` : null);

  const next = appts.data?.filter((a) => a.status === 'planned' && new Date(a.starts_at) > new Date()).sort((a, b) => a.starts_at.localeCompare(b.starts_at))[0];
  const active = consults.data?.find((c) => c.status === 'active');
  const greetName = profile?.relationship === 'self' ? me?.user.display_name.split(' ')[0] : profile?.display_name;

  return (
    <>
      <PageHeader eyebrow={fmtDate(new Date().toISOString(), locale, { weekday: 'long', day: 'numeric', month: 'long' })} title={<>{t('d.hello')}, <em className="text-clay-600">{greetName}</em>.</>} />

      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Card className="!bg-ink-900 !border-ink-800 text-bone-100 overflow-hidden grain">
          <div className="p-7 md:p-9 flex flex-col gap-6 h-full">
            <div className="flex items-center gap-3 text-clay-300"><Stethoscope className="size-5" strokeWidth={1.6} /><span className="eyebrow">{t('nav.consultation')}</span></div>
            <div>
              <h2 className="font-display text-[2rem] leading-tight">{active ? t('d.resume') : t('d.start')}</h2>
              <p className="text-bone-200/80 mt-2 text-[15px]">{active ? `${active.chief_complaint ?? ''} · ${fmtRelative(active.created_at, locale)}` : t('d.start.d')}</p>
            </div>
            <div className="mt-auto flex flex-wrap gap-3">
              <Link href={active ? `/consultation?id=${active.id}` : '/consultation'}><Button variant="clay" size="lg" icon={<ArrowRight className="size-4 rtl:rotate-180" />}>{active ? t('d.resume') : t('l.cta')}</Button></Link>
              <Link href="/symptom-checker"><Button variant="light" size="lg">{t('nav.symptom')}</Button></Link>
            </div>
          </div>
        </Card>

        <Card>
          <CardHeader eyebrow={t('d.next_appt')} title={next ? next.title : '—'} action={<Link href="/appointments" className="text-[13px] text-clay-600 hover:underline">{t('c.view_all')}</Link>} />
          <div className="px-5 pb-5">
            {appts.loading ? <Spinner /> : next ? (
              <div className="flex items-start gap-3">
                <CalendarClock className="size-5 text-ink-400 mt-0.5" strokeWidth={1.6} />
                <div className="text-[14px] text-ink-600">
                  <div className="text-ink-900 font-medium">{fmtDateTime(next.starts_at, locale)}</div>
                  {next.clinician_name && <div>{next.clinician_name}</div>}
                  {next.location && <div className="text-ink-400">{next.location}</div>}
                  {next.prep_questions.length > 0 && <Badge tone="clay" className="mt-2">{next.prep_questions.length} {t('ap.prep').toLowerCase()}</Badge>}
                </div>
              </div>
            ) : <p className="text-[14px] text-ink-400">{t('c.none')}</p>}
          </div>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-3 mt-6">
        <Card className="lg:col-span-2">
          <CardHeader eyebrow={t('nav.consultation')} title={t('d.recent')} action={<Link href="/reports" className="text-[13px] text-clay-600 hover:underline">{t('nav.reports')}</Link>} />
          {consults.error ? <div className="px-5 pb-5"><ErrorBox error={consults.error} onRetry={consults.reload} /></div> : consults.loading ? <Spinner /> : !consults.data?.length ? <Empty>{t('d.no_consult')}</Empty> : (
            <ul className="divide-y divide-ink-900/8">
              {consults.data.slice(0, 6).map((c) => (
                <li key={c.id}>
                  <Link href={`/consultation?id=${c.id}`} className="flex items-center gap-4 px-5 py-3.5 hover:bg-bone-200/40 transition">
                    <div className="flex-1 min-w-0">
                      <div className="text-[15px] text-ink-900 truncate">{c.chief_complaint || '—'}</div>
                      <div className="text-[12.5px] text-ink-400">{fmtDateTime(c.created_at, locale)} · {c.persona?.name} · {c.status}</div>
                    </div>
                    <TriageBadge level={c.triage_level} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card>
          <CardHeader eyebrow={t('nav.medications')} title={t('d.meds_today')} action={<Link href="/medications" className="text-[13px] text-clay-600 hover:underline">{t('c.view_all')}</Link>} />
          {meds.loading ? <Spinner /> : <MedsToday meds={meds.data ?? []} onChange={meds.reload} />}
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader eyebrow={t('nav.documents')} title={t('d.labs')} action={<Link href="/medical-documents" className="text-[13px] text-clay-600 hover:underline">{t('c.view_all')}</Link>} />
          {labs.loading ? <Spinner /> : !labs.data?.length ? <Empty icon={<FlaskConical className="size-6" />}>{t('c.none')}</Empty> : (
            <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-px bg-ink-900/8 border-t hairline">
              {labs.data.slice(0, 6).map((s) => (
                <div key={s.code} className="bg-bone-50 px-5 py-4">
                  <div className="text-[12.5px] text-ink-400 truncate">{labLabel(s.code, s.label, locale)}</div>
                  <div className="flex items-baseline gap-1.5 mt-1">
                    <span className={`font-display text-2xl tabular ${s.latest.flag === 'high' || s.latest.flag === 'low' ? 'text-urgent' : 'text-ink-900'}`}>{s.latest.value}</span>
                    <span className="text-[12px] text-ink-400">{s.unit}</span>
                    {isOut(s.latest.flag) && <Badge tone="warn" className="ms-auto">{s.latest.flag}</Badge>}
                  </div>
                  <div className="text-[11.5px] text-ink-400 mt-1">{t('doc.range')}: {fmtRange(s.latest.ref_low, s.latest.ref_high)} · {s.latest.collected_on ?? ''}</div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <CardHeader eyebrow={t('nav.insights')} title={t('d.observations')} action={<Link href="/health-insights" className="text-[13px] text-clay-600 hover:underline">{t('c.view_all')}</Link>} />
          <div className="px-5 pb-5 flex flex-col gap-4">
            {ins.loading ? <Spinner /> : !ins.data?.observations.length ? <p className="text-[14px] text-ink-400">{t('c.none')}</p> : ins.data.observations.slice(0, 3).map((o, i) => (
              <div key={i} className="border-s-2 border-clay-400 ps-3">
                <p className="text-[14px] text-ink-800">{o.text}</p>
                <p className="text-[12px] text-ink-400 mt-1">{o.why}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </>
  );
}
