'use client';
import Link from 'next/link';
import { ArrowRight, CalendarClock, Lock, ShieldCheck } from 'lucide-react';
import { useApi } from '@/lib/hooks';
import { useT, type TKey } from '@/lib/i18n';
import { useSession } from '@/lib/store';
import { fmtDateTime, fmtRelative } from '@/lib/format';
import { post } from '@/lib/api';
import type { Report } from '@/lib/types';
import { Badge, Button, Card, CardHeader, Empty, ErrorBox, PageHeader, Spinner, Stat, TriageBadge } from '@/components/ui';
import { ClinicStage } from '@/components/three/ClinicStage';
import { useState } from 'react';

interface Stats { pending: number; urgent_pending: number; reviewed_by_me: number; total_shared: number; handoffs: number }
interface ActiveGrant { id: string; profile_id: string; display_name: string; scope: string; granted_at: string }
interface AppointmentHandoff { id: string; patient_name: string; title: string; starts_at: string; status: 'planned' }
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
  const verification = useApi<{ status: VerificationStatus }>(me?.user.role === 'clinician' ? '/me/clinician-verification' : null);
  const approved = verification.data?.status === 'admin_approved';
  const canResubmit = verification.data?.status === 'admin_rejected' || verification.data?.status === 'needs_information' || verification.data?.status === 'suspended';
  const stats = useApi<Stats>(approved ? '/review/stats' : null);
  const queue = useApi<Report[]>(approved ? '/review/queue' : null);
  const activeGrants = useApi<ActiveGrant[]>(approved ? '/clinician/care-relationships' : null);
  const appointmentHandoffs = useApi<AppointmentHandoff[]>(approved ? '/clinician/appointments' : null);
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
  if (me && me.user.role !== 'clinician') return <ErrorBox error={{ code: 'forbidden: clinician role required' }} />;
  const pending = (queue.data ?? []).filter((r) => r.status === 'shared').sort((a, b) => (b.triage_level === 'emergency' || b.triage_level === 'urgent' ? 1 : 0) - (a.triage_level === 'emergency' || a.triage_level === 'urgent' ? 1 : 0));
  return (
    <>
      <PageHeader eyebrow={me?.user.display_name} title={t('p.title')} lead={<span className="inline-flex items-center gap-2"><Lock className="size-4" /> {t('p.only_shared')}</span>}
        actions={<Link href="/clinical-review"><Button icon={<ArrowRight className="size-4 rtl:rotate-180" />}>{t('nav.review')}</Button></Link>} />
      <section className="mb-8 overflow-hidden rounded-[1.75rem] border border-ink-900/10 bg-ink-950 text-white shadow-lift lg:grid lg:grid-cols-[1.05fr_.95fr]" data-testid="clinician-cockpit">
        <div className="relative min-h-[300px] bg-[#dceaf5] sm:min-h-[360px]" data-testid="clinician-avatar-stage">
          <ClinicStage avatar="adam" phase="consultation" className="absolute inset-0" />
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-ink-950/85 via-ink-950/10 to-ink-950/10" />
          <div className="absolute bottom-5 start-5 end-5">
            <p className="eyebrow text-cyan-100">{t('p.cockpit_eyebrow')}</p>
            <h2 className="mt-2 max-w-md font-display text-3xl leading-tight sm:text-4xl">{t('p.cockpit_title')}</h2>
          </div>
          <div className="absolute end-4 top-4 inline-flex items-center gap-2 rounded-full border border-white/40 bg-ink-950/65 px-3 py-1.5 text-xs text-white backdrop-blur">
            <ShieldCheck className="size-4 text-cyan-200" aria-hidden /> {t('p.cockpit_status')}
          </div>
        </div>
        <div className="flex flex-col justify-center gap-5 p-6 sm:p-8">
          <p className="max-w-lg text-sm leading-relaxed text-bone-200">{t('p.cockpit_lead')}</p>
          <div className="rounded-2xl border border-white/15 bg-white/5 p-4" data-testid="clinician-authorized-patients">
            <p className="eyebrow text-bone-300">{t('p.authorized_title')}</p>
            {verification.loading ? <Spinner /> : verification.error ? <div className="mt-3"><ErrorBox error={verification.error} onRetry={verification.reload} /></div> :
              !approved ? <div className="mt-2 space-y-2">
                <Badge tone={verification.data?.status === 'pending_review' ? 'warn' : verification.data?.status === 'not_submitted' ? 'neutral' : 'bad'}>
                  {verification.data ? t(VERIFICATION_STATUS_LABELS[verification.data.status]) : t('cv.not_submitted')}
                </Badge>
                <p className="text-sm text-bone-200">{t('ct.not_approved')}</p>
                {canResubmit && <Button variant="light" size="sm" loading={resubmitting} disabled={resubmitting} onClick={requestReviewAgain}>{t('cv.request_again')}</Button>}
                {!!resubmitError && <ErrorBox error={resubmitError} />}
              </div> :
                <p className="mt-2 font-display text-3xl text-white" data-testid="authorized-patient-count">
                  {activeGrants.loading || activeGrants.error ? '—' : activeGrants.data?.length ?? 0}
                </p>}
            <p className="mt-1 text-xs text-bone-300">{t('p.authorized_scope')}</p>
          </div>
          {approved && <div className="flex flex-wrap gap-2">
            <Link href="/care-team"><Button variant="clay" icon={<ArrowRight className="size-4 rtl:rotate-180" />}>{t('p.open_care_team')}</Button></Link>
            <Link href="/clinical-review"><Button variant="light">{t('nav.review')}</Button></Link>
          </div>}
        </div>
      </section>
      {stats.error && <ErrorBox error={stats.error} />}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-8" data-testid="portal-stats">
        <Stat label={t('p.pending')} value={stats.data?.pending ?? '—'} />
        <Stat label={t('p.urgent')} value={stats.data?.urgent_pending ?? '—'} tone={(stats.data?.urgent_pending ?? 0) > 0 ? 'alert' : 'default'} />
        <Stat label={t('p.reviewed')} value={stats.data?.reviewed_by_me ?? '—'} />
        <Stat label={t('p.handoffs')} value={stats.data?.handoffs ?? '—'} />
      </div>
      <Card className="mb-8">
        <CardHeader
          title={t('p.authorized_title')}
          eyebrow={t('p.authorized_scope')}
          action={<Link href="/care-team" className="text-[13px] text-clay-600 hover:underline">{t('c.view_all')}</Link>}
        />
        {!!activeGrants.error && <div className="px-5"><ErrorBox error={activeGrants.error} onRetry={activeGrants.reload} /></div>}
        {activeGrants.loading ? <Spinner /> : activeGrants.error ? null : !activeGrants.data?.length ? <Empty>{t('ct.patient_empty')}</Empty> : (
          <ul className="divide-y divide-ink-900/8" data-testid="clinician-authorized-patient-list">
            {activeGrants.data.map((grant) => (
              <li key={grant.id}>
                <Link href={`/care-team#grant-${grant.id}`} className="flex flex-wrap items-center gap-3 px-5 py-3.5 hover:bg-bone-200/40 transition">
                  <span className="flex-1 font-medium text-ink-900">{grant.display_name}</span>
                  <span className="text-xs text-ink-500">{t('ct.active')} · {fmtRelative(grant.granted_at, locale)}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <Card className="mb-8">
        <CardHeader title={t('p.appointment_handoffs')} eyebrow={t('p.appointment_handoffs_notice')} />
        {!!appointmentHandoffs.error && <div className="px-5"><ErrorBox error={appointmentHandoffs.error} onRetry={appointmentHandoffs.reload} /></div>}
        {appointmentHandoffs.loading ? <Spinner /> : appointmentHandoffs.error ? null : !appointmentHandoffs.data?.length ? <Empty>{t('p.appointment_handoffs_empty')}</Empty> : (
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
      <Card>
        <CardHeader title={t('p.pending')} />
        {queue.loading ? <Spinner /> : !pending.length ? <Empty>{t('c.none')}</Empty> : (
          <ul className="divide-y divide-ink-900/8">
            {pending.map((r) => (
              <li key={r.id}>
                <Link href={`/clinical-review?report=${r.id}`} className="flex flex-wrap items-center gap-3 px-5 py-4 hover:bg-bone-200/40">
                  <div className="flex-1 min-w-48">
                    <div className="text-[15px] text-ink-900">{r.title}</div>
                    <div className="text-[12.5px] text-ink-400">{r.patient?.display_name} · {r.patient?.age ?? '?'} · {r.patient?.sex} · {r.shared_at && fmtRelative(r.shared_at, locale)}</div>
                    {r.share_message && <div className="text-[13px] text-ink-600 mt-1 italic">“{r.share_message}”</div>}
                  </div>
                  <TriageBadge level={r.triage_level} />
                  <Badge tone="clay">{r.status_label[locale] ?? r.status}</Badge>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
