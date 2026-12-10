'use client';
import Link from 'next/link';
import { useState } from 'react';
import dynamic from 'next/dynamic';
import { useRouter } from 'next/navigation';
import {
  ArrowRight, BrainCircuit, CalendarClock, FlaskConical, HeartPulse, MapPin, Pill,
  ShieldCheck, Sparkles, Stethoscope,
} from 'lucide-react';
import { post, qs } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT } from '@/lib/i18n';
import { useProfile, useSession } from '@/lib/store';
import { labLabel } from '@/lib/labs';
import { fmtDate, fmtDateTime, fmtRange, fmtRelative, isOut } from '@/lib/format';
import { regionLabel } from '@/lib/regions';
import { resolveQuality } from '@/lib/device';
import type { Appointment, Consultation, LabSeries, Medication, Prescription } from '@/lib/types';
import { Badge, Button, Card, CardHeader, ErrorBox, Spinner, TriageBadge } from '@/components/ui';
import { BodyMap2D } from '@/components/body/BodyMap2D';
import { MedsToday } from '@/components/records/MedsToday';
import { PrescriptionMessages } from '@/components/records/PrescriptionMessages';
import { WorkspaceBackdrop } from '@/components/shell/WorkspaceBackdrop';

const AnatomyViewer = dynamic(() => import('@/components/body/AnatomyViewer'), { ssr: false });

interface Insights { observations: { kind: string; text: string; why: string; suggestion: string }[] }

