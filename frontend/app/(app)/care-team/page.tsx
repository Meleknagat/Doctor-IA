'use client';
import { useEffect, useState } from 'react';
import { Lock, UserRound } from 'lucide-react';
import { Badge, Button, Card, CardHeader, Empty, ErrorBox, PageHeader, Spinner } from '@/components/ui';
import { useApi } from '@/lib/hooks';
import { post } from '@/lib/api';
import { useT } from '@/lib/i18n';
import { useSession } from '@/lib/store';
import { fmtRelative } from '@/lib/format';

interface ClinicianCandidate { id: string; display_name: string }
interface CareRelationship {
  id: string;
  profile_id: string;
  clinician_id?: string;
  clinician_display_name?: string | null;
  scope: string;
  status: 'pending' | 'accepted' | 'rejected';
  initiated_by: 'patient' | 'clinician';
  granted_at: string;
  revoked_at: string | null;
}
interface ActiveGrant { id: string; profile_id: string; display_name: string; scope: string; granted_at: string }
interface CareRequest { id: string; profile_id: string; display_name: string; scope: string; requested_at: string }

export default function CareTeamPage() {
  const t = useT();
  const { me, locale, profileId } = useSession();
  const role = me?.user.role;
  const profile = me?.profiles.find((item) => item.id === profileId) ?? me?.profiles.find((item) => item.relationship === 'self');
  const patient = role === 'patient';
  const candidates = useApi<ClinicianCandidate[]>(patient ? '/care-relationships/clinicians' : null);
  const relationships = useApi<CareRelationship[]>(patient ? '/care-relationships' : null);
  const clinicianVerification = useApi<{ status: string }>(role === 'clinician' ? '/me/clinician-verification' : null);
  const clinicianApproved = role === 'clinician' && clinicianVerification.data?.status === 'admin_approved';
  const activeGrants = useApi<ActiveGrant[]>(clinicianApproved ? '/clinician/care-relationships' : null);
  const pendingRequests = useApi<CareRequest[]>(clinicianApproved ? '/clinician/care-relationships/requests' : null);
  const [busy, setBusy] = useState<string | null>(null);
  const [mutationError, setMutationError] = useState<unknown>(null);
  const [message, setMessage] = useState('');
  const dependent = patient && profile?.relationship !== 'self';
  const profileRelationships = (relationships.data ?? []).filter((item) => item.profile_id === profile?.id);
  const pendingInvitations = profileRelationships.filter((item) =>
    item.initiated_by === 'clinician' && item.status === 'pending' && !item.revoked_at,
  );
  const relationshipHistory = profileRelationships.filter((item) =>
    item.initiated_by !== 'clinician' || item.status !== 'pending' || !!item.revoked_at,
  );

  useEffect(() => {
    if (!activeGrants.data || !window.location.hash.startsWith('#grant-')) return;
    document.getElementById(window.location.hash.slice(1))?.scrollIntoView({ block: 'center' });
  }, [activeGrants.data]);

  const grant = async (clinician: ClinicianCandidate) => {
    if (!profile || dependent) return;
    setBusy(clinician.id);
    setMutationError(null);
    setMessage('');
    try {
      await post('/care-relationships', { profile_id: profile.id, clinician_id: clinician.id });
      setMessage(t('ct.request_sent'));
      await relationships.reload();
    } catch (error) {
      setMutationError(error);
    } finally {
      setBusy(null);
    }
  };

  const revoke = async (relationship: CareRelationship) => {
    setBusy(relationship.id);
    setMutationError(null);
    setMessage('');
    try {
      await post(`/care-relationships/${relationship.id}/revoke`);
      setMessage(t('ct.revoked'));
      await relationships.reload();
    } catch (error) {
      setMutationError(error);
    } finally {
      setBusy(null);
    }
  };

  const respondToInvitation = async (relationship: CareRelationship, decision: 'accept' | 'reject') => {
    setBusy(relationship.id);
    setMutationError(null);
    setMessage('');
    try {
      await post(`/care-relationships/${relationship.id}/respond`, { decision });
      setMessage(t(decision === 'accept' ? 'ct.request_accepted' : 'ct.request_rejected'));
      await relationships.reload();
    } catch (error) {
      setMutationError(error);
    } finally {
      setBusy(null);
    }
  };

  const respond = async (request: CareRequest, decision: 'accept' | 'reject') => {
    setBusy(request.id);
    setMutationError(null);
    setMessage('');
    try {
      await post(`/clinician/care-relationships/${request.id}/respond`, { decision });
      setMessage(t(decision === 'accept' ? 'ct.request_accepted' : 'ct.request_rejected'));
      await Promise.all([pendingRequests.reload(), activeGrants.reload()]);
    } catch (error) {
      setMutationError(error);
    } finally {
      setBusy(null);
    }
  };

  return (
    <>
      <PageHeader
        title={t('ct.title')}
        lead={patient ? t('ct.patient_lead') : t('ct.clinician_lead')}
      />
      {patient ? (
        <div className="space-y-5">
          <Card>
            <CardHeader title={t('ct.access_title')} />
            <div className="px-5 pb-5">
              <p className="text-sm text-ink-600 flex gap-2 items-start">
                <Lock className="size-4 mt-0.5 shrink-0" aria-hidden /> {t('ct.scope')}
              </p>
              <p className="mt-2 text-sm text-ink-500">{t('ct.internal_approval')}</p>
              <p className="mt-2 text-sm text-ink-500">{t('ct.private_notice')}</p>
              {dependent && <p className="mt-4 rounded-xl bg-soon-bg px-4 py-3 text-sm text-soon" role="note">{t('ct.dependent_disabled')}</p>}
              {!!mutationError && <div className="mt-4"><ErrorBox error={mutationError} /></div>}
              {message && <p className="mt-4 text-sm text-routine" role="status">{message}</p>}
              {!!candidates.error && <div className="mt-4"><ErrorBox error={candidates.error} onRetry={candidates.reload} /></div>}
              {candidates.loading ? <Spinner /> : candidates.data?.length ? (
                <ul className="mt-4 divide-y divide-ink-900/8" data-testid="care-candidates">
                  {candidates.data.map((clinician) => {
                    const relationship = profileRelationships.find((item) => item.clinician_id === clinician.id);
                    const active = !!relationship && !relationship.revoked_at && relationship.status !== 'rejected';
                    const requestLabel = relationship?.status === 'pending' && !relationship.revoked_at
                      ? relationship.initiated_by === 'clinician' ? 'ct.pending_you' : 'ct.pending_doctor'
                      : relationship?.status === 'accepted' && !relationship.revoked_at
                        ? 'ct.active'
                        : 'ct.request_access';
                    return (
                      <li key={clinician.id} className="flex flex-col sm:flex-row sm:items-center gap-3 py-4">
                        <div className="flex-1 min-w-0">
                          <p className="font-medium text-ink-900">{clinician.display_name}</p>
                          <p className="text-xs text-ink-500 mt-1">{t('ct.internal_approval')}</p>
                        </div>
                        <Button
                          size="sm"
                          variant="secondary"
                          loading={busy === clinician.id}
                          disabled={!!active || !!dependent || !profile}
                          onClick={() => grant(clinician)}
                          data-testid={`grant-${clinician.id}`}
                        >{t(requestLabel)}</Button>
                      </li>
                    );
                  })}
                </ul>
              ) : <Empty scene="patients">{t('ct.no_candidates')}</Empty>}
            </div>
          </Card>

          <Card data-testid="patient-clinician-invitations">
            <CardHeader title={t('ct.invitations_title')} eyebrow={t('ct.invitations_notice')} />
            {relationships.loading ? <Spinner /> : !pendingInvitations.length ? <Empty scene="patients">{t('ct.no_invitations')}</Empty> : (
              <ul className="divide-y divide-ink-900/8">
                {pendingInvitations.map((invitation) => (
                  <li key={invitation.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center">
                    <div className="min-w-0 flex-1">
                      <p className="font-medium text-ink-900">{invitation.clinician_display_name}</p>
                      <p className="mt-1 text-sm text-ink-600">{t('ct.scope')}</p>
                    </div>
                    <Button
                      size="sm"
                      variant="secondary"
                      loading={busy === invitation.id}
                      disabled={busy !== null || !!dependent}
                      onClick={() => respondToInvitation(invitation, 'reject')}
                      data-testid={`decline-clinician-invitation-${invitation.id}`}
                    >{t('ct.reject_request')}</Button>
                    <Button
                      size="sm"
                      variant="clay"
                      loading={busy === invitation.id}
                      disabled={busy !== null || !!dependent}
                      onClick={() => respondToInvitation(invitation, 'accept')}
                      data-testid={`accept-clinician-invitation-${invitation.id}`}
                    >{t('ct.accept_invitation')}</Button>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <CardHeader title={t('ct.access_title')} />
            {!!relationships.error && <div className="px-5"><ErrorBox error={relationships.error} onRetry={relationships.reload} /></div>}
            {relationships.loading ? <Spinner /> : !relationshipHistory.length ? <Empty scene="patients">{t('ct.no_grants')}</Empty> : (
              <ul className="divide-y divide-ink-900/8" data-testid="care-relationships">
                {relationshipHistory.map((relationship) => {
                  const statusLabel = relationship.status === 'rejected'
                    ? 'ct.rejected'
                    : relationship.revoked_at
                      ? 'ct.revoked'
                      : relationship.status === 'pending'
                        ? relationship.initiated_by === 'clinician' ? 'ct.pending_you' : 'ct.pending_doctor'
                        : 'ct.active';
                  const active = relationship.status === 'accepted' && !relationship.revoked_at;
                  return (
                    <li key={relationship.id} className="flex flex-col sm:flex-row sm:items-center gap-3 px-5 py-4">
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-ink-900">{relationship.clinician_display_name}</p>
                        <p className="text-sm text-ink-600 mt-1">{t('ct.scope')}</p>
                        <p className="text-xs text-ink-500 mt-1">{t(statusLabel)} · {t('ct.granted_at')} {fmtRelative(relationship.granted_at, locale)}</p>
                      </div>
                      {active && <Button size="sm" variant="danger" loading={busy === relationship.id} onClick={() => revoke(relationship)} data-testid={`revoke-${relationship.id}`}>{t('ct.revoke')}</Button>}
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>
        </div>
      ) : (
        <div className="space-y-5">
          <p className="rounded-2xl border hairline bg-bone-50 px-5 py-4 text-sm text-ink-600">{t('ct.scope')} {t('ct.private_notice')}</p>
          {clinicianVerification.loading ? <Spinner /> : clinicianVerification.error ? <ErrorBox error={clinicianVerification.error} onRetry={clinicianVerification.reload} /> :
            !clinicianApproved ? <p className="rounded-xl bg-soon-bg px-4 py-3 text-sm text-soon" role="status">{t('ct.not_approved')}</p> :
              <>
                {!!activeGrants.error && <ErrorBox error={activeGrants.error} onRetry={activeGrants.reload} />}
                <Card data-testid="clinician-care-requests">
                  <CardHeader title={t('ct.pending_requests')} eyebrow={t('ct.scope')} />
                  {!!pendingRequests.error && <div className="px-5"><ErrorBox error={pendingRequests.error} onRetry={pendingRequests.reload} /></div>}
                  {pendingRequests.loading ? <Spinner /> : !pendingRequests.data?.length ? <Empty scene="patients">{t('ct.no_pending_requests')}</Empty> : (
                    <ul className="divide-y divide-ink-900/8">
                      {pendingRequests.data.map((request) => (
                        <li key={request.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center">
                          <div className="min-w-0 flex-1">
                            <p className="font-medium text-ink-900">{request.display_name}</p>
                            <p className="mt-1 text-xs text-ink-500">{t('ct.requested_at')} {fmtRelative(request.requested_at, locale)}</p>
                          </div>
                          <Button
                            size="sm"
                            variant="secondary"
                            loading={busy === request.id}
                            disabled={busy !== null}
                            onClick={() => respond(request, 'reject')}
                            data-testid={`reject-care-request-${request.id}`}
                          >{t('ct.reject_request')}</Button>
                          <Button
                            size="sm"
                            variant="clay"
                            loading={busy === request.id}
                            disabled={busy !== null}
                            onClick={() => respond(request, 'accept')}
                            data-testid={`accept-care-request-${request.id}`}
                          >{t('ct.accept_request')}</Button>
                        </li>
                      ))}
                    </ul>
                  )}
                </Card>
                {activeGrants.loading ? <Spinner /> : !activeGrants.data?.length ? <Card><Empty scene="patients">{t('ct.patient_empty')}</Empty></Card> : (
                  <ul className="grid gap-4 md:grid-cols-2" data-testid="active-care-grants">
                    {activeGrants.data.map((grant) => <ClinicianGrant key={grant.id} grant={grant} locale={locale} />)}
                  </ul>
                )}
              </>
          }
        </div>
      )}
    </>
  );
}

function ClinicianGrant({ grant, locale }: { grant: ActiveGrant; locale: 'en' | 'fr' | 'ar' }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const summary = useApi<{ profile: { id: string; display_name: string; birth_year: number | null; sex: string } }>(
    open ? `/clinician/care-relationships/${grant.id}/profile-summary` : null,
  );
  return (
    <li id={`grant-${grant.id}`}>
      <Card>
        <CardHeader
          title={<span className="inline-flex items-center gap-2"><UserRound className="size-5" aria-hidden />{grant.display_name}</span>}
          action={<Badge tone="ok">{t('ct.active')}</Badge>}
        />
        <div className="px-5 pb-5">
          <p className="text-sm text-ink-600">{t('ct.scope')}</p>
          <p className="text-xs text-ink-500 mt-1">{t('ct.granted_at')} {fmtRelative(grant.granted_at, locale)}</p>
          <Button className="mt-4" size="sm" variant="secondary" aria-expanded={open} onClick={() => setOpen((value) => !value)}>
            {open ? t('c.close') : t('ct.open_summary')}
          </Button>
          {open && (
            <section className="mt-4 border-t hairline pt-4" aria-label={t('ct.summary_title')}>
              <h3 className="font-medium text-ink-900">{t('ct.summary_title')}</h3>
              {summary.loading && <Spinner />}
              {!!summary.error && <ErrorBox error={summary.error} onRetry={summary.reload} />}
              {summary.data && (
                <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
                  <dt className="text-ink-500">{t('ct.patient_name')}</dt><dd className="text-ink-900">{summary.data.profile.display_name}</dd>
                  <dt className="text-ink-500">{t('ct.birth_year')}</dt><dd className="text-ink-900">{summary.data.profile.birth_year ?? '—'}</dd>
                  <dt className="text-ink-500">{t('ct.sex')}</dt><dd className="text-ink-900">{summary.data.profile.sex}</dd>
                </dl>
              )}
            </section>
          )}
        </div>
      </Card>
    </li>
  );
}
