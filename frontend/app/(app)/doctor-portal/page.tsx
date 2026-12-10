'use client';
import Link from 'next/link';
import { ArrowRight, BookOpen, CalendarClock, ClipboardCheck, ClipboardList, Lock, MessageCircle, Pill, ShieldCheck, Sparkles } from 'lucide-react';
import { useApi } from '@/lib/hooks';
import { useT, type TKey } from '@/lib/i18n';
import { useSession } from '@/lib/store';
import { fmtDateTime, fmtRelative } from '@/lib/format';
import { ApiError, post } from '@/lib/api';
import type { Assessment, Prescription, Report } from '@/lib/types';
import { Badge, Button, Card, CardHeader, Empty, ErrorBox, Field, Input, Spinner, Stat, TriageBadge } from '@/components/ui';
import { ClinicStage } from '@/components/three/ClinicStage';
import { PrescriptionMessages } from '@/components/records/PrescriptionMessages';
import { WorkspaceBackdrop } from '@/components/shell/WorkspaceBackdrop';
import { useEffect, useState, type FormEvent, type ReactNode } from 'react';

interface Stats { pending: number; urgent_pending: number; reviewed_by_me: number; total_shared: number; handoffs: number }
interface ActiveGrant { id: string; profile_id: string; display_name: string; scope: string; granted_at: string }
interface ClinicianPatient { profile_id: string; display_name: string; care_relationship_id: string | null; report_count: number }
interface PharmacyChoice { id: string; name: string }
interface CareRequest { id: string; display_name: string; requested_at: string }
interface AppointmentHandoff { id: string; patient_name: string; title: string; starts_at: string; status: 'planned' }
interface GastroSummary { id: string; patient_name: string; summary: string; created_at: string }
interface AssistantResponse {
  summary: string;
  review_points: string[];
  uncertainties: string[];
  sources: { id: string; title: string; publisher: string; url: string; excerpt: string }[];
  disclaimer: string;
}
type VerificationStatus = 'not_submitted' | 'pending_review' | 'admin_approved' | 'admin_rejected' | 'needs_information' | 'suspended';
const VERIFICATION_STATUS_LABELS: Record<VerificationStatus, TKey> = {
  not_submitted: 'cv.not_submitted',
  pending_review: 'cv.pending',
  admin_approved: 'cv.approved',
  admin_rejected: 'cv.rejected',
  needs_information: 'cv.needs_information',
  suspended: 'cv.suspended',
};