export default function Dashboard() {
  const t = useT();
  const router = useRouter();
  const locale = useSession((s) => s.locale);
  const quality = useSession((s) => s.quality);
  const me = useSession((s) => s.me);
  const profile = useProfile();
  const pid = profile?.id;
  const consults = useApi<Consultation[]>(pid ? `/consultations${qs({ profile_id: pid })}` : null);
  const appts = useApi<Appointment[]>(pid ? `/appointments${qs({ profile_id: pid })}` : null);
  const meds = useApi<Medication[]>(pid ? `/medications${qs({ profile_id: pid })}` : null);
  const prescriptions = useApi<Prescription[]>(me?.user.role === 'patient' ? '/prescriptions' : null);
  const labs = useApi<LabSeries[]>(pid ? `/labs${qs({ profile_id: pid })}` : null);
  const ins = useApi<Insights>(pid ? `/insights${qs({ profile_id: pid })}` : null);
  const [regions, setRegions] = useState<string[]>([]);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<unknown>(null);
  const [prescriptionBusyId, setPrescriptionBusyId] = useState('');
  const [prescriptionError, setPrescriptionError] = useState<unknown>(null);

  const next = appts.data?.filter((a) => a.status === 'planned' && new Date(a.starts_at) > new Date()).sort((a, b) => a.starts_at.localeCompare(b.starts_at))[0];
  const active = consults.data?.find((c) => c.status === 'active');
  const activeMedicationCount = meds.data?.filter((medication) => medication.active).length ?? 0;
  const useAnatomy3D = resolveQuality(quality, me?.user.low_bandwidth ?? false) !== 'off';
  const greetName = profile?.relationship === 'self' ? me?.user.display_name.split(' ')[0] : profile?.display_name;

  const startFocusedConsultation = async () => {
    if (!profile || !regions.length) return;
    setStarting(true);
    setStartError(null);
    try {
      const consultation = await post<Consultation>('/consultations', {
        profile_id: profile.id,
        persona_id: 'nour',
        language: locale,
        mode: 'text',
      });
      await post(`/consultations/${consultation.id}/turn`, { text: '', input_mode: 'bodymap', regions });
      router.push(`/consultation?id=${consultation.id}`);
    } catch (error) {
      setStartError(error);
      setStarting(false);
    }
  };
  const updatePrescription = async (prescription: Prescription, action: 'authorize' | 'cancel') => {
    setPrescriptionBusyId(prescription.id);
    setPrescriptionError(null);
    try {
      await post(`/prescriptions/${prescription.id}/${action}`, {});
      await prescriptions.reload();
    } catch (error) {
      setPrescriptionError(error);
    } finally {
      setPrescriptionBusyId('');
    }
  };

  return (
    <div className="role-workspace relative isolate -mx-4 -my-8 min-h-[calc(100dvh-5rem)] overflow-hidden px-4 py-8 text-ink-900 md:-mx-8 md:px-8 md:py-10" data-testid="patient-dashboard">
      <WorkspaceBackdrop scene="patient" />
      <div className="dashboard-stagger relative z-10 mx-auto max-w-7xl">
        <header className="mb-8 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
          <div>
            <p className="eyebrow flex items-center gap-2 text-brand-700">
              <span className="size-1.5 rounded-full bg-brand-500" />
              {fmtDate(new Date().toISOString(), locale, { weekday: 'long', day: 'numeric', month: 'long' })}
            </p>
            <h1 className="mt-3 font-display text-4xl leading-tight tracking-tight sm:text-5xl">
              {t('d.hello')}, <span className="text-brand-700">{greetName}</span>
            </h1>
            <p className="mt-2 max-w-xl text-sm leading-relaxed text-ink-600">{t('d.health_summary')}</p>
          </div>
          <Link href={active ? `/consultation?id=${active.id}` : '/consultation'}>
            <Button variant="clay" size="lg" icon={<ArrowRight className="size-4 rtl:rotate-180" />}>
              {active ? t('d.resume') : t('d.start')}
            </Button>
          </Link>
        </header>

        <section className="dashboard-card mb-6 overflow-hidden rounded-3xl border border-brand-600/10 bg-gradient-to-r from-[#eaf5ff] via-[#f5fbff] to-[#e8fbff] p-6 shadow-soft sm:p-8" data-testid="gastroai-dashboard-card">
          <div className="flex flex-col gap-5 md:flex-row md:items-center md:justify-between">
            <div className="flex items-start gap-4">
              <span className="grid size-12 shrink-0 place-items-center rounded-2xl border border-brand-600/10 bg-white text-brand-700 shadow-soft">
                <BrainCircuit className="size-6" aria-hidden />
              </span>
              <div>
                <p className="eyebrow text-brand-700">{t('ga.title')}</p>
                <h2 className="mt-2 max-w-2xl font-display text-2xl leading-tight sm:text-3xl">{t('ga.dashboard_title')}</h2>
                <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-600">{t('ga.dashboard_body')}</p>
              </div>
            </div>
            <Link href="/gastroai" className="shrink-0">
              <Button variant="primary" size="lg" icon={<ArrowRight className="size-4 rtl:rotate-180" />}>{t('ga.open')}</Button>
            </Link>
          </div>
        </section>

        <section className="mb-6 grid gap-4 lg:grid-cols-[1.55fr_1fr]" aria-label={t('d.health_summary')}>
          <div className="dashboard-card relative overflow-hidden rounded-3xl border border-brand-600/10 bg-gradient-to-br from-white via-white to-[#e8f6fb] p-6 shadow-soft sm:p-8">
            <div className="ambient-orb pointer-events-none absolute -right-10 -top-20 size-64 rounded-full bg-brand-500/10 blur-3xl" />
            <div className="relative flex h-full flex-col">
              <div className="flex items-center gap-2 text-brand-700">
                <Stethoscope className="size-4" aria-hidden />
                <span className="eyebrow">{t('nav.consultation')}</span>
              </div>
              <h2 className="mt-5 max-w-xl font-display text-3xl leading-tight sm:text-4xl">
                {active ? t('d.resume') : t('d.start')}
              </h2>
              <p className="mt-3 max-w-lg text-sm leading-relaxed text-ink-600">
                {active
                  ? `${active.chief_complaint ?? ''} · ${fmtRelative(active.created_at, locale)}`
                  : t('d.start.d')}
              </p>
              <div className="mt-7 flex flex-wrap gap-3">
                <Link href={active ? `/consultation?id=${active.id}` : '/consultation'}>
                  <Button variant="clay" icon={<ArrowRight className="size-4 rtl:rotate-180" />}>
                    {active ? t('d.resume') : t('l.cta')}
                  </Button>
                </Link>
                <Link href="/symptom-checker">
                  <Button variant="secondary">{t('nav.symptom')}</Button>
                </Link>
              </div>
              <div className="mt-auto flex items-center gap-2 pt-7 text-xs text-ink-500">
                <ShieldCheck className="size-4 text-brand-600" aria-hidden />
                {t('d.assistant_notice')}
              </div>
            </div>
          </div>

          <div className="dashboard-card rounded-3xl border border-ink-900/10 bg-white p-6 shadow-soft sm:p-7">
            <div className="flex items-center gap-2 text-brand-700">
              <CalendarClock className="size-4" aria-hidden />
              <span className="eyebrow">{t('d.next_appt')}</span>
            </div>
            {appts.loading ? <div className="mt-5"><Spinner /></div> : appts.error ? (
              <div className="mt-5"><ErrorBox error={appts.error} onRetry={appts.reload} /></div>
            ) : next ? (
              <div className="mt-5">
                <p className="font-display text-2xl leading-snug">{next.title}</p>
                <p className="mt-3 text-sm text-ink-700">{fmtDateTime(next.starts_at, locale)}</p>
                {next.clinician_name && <p className="mt-1 text-sm text-ink-600">{next.clinician_name}</p>}
                {next.location && <p className="mt-2 flex items-center gap-1.5 text-xs text-ink-500"><MapPin className="size-3.5" aria-hidden />{next.location}</p>}
                <Link href="/appointments" className="mt-5 inline-flex items-center gap-2 text-sm text-brand-700 hover:text-brand-900">
                  {t('c.view_all')} <ArrowRight className="size-3.5 rtl:rotate-180" aria-hidden />
                </Link>
              </div>
            ) : (
              <div className="mt-5">
                <p className="font-display text-2xl">{t('d.no_upcoming')}</p>
                <p className="mt-2 text-sm text-ink-500">{t('d.appointment_note')}</p>
                <Link href="/appointments" className="mt-5 inline-flex items-center gap-2 text-sm text-brand-700 hover:text-brand-900">
                  {t('c.view_all')} <ArrowRight className="size-3.5 rtl:rotate-180" aria-hidden />
                </Link>
              </div>
            )}
          </div>
        </section>

        <section className="mb-6 grid gap-4 sm:grid-cols-2" aria-label={t('d.health_summary')}>
          <div className="dashboard-card flex items-center gap-4 rounded-2xl border border-ink-900/10 bg-white px-5 py-4 shadow-soft">
            <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-brand-600/10 text-brand-700"><HeartPulse className="size-5" aria-hidden /></span>
            <div>
              <p className="font-display text-2xl">{consults.data?.length ?? '—'}</p>
              <p className="text-xs text-ink-500">{t('d.recorded_visits')}</p>
            </div>
          </div>
          <div className="dashboard-card flex items-center gap-4 rounded-2xl border border-ink-900/10 bg-white px-5 py-4 shadow-soft">
            <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-cyan-100 text-cyan-700"><Pill className="size-5" aria-hidden /></span>
            <div>
              <p className="font-display text-2xl">{meds.data ? activeMedicationCount : '—'}</p>
              <p className="text-xs text-ink-500">{t('d.active_medicines')}</p>
            </div>
          </div>
        </section>

        <section className="mb-6 grid gap-4 lg:grid-cols-[1fr_1.15fr]" aria-labelledby="body-check-heading">
          <div className="dashboard-card rounded-3xl border border-ink-900/10 bg-white p-6 shadow-soft sm:p-7">
            <div className="flex items-center gap-2 text-brand-700">
              <Sparkles className="size-4" aria-hidden />
              <span className="eyebrow">{t('d.quick_check')}</span>
            </div>
            <h2 id="body-check-heading" className="mt-3 font-display text-2xl">{t('d.map_title')}</h2>
            <p className="mt-2 text-sm leading-relaxed text-ink-600">{t('d.map_help')}</p>
            <div className="mt-5 rounded-2xl border border-ink-900/10 bg-bone-50 p-3 text-ink-900">
              {useAnatomy3D
                ? <div className="h-[300px] sm:h-[340px]"><AnatomyViewer value={regions} onChange={setRegions} locale={locale} className="!h-full" /></div>
                : <BodyMap2D value={regions} onChange={setRegions} className="[&_svg]:h-[300px] sm:[&_svg]:h-[340px]" />}
            </div>
            <div className="mt-4 flex min-h-7 flex-wrap gap-2" data-testid="dashboard-selected-regions">
              {regions.map((region) => (
                <Badge key={region} tone="clay">{regionLabel(region, locale)}</Badge>
              ))}
            </div>
            {startError !== null && <div className="mt-3"><ErrorBox error={startError} /></div>}
            <Button
              className="mt-4 w-full"
              variant="clay"
              disabled={!regions.length || !profile}
              loading={starting}
              icon={<ArrowRight className="size-4 rtl:rotate-180" />}
              onClick={startFocusedConsultation}
              data-testid="dashboard-map-start"
            >
              {t('d.start_mapped_consult')}
            </Button>
            <p className="mt-3 text-center text-xs leading-relaxed text-ink-500">{t('d.map_disclaimer')}</p>
          </div>

          <div className="dashboard-card rounded-3xl border border-ink-900/10 bg-white p-6 shadow-soft sm:p-7">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="eyebrow text-brand-700">{t('d.recent')}</p>
                <h2 className="mt-2 font-display text-2xl">{t('d.latest_activity')}</h2>
              </div>
              <Link href="/reports" className="shrink-0 text-sm text-brand-700 hover:text-brand-900">{t('c.view_all')}</Link>
            </div>
            <div className="mt-5">
              {consults.error ? <ErrorBox error={consults.error} onRetry={consults.reload} /> : consults.loading ? <Spinner /> : !consults.data?.length ? (
                <div className="rounded-2xl border border-dashed border-ink-900/15 bg-bone-50 p-5 text-sm text-ink-500">{t('d.no_consult')}</div>
              ) : (
                <ul className="divide-y divide-ink-900/10" data-testid="dashboard-consultations">
                  {consults.data.slice(0, 5).map((consultation) => (
                    <li key={consultation.id}>
                      <Link href={`/consultation?id=${consultation.id}`} className="flex items-center gap-3 rounded-xl px-2 py-4 transition hover:bg-brand-600/5">
                        <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-brand-600/10 text-brand-700"><Stethoscope className="size-4" aria-hidden /></span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm font-medium text-ink-900">{consultation.chief_complaint || t('d.consultation_label')}</span>
                          <span className="mt-1 block text-xs text-ink-500">{fmtDateTime(consultation.created_at, locale)} · {consultation.persona?.name}</span>
                        </span>
                        <TriageBadge level={consultation.triage_level} />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </section>

        <Card className="mb-6" data-testid="patient-prescriptions">
          <CardHeader title={t('rx.title')} eyebrow={t('rx.authorize_notice')} />
          {prescriptionError !== null && <div className="px-5 pb-3"><ErrorBox error={prescriptionError} /></div>}
          {prescriptions.error ? <div className="px-5 pb-5"><ErrorBox error={prescriptions.error} onRetry={prescriptions.reload} /></div> : prescriptions.loading ? <Spinner /> : !prescriptions.data?.length ? (
            <div className="px-5 pb-5 text-sm text-ink-500">{t('rx.empty')}</div>
          ) : (
            <ul className="divide-y divide-ink-900/8">
              {prescriptions.data.map((prescription) => (
                <li key={prescription.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-start">
                  <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-violet-100 text-violet-700"><Pill className="size-5" aria-hidden /></span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="font-medium text-ink-900">{prescription.items.map((item) => item.name).join(', ')}</p>
                      <Badge tone={prescription.status === 'awaiting_patient_authorization' ? 'warn' : prescription.status === 'dispensed' ? 'ok' : 'neutral'}>
                        {prescription.status === 'awaiting_patient_authorization' ? t('rx.awaiting_patient_authorization') : prescription.status.replace(/_/g, ' ')}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-ink-500">{t('rx.prescriber')}: {prescription.clinician_name ?? '—'} · {t('rx.pharmacy')}: {prescription.pharmacy_name ?? '—'}</p>
                    <ul className="mt-3 space-y-1 text-sm text-ink-700">
                      {prescription.items.map((item) => (
                        <li key={item.id}>{item.name}{item.strength ? ` · ${item.strength}` : ''} · {item.dosage} · {item.frequency} · {item.duration} · ×{item.quantity}</li>
                      ))}
                    </ul>
                    {prescription.pharmacy_response && <p className="mt-2 text-sm text-ink-600">{prescription.pharmacy_response}</p>}
                    {prescription.status === 'awaiting_patient_authorization' && (
                      <p className="mt-2 text-xs text-ink-500">{t('rx.authorize_notice')}</p>
                    )}
                    {prescription.patient_authorized_at && <PrescriptionMessages prescriptionId={prescription.id} />}
                  </div>
                  {prescription.status === 'awaiting_patient_authorization' && (
                    <div className="flex shrink-0 flex-wrap gap-2">
                      <Button size="sm" loading={prescriptionBusyId === prescription.id} disabled={!!prescriptionBusyId} onClick={() => updatePrescription(prescription, 'authorize')}>
                        {t('rx.authorize')}
                      </Button>
                      <Button size="sm" variant="secondary" disabled={!!prescriptionBusyId} onClick={() => updatePrescription(prescription, 'cancel')}>
                        {t('rx.cancel')}
                      </Button>
                    </div>
                  )}
                  {prescription.status === 'sent' && (
                    <Button size="sm" variant="secondary" loading={prescriptionBusyId === prescription.id} disabled={!!prescriptionBusyId} onClick={() => updatePrescription(prescription, 'cancel')}>
                      {t('rx.cancel')}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>

        <section className="mb-6 grid gap-4 lg:grid-cols-[1fr_1.15fr]">
          <Card className="dashboard-card overflow-hidden">
            <CardHeader eyebrow={t('nav.medications')} title={t('d.meds_today')} action={<Link href="/medications" className="text-[13px] text-clay-600 hover:underline">{t('c.view_all')}</Link>} />
            {meds.error ? <div className="px-5 pb-5"><ErrorBox error={meds.error} onRetry={meds.reload} /></div> : meds.loading ? <Spinner /> : <MedsToday meds={meds.data ?? []} onChange={meds.reload} />}
          </Card>

          <div className="dashboard-card rounded-3xl border border-ink-900/10 bg-white p-6 shadow-soft sm:p-7">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="eyebrow text-brand-700">{t('nav.documents')}</p>
                <h2 className="mt-2 font-display text-2xl">{t('d.labs')}</h2>
              </div>
              <Link href="/medical-documents" className="shrink-0 text-sm text-brand-700 hover:text-brand-900">{t('c.view_all')}</Link>
            </div>
            {labs.error ? <div className="mt-5"><ErrorBox error={labs.error} onRetry={labs.reload} /></div> : labs.loading ? <div className="mt-5"><Spinner /></div> : !labs.data?.length ? (
              <p className="mt-5 text-sm text-ink-500">{t('c.none')}</p>
            ) : (
              <div className="mt-5 grid gap-3 sm:grid-cols-2">
                {labs.data.slice(0, 4).map((series) => (
                  <div key={series.code} className="rounded-2xl border border-ink-900/10 bg-bone-50 p-4">
                    <p className="truncate text-xs text-ink-500">{labLabel(series.code, series.label, locale)}</p>
                    <div className="mt-2 flex items-baseline gap-1.5">
                      <span className={`font-display text-2xl tabular ${series.latest.flag === 'high' || series.latest.flag === 'low' ? 'text-amber-700' : 'text-ink-900'}`}>{series.latest.value}</span>
                      <span className="text-xs text-ink-500">{series.unit}</span>
                      {isOut(series.latest.flag) && <Badge tone="warn" className="ms-auto">{series.latest.flag}</Badge>}
                    </div>
                    <p className="mt-1 text-[11px] text-ink-500">{t('doc.range')}: {fmtRange(series.latest.ref_low, series.latest.ref_high)} · {series.latest.collected_on ?? ''}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        <section className="grid gap-4 lg:grid-cols-[1fr_auto]">
          <div className="dashboard-card rounded-3xl border border-ink-900/10 bg-white p-6 shadow-soft sm:p-7">
            <p className="eyebrow text-brand-700">{t('nav.insights')}</p>
            <h2 className="mt-2 font-display text-2xl">{t('d.observations')}</h2>
            {ins.error ? <div className="mt-4"><ErrorBox error={ins.error} onRetry={ins.reload} /></div> : ins.loading ? <div className="mt-4"><Spinner /></div> : !ins.data?.observations.length ? (
              <p className="mt-3 text-sm text-ink-500">{t('c.none')}</p>
            ) : (
              <ul className="mt-4 grid gap-3 sm:grid-cols-2">
                {ins.data.observations.slice(0, 4).map((observation, index) => (
                  <li key={`${observation.kind}-${index}`} className="rounded-2xl border border-ink-900/10 bg-bone-50 p-4">
                    <p className="text-sm text-ink-800">{observation.text}</p>
                    <p className="mt-2 text-xs leading-relaxed text-ink-500">{observation.why}</p>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div className="dashboard-card flex flex-col justify-center rounded-3xl border border-brand-600/10 bg-gradient-to-br from-[#e8f6fb] to-white p-6 sm:min-w-64">
            <FlaskConical className="size-6 text-brand-700" aria-hidden />
            <p className="mt-4 font-display text-xl">{t('d.share_title')}</p>
            <p className="mt-2 max-w-xs text-sm leading-relaxed text-ink-600">{t('d.share_help')}</p>
            <Link href="/care-team" className="mt-5 inline-flex items-center gap-2 text-sm text-brand-700 hover:text-brand-900">
              {t('nav.care_team')} <ArrowRight className="size-3.5 rtl:rotate-180" aria-hidden />
            </Link>
          </div>
        </section>
      </div>
    </div>
  );
}
