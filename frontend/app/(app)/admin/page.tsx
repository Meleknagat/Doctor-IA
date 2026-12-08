'use client';
import { useState } from 'react';
import { ExternalLink } from 'lucide-react';
import { ApiError, patch, post, qs } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT, type TKey } from '@/lib/i18n';
import { useSession } from '@/lib/store';
import { fmtDateTime } from '@/lib/format';
import type { SystemStatus, User } from '@/lib/types';
import { Badge, Button, Card, CardHeader, Empty, ErrorBox, Input, PageHeader, Spinner, Stat, Tabs } from '@/components/ui';

interface Metrics { users_by_role: Record<string, number>; consultations: number; safety_events_by_level: Record<string, number>; reports_by_status: Record<string, number>; audit_entries: number }
interface Audit { id: number; at: string; actor: string | null; role: string | null; action: string; object_type: string | null; object_id: string | null; meta: Record<string, unknown> | null }
interface Rule { id: string; level: string; category: string; title: string; all_of: string[]; any_of: string[]; has_predicate: boolean }
interface Source { id: string; title: string; url: string; publisher: string; license: string; version: string | number | null; retrieved_on: string; chunks: number }
type OrganizationState = 'pending_review' | 'admin_approved' | 'admin_rejected' | 'needs_information' | 'suspended';
type OrganizationDecision = 'approve' | 'reject' | 'suspend';
interface Organization { id: string; name: string; kind: 'clinic' | 'pharmacy'; review_state: OrganizationState; created_at: string }
type ClinicianReviewState = Exclude<OrganizationState, 'admin_rejected'> | 'admin_rejected';
type ClinicianDecision = 'approve' | 'reject' | 'request_information' | 'suspend';
interface ClinicianVerification {
  clinician_user_id: string;
  display_name: string;
  email: string;
  status: ClinicianReviewState;
  requested_at: string | null;
  review_basis: 'administrative_only';
  notice: string;
}
const CLINICIAN_STATUS_LABELS: Record<ClinicianReviewState, TKey> = {
  pending_review: 'cv.pending',
  admin_approved: 'cv.approved',
  admin_rejected: 'cv.rejected',
  needs_information: 'cv.needs_information',
  suspended: 'cv.suspended',
};