export default function DoctorPortal() {
  const t = useT();
  const { me, locale } = useSession();
  const [resubmitting, setResubmitting] = useState(false);
  const [resubmitError, setResubmitError] = useState<unknown>(null);
  const [patientQuery, setPatientQuery] = useState('');
  const [reportQuery, setReportQuery] = useState('');
  const [patientEmail, setPatientEmail] = useState('');
  const [inviteBusy, setInviteBusy] = useState(false);
  const [inviteError, setInviteError] = useState<unknown>(null);
  const [inviteMessage, setInviteMessage] = useState('');
  const [selectedReportId, setSelectedReportId] = useState('');
  const verification = useApi<{ status: VerificationStatus }>(me?.user.role === 'clinician' ? '/me/clinician-verification' : null);
  const approved = verification.data?.status === 'admin_approved';
  const canResubmit = verification.data?.status === 'admin_rejected' || verification.data?.status === 'needs_information' || verification.data?.status === 'suspended';
  const stats = useApi<Stats>(approved ? '/review/stats' : null);
  const queue = useApi<Report[]>(approved ? '/review/queue' : null);
  const activeGrants = useApi<ActiveGrant[]>(approved ? '/clinician/care-relationships' : null);
  const patients = useApi<ClinicianPatient[]>(approved ? '/clinician/patients' : null);
  const pharmacies = useApi<PharmacyChoice[]>(approved ? '/pharmacies' : null);
  const prescriptions = useApi<Prescription[]>(approved ? '/clinician/prescriptions' : null);
  const [selectedPatientId, setSelectedPatientId] = useState('');
  const selectedPatient = (patients.data ?? []).find((patient) => patient.profile_id === selectedPatientId) ?? patients.data?.[0] ?? null;
  const [rxOrganizationId, setRxOrganizationId] = useState('');
  const [rxName, setRxName] = useState('');
  const [rxStrength, setRxStrength] = useState('');
  const [rxForm, setRxForm] = useState('');
  const [rxDosage, setRxDosage] = useState('');
  const [rxRoute, setRxRoute] = useState('');
  const [rxFrequency, setRxFrequency] = useState('');
  const [rxDuration, setRxDuration] = useState('');
  const [rxQuantity, setRxQuantity] = useState('1');
  const [rxBusy, setRxBusy] = useState(false);
  const [rxError, setRxError] = useState<unknown>(null);
  const [rxSuccess, setRxSuccess] = useState(false);
  const patientReports = useApi<Report[]>(
    approved && selectedPatient ? `/clinician/patients/${selectedPatient.profile_id}/reports` : null,
  );
  const pendingCareRequests = useApi<CareRequest[]>(approved ? '/clinician/care-relationships/requests' : null);
  const gastroSummaries = useApi<GastroSummary[]>(approved ? '/gastroai/shared-summaries' : null);
  const appointmentHandoffs = useApi<AppointmentHandoff[]>(approved ? '/clinician/appointments' : null);
  useEffect(() => {
    if (!rxOrganizationId && pharmacies.data?.length) {
      setRxOrganizationId(pharmacies.data[0].id);
    }
  }, [pharmacies.data, rxOrganizationId]);
  const requestReviewAgain = async () => {
    setResubmitting(true);
    setResubmitError(null);
    try {
      await post('/clinician-verification/request', {});
      await verification.reload();
    } catch (error) {
      setResubmitError(error);
    } finally {
      setResubmitting(false);
    }
  };
  const invitePatient = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setInviteBusy(true);
    setInviteError(null);
    setInviteMessage('');
    try {
      await post('/clinician/care-relationships/invite', { email: patientEmail });
      setInviteMessage(t('p.invite_patient_sent'));
      setPatientEmail('');
    } catch (error) {
      setInviteError(error);
    } finally {
      setInviteBusy(false);
    }
  };
  const createPrescription = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedPatient?.care_relationship_id || !rxOrganizationId) return;
    setRxBusy(true);
    setRxError(null);
    setRxSuccess(false);
    try {
      await post<Prescription>('/prescriptions', {
        profile_id: selectedPatient.profile_id,
        organization_id: rxOrganizationId,
        items: [{
          name: rxName,
          strength: rxStrength || null,
          form: rxForm,
          dosage: rxDosage,
          route: rxRoute,
          frequency: rxFrequency,
          duration: rxDuration,
          quantity: Number(rxQuantity),
        }],
      });
      setRxName('');
      setRxStrength('');
      setRxForm('');
      setRxDosage('');
      setRxRoute('');
      setRxFrequency('');
      setRxDuration('');
      setRxQuantity('1');
      setRxSuccess(true);
      await prescriptions.reload();
    } catch (error) {
      setRxError(error);
    } finally {
      setRxBusy(false);
    }
  };
  if (me && me.user.role !== 'clinician') return <ErrorBox error={{ code: 'forbidden: clinician role required' }} />;
  const pending = (queue.data ?? []).filter((r) => r.status === 'shared').sort((a, b) => (b.triage_level === 'emergency' || b.triage_level === 'urgent' ? 1 : 0) - (a.triage_level === 'emergency' || a.triage_level === 'urgent' ? 1 : 0));
  const normalizedPatientQuery = patientQuery.trim().toLocaleLowerCase(locale);
  const matchingGrants = (activeGrants.data ?? []).filter((grant) =>
    grant.display_name.toLocaleLowerCase(locale).includes(normalizedPatientQuery),
  );
  const normalizedReportQuery = reportQuery.trim().toLocaleLowerCase(locale);
  const matchingReports = pending.filter((report) =>
    `${report.title} ${report.patient?.display_name ?? ''}`.toLocaleLowerCase(locale).includes(normalizedReportQuery),
  );
  const matchingPatients = (patients.data ?? []).filter((patient) =>
    patient.display_name.toLocaleLowerCase(locale).includes(normalizedPatientQuery),
  );
  const matchingPatientReports = (patientReports.data ?? []).filter((report) =>
    report.title.toLocaleLowerCase(locale).includes(normalizedReportQuery),
  );
  const toolReports = [...matchingPatientReports, ...matchingReports].filter(
    (report, index, rows) => rows.findIndex((candidate) => candidate.id === report.id) === index,
  );
  const selectedToolReport = toolReports.find((report) => report.id === selectedReportId) ?? toolReports[0] ?? null;
  return (
    <div className="role-workspace relative isolate -mx-4 -my-8 min-h-[calc(100dvh-5rem)] overflow-hidden px-4 py-8 text-ink-900 md:-mx-8 md:px-8 md:py-10">
      <WorkspaceBackdrop scene="doctor" />
      <div className="dashboard-stagger relative z-10 mx-auto max-w-7xl">
      <header className="mb-7 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
        <div>
          <p className="eyebrow text-brand-700">{me?.user.display_name}</p>
          <h1 className="mt-2 font-display text-4xl leading-tight tracking-tight sm:text-5xl">{t('p.title')}</h1>
          <p className="mt-2 inline-flex items-center gap-2 text-sm text-ink-600"><Lock className="size-4 text-brand-600" aria-hidden /> {t('p.only_shared')}</p>
        </div>
        <Link href="/clinical-review"><Button variant="secondary" icon={<ArrowRight className="size-4 rtl:rotate-180" />}>{t('nav.review')}</Button></Link>
      </header>
      <section className="dashboard-card mb-8 overflow-hidden rounded-[1.75rem] border border-ink-900/10 bg-white text-ink-900 shadow-soft lg:grid lg:grid-cols-[1.05fr_.95fr]" data-testid="clinician-cockpit">
        <div className="relative min-h-[300px] bg-[#dceaf5] sm:min-h-[360px]" data-testid="clinician-avatar-stage">
          <ClinicStage avatar="adam" phase="consultation" className="absolute inset-0" />
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-ink-950/85 via-ink-950/10 to-ink-950/10" />
          <div className="absolute bottom-5 start-5 end-5">
            <p className="eyebrow text-emerald-100">{t('p.cockpit_eyebrow')}</p>
            <h2 className="mt-2 max-w-md font-display text-3xl leading-tight sm:text-4xl">{t('p.cockpit_title')}</h2>
          </div>
          <div className="absolute end-4 top-4 inline-flex items-center gap-2 rounded-full border border-white/40 bg-ink-950/65 px-3 py-1.5 text-xs text-white backdrop-blur">
            <ShieldCheck className="size-4 text-emerald-200" aria-hidden /> {t('p.cockpit_status')}
          </div>
        </div>
        <div className="flex flex-col justify-center gap-5 p-6 sm:p-8">
          <p className="max-w-lg text-sm leading-relaxed text-ink-600">{t('p.cockpit_lead')}</p>
          <div className="rounded-2xl border border-ink-900/10 bg-bone-50 p-4" data-testid="clinician-authorized-patients">
            <p className="eyebrow text-ink-500">{t('p.authorized_title')}</p>
            {verification.loading ? <Spinner /> : verification.error ? <div className="mt-3"><ErrorBox error={verification.error} onRetry={verification.reload} /></div> :
              !approved ? <div className="mt-2 space-y-2">
                <Badge tone={verification.data?.status === 'pending_review' ? 'warn' : verification.data?.status === 'not_submitted' ? 'neutral' : 'bad'}>
                  {verification.data ? t(VERIFICATION_STATUS_LABELS[verification.data.status]) : t('cv.not_submitted')}
                </Badge>
                <p className="text-sm text-ink-600">{t('ct.not_approved')}</p>
                {canResubmit && <Button variant="secondary" size="sm" loading={resubmitting} disabled={resubmitting} onClick={requestReviewAgain}>{t('cv.request_again')}</Button>}
                {!!resubmitError && <ErrorBox error={resubmitError} />}
              </div> :
                <p className="mt-2 font-display text-3xl text-ink-900" data-testid="authorized-patient-count">
                  {activeGrants.loading || activeGrants.error ? '—' : activeGrants.data?.length ?? 0}
                </p>}
            <p className="mt-1 text-xs text-ink-500">{t('p.authorized_scope')}</p>
          </div>
          {approved && <div className="flex flex-wrap gap-2">
            <Link href="/care-team"><Button variant="clay" icon={<ArrowRight className="size-4 rtl:rotate-180" />}>{t('p.open_care_team')}</Button></Link>
            <Link href="/clinical-review"><Button variant="secondary">{t('nav.review')}</Button></Link>
          </div>}
        </div>
      </section>
      {!!stats.error && <ErrorBox error={stats.error} />}
      {!!pendingCareRequests.error && <div className="mb-4"><ErrorBox error={pendingCareRequests.error} onRetry={pendingCareRequests.reload} /></div>}
      <div className="grid grid-cols-2 gap-3 mb-8 lg:grid-cols-5" data-testid="portal-stats">
        <Stat label={t('p.pending')} value={stats.data?.pending ?? '—'} />
        <Stat label={t('p.urgent')} value={stats.data?.urgent_pending ?? '—'} tone={(stats.data?.urgent_pending ?? 0) > 0 ? 'alert' : 'default'} />
        <Stat label={t('p.reviewed')} value={stats.data?.reviewed_by_me ?? '—'} />
        <Stat label={t('p.handoffs')} value={stats.data?.handoffs ?? '—'} />
        <Stat label={t('p.connection_requests')} value={pendingCareRequests.data?.length ?? '—'} />
      </div>
      {approved && <Card className="mb-6" data-testid="clinician-invite-patient">
        <CardHeader title={t('p.invite_patient')} eyebrow={t('p.invite_patient_notice')} />
        <form className="flex flex-col gap-4 px-5 pb-5 sm:flex-row sm:items-end" onSubmit={invitePatient}>
          <Field className="min-w-0 flex-1" label={t('p.patient_email')}>{(id) => (
            <Input
              id={id}
              type="email"
              autoComplete="email"
              required
              value={patientEmail}
              onChange={(event) => setPatientEmail(event.target.value)}
              data-testid="clinician-patient-email"
            />
          )}</Field>
          <Button type="submit" loading={inviteBusy} disabled={!patientEmail.trim()} data-testid="clinician-invite-submit">
            {t('p.invite_patient_action')}
          </Button>
        </form>
        {!!inviteError && <div className="px-5 pb-4"><ErrorBox error={inviteError} /></div>}
        {inviteMessage && <p className="px-5 pb-5 text-sm text-routine" role="status">{inviteMessage}</p>}
      </Card>}
      <Card className="mb-8">
        <CardHeader
          title={t('p.authorized_title')}
          eyebrow={t('p.authorized_scope')}
          action={<div className="flex flex-wrap items-center justify-end gap-3">
            <label>
              <span className="sr-only">{t('p.search_patients')}</span>
              <input
                type="search"
                value={patientQuery}
                onChange={(event) => setPatientQuery(event.target.value)}
                placeholder={t('p.search_patients')}
                aria-label={t('p.search_patients')}
                data-testid="clinician-patient-search"
                className="h-9 w-44 rounded-full border hairline bg-white px-3 text-sm text-ink-900 placeholder:text-ink-400"
              />
            </label>
            <Link href="/care-team" className="text-[13px] text-clay-600 hover:underline">{t('c.view_all')}</Link>
          </div>}
        />
        {!!activeGrants.error && <div className="px-5"><ErrorBox error={activeGrants.error} onRetry={activeGrants.reload} /></div>}
        {activeGrants.loading ? <Spinner /> : activeGrants.error ? null : !activeGrants.data?.length ? <Empty scene="patients">{t('ct.patient_empty')}</Empty> : (
          <ul className="divide-y divide-ink-900/8" data-testid="clinician-authorized-patient-list">
            {matchingGrants.map((grant) => (
              <li key={grant.id}>
                <Link href={`/care-team#grant-${grant.id}`} className="flex flex-wrap items-center gap-3 px-5 py-3.5 hover:bg-bone-200/40 transition">
                  <span className="flex-1 font-medium text-ink-900">{grant.display_name}</span>
                  <span className="text-xs text-ink-500">{t('ct.active')} · {fmtRelative(grant.granted_at, locale)}</span>
                </Link>
              </li>
            ))}
            {!matchingGrants.length && <li className="px-5 py-4 text-sm text-ink-500">{t('p.no_matching_patients')}</li>}
          </ul>
        )}
      </Card>
      {approved && <Card className="mb-8" data-testid="clinician-patient-files">
        <CardHeader
          title={t('p.patient_files')}
          eyebrow={selectedPatient?.display_name ?? t('p.patient_files_empty')}
          action={<span className="text-xs text-ink-500">{patients.data?.length ?? 0}</span>}
        />
        {patients.error ? <div className="px-5 pb-5"><ErrorBox error={patients.error} onRetry={patients.reload} /></div> : patients.loading ? <Spinner /> :
          !patients.data?.length ? <Empty scene="patients">{t('p.patient_files_none')}</Empty> : (
            <div className="grid gap-5 px-5 pb-5 lg:grid-cols-[minmax(220px,.7fr)_minmax(0,1.3fr)]">
              <nav aria-label={t('p.patient_files')} className="max-h-72 space-y-2 overflow-auto">
                {matchingPatients.map((patient) => (
                  <button
                    key={patient.profile_id}
                    type="button"
                    aria-pressed={selectedPatient?.profile_id === patient.profile_id}
                    onClick={() => { setSelectedPatientId(patient.profile_id); setSelectedReportId(''); }}
                    className={`flex w-full items-center justify-between gap-3 rounded-xl border px-3 py-3 text-start transition ${selectedPatient?.profile_id === patient.profile_id ? 'border-brand-600/30 bg-brand-600/5' : 'border-ink-900/10 bg-white hover:bg-bone-50'}`}
                    data-testid={`clinician-patient-file-${patient.profile_id}`}
                  >
                    <span className="min-w-0 truncate font-medium text-ink-900">{patient.display_name}</span>
                    <Badge tone={patient.report_count ? 'ok' : 'neutral'}>{patient.report_count}</Badge>
                  </button>
                ))}
                {!matchingPatients.length && <p className="py-4 text-sm text-ink-500">{t('p.no_matching_patients')}</p>}
              </nav>
              <section aria-label={t('p.patient_reports')}>
                <h3 className="mb-3 font-medium text-ink-900">{t('p.patient_reports')}</h3>
                {patientReports.error ? <ErrorBox error={patientReports.error} onRetry={patientReports.reload} /> : patientReports.loading ? <Spinner /> :
                  !patientReports.data?.length ? <Empty scene="reports">{t('p.no_patient_reports')}</Empty> : !matchingPatientReports.length ? <Empty scene="search">{t('p.no_matching_reports')}</Empty> : (
                    <ul className="divide-y divide-ink-900/8 rounded-xl border border-ink-900/10 bg-white">
                      {matchingPatientReports.map((report) => (
                        <li key={report.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                          <button
                            type="button"
                            onClick={() => setSelectedReportId(report.id)}
                            aria-pressed={selectedToolReport?.id === report.id}
                            className="min-w-0 flex-1 text-start"
                            data-testid={`clinician-patient-report-${report.id}`}
                          >
                            <span className="block truncate text-sm font-medium text-ink-900">{report.title}</span>
                            <span className="mt-1 block text-xs text-ink-500">{fmtDateTime(report.created_at, locale)}</span>
                          </button>
                          <Badge tone={report.status === 'shared' ? 'clay' : 'neutral'}>{report.status_label[locale] ?? report.status}</Badge>
                          <Link href={`/clinical-review?report=${report.id}`} className="text-xs text-brand-700 underline">{t('p.tool_review')}</Link>
                        </li>
                      ))}
                    </ul>
                  )}
              </section>
            </div>
          )}
      </Card>}
      {approved && <Card className="mb-8" data-testid="clinician-prescriptions">
        <CardHeader title={t('rx.title')} eyebrow={selectedPatient?.display_name ?? t('p.patient_files_empty')} />
        {pharmacies.error ? <div className="px-5 pb-4"><ErrorBox error={pharmacies.error} onRetry={pharmacies.reload} /></div> : null}
        {!selectedPatient?.care_relationship_id ? (
          <div className="px-5 pb-5"><Empty scene="patients">{t('p.patient_files_none')}</Empty></div>
        ) : pharmacies.loading ? <Spinner /> : !pharmacies.data?.length ? (
          <div className="px-5 pb-5"><Empty scene="organizations">{t('rx.select_pharmacy')}</Empty></div>
        ) : (
          <form className="grid gap-3 px-5 pb-5 md:grid-cols-3" onSubmit={createPrescription} data-testid="clinician-prescription-create-form">
            <label className="grid gap-1.5 text-xs text-ink-600 md:col-span-3">
              {t('rx.select_pharmacy')}
              <select required value={rxOrganizationId} onChange={(event) => setRxOrganizationId(event.target.value)} className="h-10 rounded-xl border hairline bg-white px-3 text-sm text-ink-900">
                {pharmacies.data.map((pharmacy) => <option key={pharmacy.id} value={pharmacy.id}>{pharmacy.name}</option>)}
              </select>
            </label>
            {([
              ['name', t('rx.medicine'), rxName, setRxName],
              ['strength', t('rx.strength'), rxStrength, setRxStrength],
              ['form', t('rx.form'), rxForm, setRxForm],
              ['dosage', t('rx.dosage'), rxDosage, setRxDosage],
              ['route', t('rx.route'), rxRoute, setRxRoute],
              ['frequency', t('rx.frequency'), rxFrequency, setRxFrequency],
              ['duration', t('rx.duration'), rxDuration, setRxDuration],
            ] as const).map(([field, label, value, setValue]) => (
              <label key={field} className="grid gap-1.5 text-xs text-ink-600">
                {label}
                <input
                  required={field !== 'strength'}
                  maxLength={field === 'name' ? 120 : 120}
                  value={value}
                  onChange={(event) => setValue(event.target.value)}
                  className="h-10 rounded-xl border hairline bg-white px-3 text-sm text-ink-900"
                  data-testid={`clinician-prescription-${field}`}
                />
              </label>
            ))}
            <label className="grid gap-1.5 text-xs text-ink-600">
              {t('rx.quantity')}
              <input type="number" min="1" max="1000000" required value={rxQuantity} onChange={(event) => setRxQuantity(event.target.value)} className="h-10 rounded-xl border hairline bg-white px-3 text-sm text-ink-900" />
            </label>
            {rxError !== null && <div className="md:col-span-3"><ErrorBox error={rxError} /></div>}
            {rxSuccess && <p className="text-sm text-routine md:col-span-3" role="status">{t('rx.created')}</p>}
            <div className="md:col-span-3">
              <Button type="submit" loading={rxBusy} disabled={rxBusy || !rxName.trim()} icon={<Pill className="size-4" aria-hidden />}>{t('rx.submit')}</Button>
              <p className="mt-2 text-xs text-ink-500">{t('rx.authorize_notice')}</p>
            </div>
          </form>
        )}
        {prescriptions.error ? <div className="px-5 pb-4"><ErrorBox error={prescriptions.error} onRetry={prescriptions.reload} /></div> : prescriptions.loading ? <Spinner /> : (
          <ul className="divide-y divide-ink-900/8 border-t border-ink-900/8">
            {(prescriptions.data ?? []).filter((prescription) => prescription.profile_id === selectedPatient?.profile_id).map((prescription) => (
              <li key={prescription.id} className="flex flex-wrap items-center gap-3 px-5 py-3.5">
                <Pill className="size-4 text-brand-700" aria-hidden />
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-ink-900">{prescription.items.map((item) => item.name).join(', ')}</p>
                  <p className="mt-1 text-xs text-ink-500">{prescription.pharmacy_name} · {prescription.status.replace(/_/g, ' ')}</p>
                </div>
                {prescription.pharmacy_response && <p className="text-sm text-ink-600">{prescription.pharmacy_response}</p>}
                {prescription.patient_authorized_at && <PrescriptionMessages prescriptionId={prescription.id} />}
              </li>
            ))}
          </ul>
        )}
      </Card>}
      {approved && <Card className="mb-8" data-testid="clinician-gastroai-summaries">
        <CardHeader title={t('p.gastroai_summaries')} eyebrow={t('p.gastroai_summary_notice')} />
        {gastroSummaries.error ? <div className="px-5 pb-5"><ErrorBox error={gastroSummaries.error} onRetry={gastroSummaries.reload} /></div> : gastroSummaries.loading ? <Spinner /> :
          !gastroSummaries.data?.length ? <Empty scene="messages">{t('p.gastroai_summary_empty')}</Empty> : (
            <ul className="divide-y divide-ink-900/8">
              {gastroSummaries.data.map((item) => (
                <li key={item.id} className="px-5 py-4">
                  <div className="flex items-start gap-3">
                    <MessageCircle className="mt-0.5 size-4 shrink-0 text-cyan-700" aria-hidden />
                    <div className="min-w-0 flex-1">
                      <p className="font-medium text-ink-900">{item.patient_name}</p>
                      <p className="mt-0.5 text-xs text-ink-400">{fmtDateTime(item.created_at, locale)}</p>
                      <p className="mt-3 whitespace-pre-wrap break-words text-sm leading-relaxed text-ink-700">{item.summary}</p>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
      </Card>}
      <Card className="mb-8">
        <CardHeader title={t('p.appointment_handoffs')} eyebrow={t('p.appointment_handoffs_notice')} />
        {!!appointmentHandoffs.error && <div className="px-5"><ErrorBox error={appointmentHandoffs.error} onRetry={appointmentHandoffs.reload} /></div>}
        {appointmentHandoffs.loading ? <Spinner /> : appointmentHandoffs.error ? null : !appointmentHandoffs.data?.length ? <Empty scene="appointments">{t('p.appointment_handoffs_empty')}</Empty> : (
          <ul className="divide-y divide-ink-900/8" data-testid="clinician-appointment-handoffs">
            {appointmentHandoffs.data.map((appointment) => (
              <li key={appointment.id} className="flex flex-wrap items-center gap-3 px-5 py-3.5">
                <CalendarClock className="size-5 text-ink-400" aria-hidden />
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-ink-900">{appointment.title}</p>
                  <p className="mt-1 text-xs text-ink-500">{appointment.patient_name} · {fmtDateTime(appointment.starts_at, locale)}</p>
                </div>
                <Badge tone="neutral">{t('ap.status.planned')}</Badge>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.15fr)_minmax(340px,.85fr)]">
        <Card data-testid="clinician-report-queue">
          <CardHeader title={t('p.pending')} action={<label>
            <span className="sr-only">{t('p.search_reports')}</span>
            <input
              type="search"
              value={reportQuery}
              onChange={(event) => setReportQuery(event.target.value)}
              placeholder={t('p.search_reports')}
              aria-label={t('p.search_reports')}
              data-testid="clinician-report-search"
              className="h-9 w-44 rounded-full border hairline bg-white px-3 text-sm text-ink-900 placeholder:text-ink-400"
            />
          </label>} />
          {queue.error ? <div className="px-5 pb-5"><ErrorBox error={queue.error} onRetry={queue.reload} /></div> : queue.loading ? <Spinner /> : !pending.length ? <Empty scene="reports">{t('c.none')}</Empty> : !matchingReports.length ? <Empty scene="search">{t('p.no_matching_reports')}</Empty> : (
            <ul className="divide-y divide-ink-900/8">
              {matchingReports.map((r) => (
                <li key={r.id} className={selectedReportId === r.id ? 'bg-cyan-50/70' : undefined}>
                  <div className="flex flex-wrap items-center gap-3 px-5 py-4">
                    <button
                      type="button"
                      onClick={() => setSelectedReportId(r.id)}
                      aria-pressed={selectedReportId === r.id}
                      data-testid={`clinician-report-select-${r.id}`}
                      className="min-w-48 flex-1 text-start"
                    >
                      <span className="block text-[15px] text-ink-900">{r.title}</span>
                      <span className="mt-1 block text-[12.5px] text-ink-400">{r.patient?.display_name} · {r.patient?.age ?? '?'} · {r.patient?.sex} · {r.shared_at && fmtRelative(r.shared_at, locale)}</span>
                      {r.share_message && <span className="mt-1 block text-[13px] italic text-ink-600">“{r.share_message}”</span>}
                    </button>
                    <TriageBadge level={r.triage_level} />
                    <Badge tone="clay">{r.status_label[locale] ?? r.status}</Badge>
                    <Link href={`/clinical-review?report=${r.id}`} className="w-full text-end text-xs text-cyan-700 underline sm:w-auto">
                      {t('p.tool_review')}
                    </Link>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <ClinicianTools
          reportId={selectedToolReport?.id ?? null}
          locale={locale}
        />
      </div>
      </div>
    </div>
  );
}

function ClinicianTools({ reportId, locale }: { reportId: string | null; locale: 'en' | 'fr' | 'ar' }) {
  const t = useT();
  const report = useApi<Report>(reportId ? `/reports/${reportId}` : null);
  const [question, setQuestion] = useState('');
  const [assistant, setAssistant] = useState<AssistantResponse | null>(null);
  const [assistantError, setAssistantError] = useState<unknown>(null);
  const [asking, setAsking] = useState(false);

  useEffect(() => {
    setAssistant(null);
    setAssistantError(null);
  }, [reportId]);

  const askAssistant = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!reportId) return;
    setAsking(true);
    setAssistantError(null);
    setAssistant(null);
    try {
      const result = await post<AssistantResponse>(`/review/${reportId}/assistant`, { question });
      setAssistant(result);
    } catch (error) {
      setAssistantError(error);
    } finally {
      setAsking(false);
    }
  };

  const content = report.data?.content;
  const assessment: Assessment | undefined = content?.assessment;
  const professional = content?.professional_summary;
  const medication = assessment?.details.find((item) => item.id === 'medications');
  const allergy = assessment?.details.find((item) => item.id === 'allergies');
  const history = Object.entries(professional?.hpi ?? {}).filter(([, value]) =>
    value !== null && value !== undefined && String(value).trim() !== '',
  );
  const errorCode = assistantError instanceof ApiError ? assistantError.code : '';
  const noData = t('p.tool_no_data');

  return (
    <Card className="xl:sticky xl:top-6" data-testid="clinician-toolkit">
      <CardHeader title={t('p.tools_title')} eyebrow={reportId ? report.data?.title ?? t('p.pending') : t('p.tools_select')} />
      {report.error ? <div className="px-5 pb-5"><ErrorBox error={report.error} onRetry={report.reload} /></div> : report.loading ? <Spinner /> : (
        <div className="space-y-3 px-4 pb-4">
          <section className="rounded-xl border border-cyan-900/10 bg-white p-4" data-testid="clinician-tool-ai">
            <h3 className="flex items-center gap-2 font-medium text-ink-900"><Sparkles className="size-4 text-cyan-700" aria-hidden />{t('p.tool_assistant')}</h3>
            <p className="mt-2 text-xs leading-relaxed text-ink-500">{t('p.ai_privacy_notice')}</p>
            {reportId ? (
              <>
                <form className="mt-3 space-y-3" onSubmit={askAssistant}>
                  <textarea
                    value={question}
                    onChange={(event) => setQuestion(event.target.value)}
                    required
                    minLength={3}
                    maxLength={1000}
                    rows={2}
                    aria-label={t('p.tool_question')}
                    placeholder={t('p.tool_question')}
                    className="w-full rounded-xl border hairline bg-bone-50 px-3 py-2 text-sm text-ink-900"
                    data-testid="clinician-ai-question"
                  />
                  <Button size="sm" type="submit" loading={asking} disabled={!question.trim()} data-testid="clinician-ai-ask">
                    {t('p.tool_ask')}
                  </Button>
                </form>
                {assistantError && (errorCode === 'clinical_assistant_unavailable' || errorCode === 'clinical_assistant_provider_error')
                  ? <p className="mt-3 text-sm text-soon" role="status">{t('p.ai_unavailable')}</p>
                  : assistantError ? <div className="mt-3"><ErrorBox error={assistantError} /></div> : null}
                {assistant && (
                  <div className="mt-4 space-y-3 border-t hairline pt-3" data-testid="clinician-ai-result">
                    <p className="text-sm leading-relaxed text-ink-800">{assistant.summary}</p>
                    {!!assistant.review_points.length && <ul className="list-disc space-y-1 ps-5 text-sm text-ink-700">{assistant.review_points.map((point, index) => <li key={index}>{point}</li>)}</ul>}
                    {!!assistant.uncertainties.length && <div><p className="text-xs font-semibold uppercase tracking-wide text-ink-500">{t('p.tool_gaps')}</p><ul className="mt-1 list-disc space-y-1 ps-5 text-sm text-ink-700">{assistant.uncertainties.map((item, index) => <li key={index}>{item}</li>)}</ul></div>}
                    {!!assistant.sources.length && <ul className="border-t hairline pt-2 text-xs">{assistant.sources.map((source) => <li key={source.id}><a href={source.url} target="_blank" rel="noreferrer" className="text-cyan-700 underline">{source.title}</a> · {source.publisher}</li>)}</ul>}
                    <p className="text-xs text-ink-500">{assistant.disclaimer}</p>
                  </div>
                )}
              </>
            ) : <p className="mt-3 text-sm text-ink-500">{t('p.tools_select')}</p>}
          </section>

          <ToolSection testId="clinician-tool-triage" icon={<ClipboardCheck className="size-4" />} title={t('p.tool_triage')}>
            {assessment ? <>
              <TriageBadge level={assessment.triage.level} />
              <p className="mt-2 text-sm text-ink-700">{assessment.triage.explanation}</p>
              <p className="mt-1 text-xs text-ink-500">{assessment.triage.protocol_version} · {assessment.triage.clinically_reviewed ? t('p.protocol_reviewed') : t('p.protocol_draft')}</p>
            </> : noData}
          </ToolSection>

          <ToolSection testId="clinician-tool-findings" icon={<ClipboardList className="size-4" />} title={t('p.tool_findings')}>
            {assessment ? <>
              <p className="text-xs text-ink-500">{t('p.tool_findings')}</p>
              <ul className="mt-1 space-y-1 text-sm text-ink-700">
                {assessment.reported_findings.map((item) => <li key={item.id}>+ {item.label} · {item.provenance_label}</li>)}
                {assessment.pertinent_negatives.map((item) => <li key={item.id}>− {item.label} · {item.provenance_label}</li>)}
                {!assessment.reported_findings.length && !assessment.pertinent_negatives.length && <li>{noData}</li>}
              </ul>
            </> : noData}
          </ToolSection>

          <ToolSection testId="clinician-tool-history" icon={<ClipboardList className="size-4" />} title={t('p.tool_history')}>
            {history.length ? <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
              {history.map(([key, value]) => <div key={key} className="contents"><dt className="text-ink-500">{key.replace(/_/g, ' ')}</dt><dd className="text-ink-800">{String(value)}</dd></div>)}
            </dl> : noData}
          </ToolSection>

          <ToolSection testId="clinician-tool-medications" icon={<Pill className="size-4" />} title={t('p.tool_medications')}>
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
              <dt className="text-ink-500">{t('med.title')}</dt><dd className="text-ink-800">{medication?.value || noData}</dd>
              <dt className="text-ink-500">{t('s.allergies')}</dt><dd className="text-ink-800">{allergy?.value || noData}</dd>
            </dl>
            <p className="mt-2 text-xs text-ink-500">{t('p.ai_disclaimer')}</p>
          </ToolSection>

          <ToolSection testId="clinician-tool-gaps" icon={<ClipboardCheck className="size-4" />} title={t('p.tool_gaps')}>
            {assessment?.unknown.length ? <ul className="list-disc space-y-1 ps-5 text-sm text-ink-700">{assessment.unknown.map((item) => <li key={item.id}>{item.label}</li>)}</ul> : assessment ? noData : noData}
          </ToolSection>

          <ToolSection testId="clinician-tool-sources" icon={<BookOpen className="size-4" />} title={t('p.tool_sources')}>
            {assessment?.education.length ? <ul className="space-y-2 text-sm">
              {assessment.education.map((source) => <li key={source.url}><a href={source.url} target="_blank" rel="noreferrer" className="text-cyan-700 underline">{source.title}</a><span className="block text-xs text-ink-500">{source.publisher} · {source.retrieved_on}</span></li>)}
            </ul> : noData}
          </ToolSection>

          {reportId && <Link href={`/clinical-review?report=${reportId}`} className="flex items-center justify-center gap-2 rounded-full bg-brand-700 px-4 py-2.5 text-sm font-medium text-white shadow-soft transition hover:bg-brand-600">
            {t('p.tool_review')} <ArrowRight className="size-4 rtl:rotate-180" aria-hidden />
          </Link>}
        </div>
      )}
    </Card>
  );
}

function ToolSection({ testId, icon, title, children }: { testId: string; icon: ReactNode; title: string; children: ReactNode }) {
  return (
    <section className="rounded-xl border hairline bg-white p-4" data-testid={testId}>
      <h3 className="flex items-center gap-2 font-medium text-ink-900">{icon}{title}</h3>
      <div className="mt-2 text-sm text-ink-700">{children}</div>
    </section>
  );
}
