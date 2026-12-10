'use client';
import { useState, type FormEvent } from 'react';
import Link from 'next/link';
import { Badge, Button, Card, CardHeader, Empty, ErrorBox, Field, Input, PageHeader, Select, Spinner, Textarea } from '@/components/ui';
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
interface ReviewMessage {
  id: string;
  author_role: 'admin' | 'owner';
  content: string;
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
          {organizations.loading && !organizations.data ? <Spinner /> : !organizations.data?.length ? <Empty scene="organizations">{t('org.empty')}</Empty> : (
            <ul className="divide-y divide-ink-900/8" data-testid="my-organizations">
              {organizations.data.map((organization) => (
                <MyOrganizationItem
                  key={organization.id}
                  organization={organization}
                  locale={locale}
                  isPharmacyUser={me?.user.role === 'pharmacy'}
                  reload={organizations.reload}
                />
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}

function MyOrganizationItem({
  organization,
  locale,
  isPharmacyUser,
  reload,
}: {
  organization: Organization;
  locale: ReturnType<typeof useSession.getState>['locale'];
  isPharmacyUser: boolean;
  reload: () => void | Promise<void>;
}) {
  const t = useT();
  const [conversationOpen, setConversationOpen] = useState(organization.review_state === 'needs_information');
  const [response, setResponse] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const messages = useApi<ReviewMessage[]>(
    conversationOpen ? `/organizations/${organization.id}/review-messages` : null,
  );
  const canRespond = organization.review_state === 'needs_information';

  const submitResponse = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!response.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await post(`/organizations/${organization.id}/information-response`, {
        content: response.trim(),
      });
      setResponse('');
      setConversationOpen(true);
      await reload();
      await messages.reload();
    } catch (requestError) {
      setError(requestError);
    } finally {
      setBusy(false);
    }
  };

  return (
    <li className="border-t hairline px-5 py-4" data-testid={`my-organization-${organization.id}`}>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="min-w-0 flex-1">
          <p className="font-medium text-ink-900">{organization.name}</p>
          <p className="mt-1 text-xs text-ink-500">{t(organization.kind === 'clinic' ? 'org.clinic' : 'org.pharmacy')} · {fmtDateTime(organization.created_at, locale)}</p>
        </div>
        <Badge tone={STATE_TONES[organization.review_state]}>{t(STATE_LABELS[organization.review_state])}</Badge>
        {organization.kind === 'pharmacy' && isPharmacyUser && <Link href="/pharmacy-portal"><Button variant="primary">{t('pharmacy.open')}</Button></Link>}
        <Button
          type="button"
          size="sm"
          variant="secondary"
          aria-expanded={conversationOpen}
          onClick={() => setConversationOpen((open) => !open)}
        >
          {t(conversationOpen ? 'org.hide_conversation' : 'org.view_conversation')}
        </Button>
      </div>
      {conversationOpen && (
        <div className="mt-4 space-y-4">
          <ReviewMessageList messages={messages.data ?? []} loading={messages.loading} locale={locale} />
          {!!messages.error && <ErrorBox error={messages.error} onRetry={messages.reload} />}
          {canRespond && (
            <form onSubmit={submitResponse} className="space-y-3 rounded-xl border hairline bg-bone-100 p-4">
              <p className="text-xs text-ink-500">{t('org.response_privacy')}</p>
              <Field label={t('org.information_response')}>
                {(id) => (
                  <Textarea
                    id={id}
                    value={response}
                    onChange={(event) => setResponse(event.target.value)}
                    maxLength={2000}
                    required
                    data-testid="organization-information-response"
                  />
                )}
              </Field>
              {!!error && <ErrorBox error={error} />}
              <Button type="submit" size="sm" loading={busy} disabled={busy || !response.trim()}>
                {t('org.send_response')}
              </Button>
            </form>
          )}
        </div>
      )}
    </li>
  );
}

function ReviewMessageList({
  messages,
  loading,
  locale,
}: {
  messages: ReviewMessage[];
  loading: boolean;
  locale: ReturnType<typeof useSession.getState>['locale'];
}) {
  const t = useT();
  if (loading) return <Spinner />;
  if (!messages.length) return <p className="text-sm text-ink-500">{t('org.no_messages')}</p>;
  return (
    <ol className="space-y-3" data-testid="organization-review-messages">
      {messages.map((message) => (
        <li key={message.id} className="rounded-xl border hairline bg-white p-3">
          <div className="mb-1 flex flex-wrap items-center justify-between gap-2 text-xs text-ink-500">
            <span>{t(message.author_role === 'admin' ? 'org.admin_author' : 'org.owner_author')}</span>
            <time dateTime={message.created_at}>{fmtDateTime(message.created_at, locale)}</time>
          </div>
          <p className="whitespace-pre-wrap text-sm text-ink-900">{message.content}</p>
        </li>
      ))}
    </ol>
  );
}