export default function AdminPage() {
  const t = useT();
  const { me, locale } = useSession();
  const isAdmin = me?.user.role === 'admin';
  const [tab, setTab] = useState<'users' | 'clinicians' | 'audit' | 'rules' | 'knowledge' | 'organizations'>('users');
  const metrics = useApi<Metrics>(isAdmin ? '/admin/metrics' : null);
  const status = useApi<SystemStatus>('/system/status');
  const users = useApi<(User & { disabled: boolean })[]>(isAdmin && tab === 'users' ? '/admin/users' : null);
  const [actionFilter, setActionFilter] = useState('');
  const audit = useApi<Audit[]>(isAdmin && tab === 'audit' ? `/admin/audit${qs({ limit: 200, action: actionFilter })}` : null);
  const rules = useApi<{ rules: Rule[]; protocol_version: string; clinically_reviewed: boolean }>(tab === 'rules' ? `/safety/rules${qs({ lang: locale })}` : null);
  const sources = useApi<Source[]>(tab === 'knowledge' ? '/knowledge/sources' : null);
  const organizations = useApi<Organization[]>(isAdmin && tab === 'organizations' ? '/admin/organizations' : null);
  const clinicianVerifications = useApi<ClinicianVerification[]>(isAdmin && tab === 'clinicians' ? '/admin/clinician-verifications' : null);
  const [err, setErr] = useState<string | null>(null);
  if (me && !isAdmin) return <ErrorBox error={{ code: 'forbidden: admin role required' }} />;

  const update = async (u: User & { disabled: boolean }, body: Record<string, unknown>) => {
    setErr(null);
    try { await patch(`/admin/users/${u.id}`, body); users.reload(); metrics.reload(); } catch (e) { setErr((e as ApiError).code); }
  };

  return (
    <>
      <PageHeader title={t('nav.admin')} eyebrow={status.data ? `data mode: ${status.data.data_mode}` : undefined} />
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3 mb-8" data-testid="admin-metrics">
        <Stat label="Users" value={metrics.data ? Object.values(metrics.data.users_by_role).reduce((a, b) => a + b, 0) : '—'} sub={metrics.data && Object.entries(metrics.data.users_by_role).map(([k, v]) => `${k} ${v}`).join(' · ')} />
        <Stat label="Consultations" value={metrics.data?.consultations ?? '—'} />
        <Stat label="Safety escalations" value={metrics.data ? Object.values(metrics.data.safety_events_by_level).reduce((a, b) => a + b, 0) : '—'} sub={metrics.data && Object.entries(metrics.data.safety_events_by_level).map(([k, v]) => `${k} ${v}`).join(' · ')} tone="alert" />
        <Stat label="Reports" value={metrics.data ? Object.values(metrics.data.reports_by_status).reduce((a, b) => a + b, 0) : '—'} sub={metrics.data && Object.entries(metrics.data.reports_by_status).map(([k, v]) => `${k} ${v}`).join(' · ')} />
        <Stat label={t('ad.audit')} value={metrics.data?.audit_entries ?? '—'} />
      </div>
      <div className="mb-4"><Tabs value={tab} onChange={setTab} items={[
        { id: 'users', label: t('ad.users') },
        { id: 'clinicians', label: t('ad.clinician_review') },
        { id: 'audit', label: t('ad.audit') },
        { id: 'rules', label: t('ad.rules') },
        { id: 'knowledge', label: t('ad.knowledge') },
        { id: 'organizations', label: t('ad.organizations') },
      ]} /></div>
      {err && <div className="mb-4"><ErrorBox error={{ code: err }} /></div>}

      {tab === 'users' && (
        <Card className="overflow-x-auto">
          {users.loading ? <Spinner /> : (
            <table className="w-full text-[13.5px]" data-testid="admin-users">
              <thead><tr className="text-ink-400 text-[12px]"><th className="text-start ps-5 py-3 font-normal">Name</th><th className="text-start font-normal">Email</th><th className="text-start font-normal">Role</th><th className="text-start font-normal">Created</th><th className="text-start font-normal">Status</th><th /></tr></thead>
              <tbody>
                {users.data?.map((u) => (
                  <tr key={u.id} className="border-t hairline">
                    <td className="ps-5 py-2.5 text-ink-900">{u.display_name}</td>
                    <td className="text-ink-600">{u.email}</td>
                    <td>
                      <select value={u.role} disabled={u.id === me?.user.id} onChange={(e) => update(u, { role: e.target.value })} className="h-8 rounded-lg border hairline bg-white px-2 text-[13px]" aria-label={`role ${u.display_name}`}>
                        {['patient', 'clinician', 'admin'].map((r) => <option key={r} value={r}>{r}</option>)}
                      </select>
                    </td>
                    <td className="text-ink-400">{fmtDateTime(u.created_at, locale)}</td>
                    <td>{u.disabled ? <Badge tone="bad">disabled{u.deletion_requested_at ? ' · deletion' : ''}</Badge> : <Badge tone="ok">active</Badge>}</td>
                    <td className="pe-5 text-end">{u.id !== me?.user.id && <Button size="sm" variant="secondary" onClick={() => update(u, { disabled: !u.disabled })}>{u.disabled ? t('ad.enable') : t('ad.disable')}</Button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      )}

      {tab === 'clinicians' && (
        <Card>
          <CardHeader title={t('ad.clinician_review')} eyebrow={t('ad.clinician_review_notice')} />
          {!!clinicianVerifications.error && <div className="px-5"><ErrorBox error={clinicianVerifications.error} onRetry={clinicianVerifications.reload} /></div>}
          <div className="px-5 pb-5" data-testid="admin-clinician-verifications">
            {clinicianVerifications.loading ? <Spinner /> : !clinicianVerifications.data?.length ? <Empty>{t('ad.clinician_review_empty')}</Empty> : (
              <ul className="divide-y divide-ink-900/8">
                {clinicianVerifications.data.map((verification) => (
                  <ClinicianVerificationItem key={verification.clinician_user_id} verification={verification} locale={locale} reload={clinicianVerifications.reload} />
                ))}
              </ul>
            )}
          </div>
        </Card>
      )}

      {tab === 'audit' && (
        <Card>
          <CardHeader title={t('ad.audit')} eyebrow="no PHI · allow-listed metadata only" action={<Input value={actionFilter} onChange={(e) => setActionFilter(e.target.value)} placeholder="action prefix, e.g. safety" className="!h-9 !w-56 text-[13px]" aria-label="filter" />} />
          {audit.loading ? <Spinner /> : (
            <div className="overflow-x-auto"><table className="w-full font-mono text-[12px]" data-testid="admin-audit">
              <tbody>
                {audit.data?.map((a) => (
                  <tr key={a.id} className="border-t hairline align-top">
                    <td className="ps-5 py-1.5 text-ink-400 whitespace-nowrap">{a.at.slice(0, 19).replace('T', ' ')}</td>
                    <td className="px-3 text-ink-900 whitespace-nowrap">{a.action}</td>
                    <td className="text-ink-500 whitespace-nowrap">{a.role ?? '—'} {a.actor?.slice(0, 8)}</td>
                    <td className="px-3 text-ink-500 whitespace-nowrap">{a.object_type} {a.object_id?.slice(0, 8)}</td>
                    <td className="pe-5 text-ink-500">{a.meta ? JSON.stringify(a.meta) : ''}</td>
                  </tr>
                ))}
              </tbody>
            </table></div>
          )}
        </Card>
      )}

      {tab === 'rules' && (
        <Card>
          <CardHeader title={t('ad.rules')} eyebrow={`${rules.data?.protocol_version ?? ''} · ${rules.data?.clinically_reviewed ? 'reviewed' : 'draft — requires clinical validation'}`} />
          {rules.loading ? <Spinner /> : (
            <ul className="divide-y divide-ink-900/8" data-testid="admin-rules">
              {rules.data?.rules.map((r) => (
                <li key={r.id} className="px-5 py-2.5 flex flex-wrap items-center gap-3 text-[13.5px]">
                  <Badge tone={r.level === 'emergency' ? 'bad' : r.level === 'urgent' ? 'warn' : 'neutral'}>{r.level}</Badge>
                  <span className="font-mono text-[11.5px] text-ink-400 w-40 truncate">{r.id}</span>
                  <span className="flex-1 text-ink-900">{r.title}</span>
                  <span className="font-mono text-[11px] text-ink-400">{[...r.all_of.map((x) => `+${x}`), ...(r.any_of.length ? [`any(${r.any_of.join('|')})`] : []), ...(r.has_predicate ? ['predicate'] : [])].join(' ')}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      {tab === 'knowledge' && (
        <Card>
          <CardHeader title={t('ad.knowledge')} eyebrow={status.data ? `${status.data.knowledge.sources} sources · ${status.data.knowledge.chunks} chunks · ${status.data.embeddings}` : undefined} />
          {sources.loading ? <Spinner /> : (
            <ul className="divide-y divide-ink-900/8" data-testid="admin-sources">
              {sources.data?.map((s) => (
                <li key={s.id} className="px-5 py-2.5 flex flex-wrap items-center gap-3 text-[13.5px]">
                  <a href={s.url} target="_blank" rel="noopener noreferrer" className="flex-1 text-ink-900 hover:text-clay-600 inline-flex items-center gap-1.5">{s.title} <ExternalLink className="size-3" /></a>
                  <span className="text-ink-400 text-[12px]">{s.publisher} · {s.license} · v{String(s.version ?? '—').slice(0, 10)} · {s.retrieved_on} · {s.chunks} chunks</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      {tab === 'organizations' && (
        <Card>
          <CardHeader title={t('org.review_title')} eyebrow={t('org.notice')} />
          {!!organizations.error && <div className="px-5"><ErrorBox error={organizations.error} onRetry={organizations.reload} /></div>}
          <div className="px-5 pb-5" data-testid="admin-organizations">
            {organizations.loading ? <Spinner /> : !organizations.data?.length ? <Empty>{t('org.review_empty')}</Empty> : (
              <ul className="divide-y divide-ink-900/8">
                {organizations.data.map((organization) => (
                  <OrganizationReviewItem key={organization.id} organization={organization} reload={organizations.reload} />
                ))}
              </ul>
            )}
          </div>
        </Card>
      )}
    </>
  );
}

function ClinicianVerificationItem({ verification, locale, reload }: {
  verification: ClinicianVerification;
  locale: ReturnType<typeof useSession.getState>['locale'];
  reload: () => void | Promise<void>;
}) {
  const t = useT();
  const [busy, setBusy] = useState<ClinicianDecision | null>(null);
  const [error, setError] = useState<unknown>(null);
  const decisions: ClinicianDecision[] = verification.status === 'pending_review'
    ? ['approve', 'reject', 'request_information']
    : verification.status === 'admin_approved'
      ? ['suspend']
      : [];
  const labels: Record<ClinicianDecision, string> = {
    approve: t('org.approve'),
    reject: t('org.reject'),
    request_information: t('cv.request_information'),
    suspend: t('org.suspend'),
  };
  const review = async (decision: ClinicianDecision) => {
    setBusy(decision);
    setError(null);
    try {
      await post(`/admin/clinician-verifications/${verification.clinician_user_id}/review`, { decision });
      await reload();
    } catch (requestError) {
      setError(requestError);
    } finally {
      setBusy(null);
    }
  };
  const tone = verification.status === 'admin_approved' ? 'ok' : verification.status === 'pending_review' || verification.status === 'needs_information' ? 'warn' : verification.status === 'suspended' ? 'bad' : 'neutral';

  return (
    <li className="py-4" data-testid={`clinician-verification-${verification.clinician_user_id}`}>
      <div className="flex flex-col lg:flex-row lg:items-center gap-3">
        <div className="min-w-0 flex-1">
          <p className="font-medium text-ink-900">{verification.display_name}</p>
          <p className="mt-1 text-xs text-ink-500">{verification.email} · {verification.requested_at ? fmtDateTime(verification.requested_at, locale) : '—'}</p>
          <p className="mt-1 text-xs text-ink-500">{t('ct.internal_approval')}</p>
        </div>
        <Badge tone={tone}>{t(CLINICIAN_STATUS_LABELS[verification.status])}</Badge>
        <div className="flex flex-wrap gap-2">
          {decisions.map((decision) => (
            <Button key={decision} size="sm" variant={decision === 'reject' || decision === 'suspend' ? 'danger' : 'secondary'} loading={busy === decision} disabled={busy !== null} onClick={() => review(decision)}>
              {labels[decision]}
            </Button>
          ))}
        </div>
      </div>
      {!!error && <div className="mt-3"><ErrorBox error={error} /></div>}
    </li>
  );
}

function OrganizationReviewItem({ organization, reload }: { organization: Organization; reload: () => void | Promise<void> }) {
  const t = useT();
  const [busy, setBusy] = useState<OrganizationDecision | null>(null);
  const [error, setError] = useState<unknown>(null);
  const decisions: OrganizationDecision[] = organization.review_state === 'pending_review'
    ? ['approve', 'reject']
    : organization.review_state === 'needs_information'
      ? ['approve', 'reject']
      : organization.review_state === 'admin_approved'
        ? ['suspend']
        : [];
  const labels: Record<OrganizationDecision, string> = {
    approve: t('org.approve'),
    reject: t('org.reject'),
    suspend: t('org.suspend'),
  };
  const stateLabels: Record<OrganizationState, 'org.pending_review' | 'org.admin_approved' | 'org.admin_rejected' | 'org.needs_information' | 'org.suspended'> = {
    pending_review: 'org.pending_review',
    admin_approved: 'org.admin_approved',
    admin_rejected: 'org.admin_rejected',
    needs_information: 'org.needs_information',
    suspended: 'org.suspended',
  };

  const review = async (decision: OrganizationDecision) => {
    setBusy(decision);
    setError(null);
    try {
      await post(`/admin/organizations/${organization.id}/review`, { decision });
      await reload();
    } catch (requestError) {
      setError(requestError);
    } finally {
      setBusy(null);
    }
  };

  return (
    <li className="py-4" data-testid={`organization-${organization.id}`}>
      <div className="flex flex-col lg:flex-row lg:items-center gap-3">
        <div className="min-w-0 flex-1">
          <p className="font-medium text-ink-900">{organization.name}</p>
          <p className="mt-1 text-xs text-ink-500">{t(organization.kind === 'clinic' ? 'org.clinic' : 'org.pharmacy')} · {t(stateLabels[organization.review_state])}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {decisions.map((decision) => (
            <Button key={decision} size="sm" variant={decision === 'reject' || decision === 'suspend' ? 'danger' : 'secondary'} loading={busy === decision} disabled={busy !== null} onClick={() => review(decision)}>
              {labels[decision]}
            </Button>
          ))}
        </div>
      </div>
      {!!error && <div className="mt-3"><ErrorBox error={error} /></div>}
    </li>
  );
}
