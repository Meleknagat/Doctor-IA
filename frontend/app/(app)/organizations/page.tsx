'use client';
import { useState, type FormEvent } from 'react';
import Link from 'next/link';
import { Badge, Button, Card, CardHeader, Empty, ErrorBox, Field, Input, PageHeader, Select, Spinner } from '@/components/ui';
import { post } from '@/lib/api';
import { fmtDateTime } from '@/lib/format';
import { useApi } from '@/lib/hooks';
import { useT } from '@/lib/i18n';
import { useSession } from '@/lib/store';

type OrganizationKind = 'clinic' | 'pharmacy';
type OrganizationState = 'pending_review' | 'admin_approved' | 'admin_rejected' | 'needs_information' | 'suspended';
interface Organization {
  id: string;
  name: string;
  kind: OrganizationKind;
  review_state: OrganizationState;
  created_at: string;
}

const STATE_LABELS: Record<OrganizationState, 'org.pending_review' | 'org.admin_approved' | 'org.admin_rejected' | 'org.needs_information' | 'org.suspended'> = {
  pending_review: 'org.pending_review',
  admin_approved: 'org.admin_approved',
  admin_rejected: 'org.admin_rejected',
  needs_information: 'org.needs_information',
  suspended: 'org.suspended',
};
const STATE_TONES: Record<OrganizationState, 'warn' | 'ok' | 'neutral'> = {
  pending_review: 'warn',
  admin_approved: 'ok',
  admin_rejected: 'neutral',
  needs_information: 'warn',
  suspended: 'neutral',
};

export default function OrganizationsPage() {
  const t = useT();
  const { locale, me } = useSession();
  const organizations = useApi<Organization[]>('/me/organizations');
  const [name, setName] = useState('');
  const [kind, setKind] = useState<OrganizationKind>('clinic');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [message, setMessage] = useState('');

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setMessage('');
    try {
      await post('/organizations/request', { name, kind });
      setName('');
      setMessage(t('org.submitted'));
      await organizations.reload();
    } catch (requestError) {
      setError(requestError);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title={t('org.title')} lead={t('org.lead')} />
      <div className="space-y-5">
        <Card>
          <CardHeader title={t('org.request_title')} />
          <form className="px-5 pb-5 space-y-4 max-w-xl" onSubmit={submit}>
            <p className="text-sm text-ink-500">{t('org.notice')}</p>
            <Field label={t('org.name')}>
              {(id) => <Input id={id} value={name} onChange={(event) => setName(event.target.value)} maxLength={160} required autoComplete="organization" />}
            </Field>
            <Field label={t('org.kind')}>
              {(id) => (
                <Select id={id} value={kind} onChange={(event) => {
                  const value = event.currentTarget.value;
                  if (value === 'clinic' || value === 'pharmacy') setKind(value);
                }}>
                  <option value="clinic">{t('org.clinic')}</option>
                  <option value="pharmacy">{t('org.pharmacy')}</option>
                </Select>
              )}
            </Field>
            {!!error && <ErrorBox error={error} />}
            {message && <p className="text-sm text-routine" role="status">{message}</p>}
            <Button type="submit" loading={busy} disabled={!name.trim()}>{t('org.submit')}</Button>
          </form>
        </Card>

        <Card>
          <CardHeader title={t('org.my_list')} />
          {!!organizations.error && <div className="px-5"><ErrorBox error={organizations.error} onRetry={organizations.reload} /></div>}
          {organizations.loading ? <Spinner /> : !organizations.data?.length ? <Empty>{t('org.empty')}</Empty> : (
            <ul className="divide-y divide-ink-900/8" data-testid="my-organizations">
              {organizations.data.map((organization) => (
                <li key={organization.id} className="flex flex-col sm:flex-row sm:items-center gap-3 px-5 py-4">
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-ink-900">{organization.name}</p>
                    <p className="mt-1 text-xs text-ink-500">{t(organization.kind === 'clinic' ? 'org.clinic' : 'org.pharmacy')} · {fmtDateTime(organization.created_at, locale)}</p>
                  </div>
                  <Badge tone={STATE_TONES[organization.review_state]}>{t(STATE_LABELS[organization.review_state])}</Badge>
                  {organization.kind === 'pharmacy' && me?.user.role === 'pharmacy' && <Link href="/pharmacy-portal"><Button variant="light">{t('pharmacy.open')}</Button></Link>}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}
