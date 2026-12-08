'use client';
import Link from 'next/link';
import { useEffect, useMemo, useState } from 'react';
import { MessageCircle, RefreshCw, Send, ShieldAlert } from 'lucide-react';
import { Badge, Button, Card, CardHeader, Checkbox, Empty, ErrorBox, Field, PageHeader, Select, Spinner, Textarea } from '@/components/ui';
import { post } from '@/lib/api';
import { fmtDateTime } from '@/lib/format';
import { useApi } from '@/lib/hooks';
import { useT } from '@/lib/i18n';
import { useSession } from '@/lib/store';

interface CareRelationship {
  id: string;
  profile_id: string;
  clinician_id: string;
  clinician_display_name: string | null;
  revoked_at: string | null;
}
interface Conversation {
  id: string;
  relationship_id: string;
  profile_id: string;
  counterpart_name: string;
  profile_display_name: string;
  unread_count: number;
  last_message_at: string | null;
  created_at: string;
  can_send: boolean;
}
interface SecureMessage {
  id: string;
  sender_user_id: string;
  content: string;
  created_at: string;
  read_at: string | null;
}

export default function MessagesPage() {
  const t = useT();
  const { me, locale } = useSession();
  const role = me?.user.role;
  const patient = role === 'patient';
  const clinician = role === 'clinician';
  const selfProfile = me?.profiles.find((profile) => profile.relationship === 'self');
  const relationships = useApi<CareRelationship[]>(patient ? '/care-relationships' : null);
  const verification = useApi<{ status: string }>(clinician ? '/me/clinician-verification' : null);
  const clinicianApproved = verification.data?.status === 'admin_approved';
  const canList = patient || (clinician && clinicianApproved);
  const conversations = useApi<Conversation[]>(canList ? '/conversations' : null);
  const activeRelationships = useMemo(
    () => (relationships.data ?? []).filter((item) => item.profile_id === selfProfile?.id && !item.revoked_at),
    [relationships.data, selfProfile?.id],
  );
  const [selectedRelationshipId, setSelectedRelationshipId] = useState('');
  const [selectedConversationId, setSelectedConversationId] = useState('');
  const [draft, setDraft] = useState('');
  const [acceptNotice, setAcceptNotice] = useState(false);
  const [sending, setSending] = useState(false);
  const [mutationError, setMutationError] = useState<unknown>(null);

  const selectedRelationship = activeRelationships.find((item) => item.id === selectedRelationshipId);
  const selectedConversation = conversations.data?.find((item) => item.id === selectedConversationId);
  const existingConversation = conversations.data?.find((item) => item.relationship_id === selectedRelationshipId);

  useEffect(() => {
    if (patient && !selectedRelationshipId && activeRelationships.length) {
      setSelectedRelationshipId(activeRelationships[0].id);
    }
  }, [patient, selectedRelationshipId, activeRelationships]);

  useEffect(() => {
    if (!patient || !selectedRelationshipId) return;
    const existing = conversations.data?.find((item) => item.relationship_id === selectedRelationshipId);
    if (existing && selectedConversationId !== existing.id) setSelectedConversationId(existing.id);
    if (!existing && selectedConversationId) {
      const current = conversations.data?.find((item) => item.id === selectedConversationId);
      if (current?.relationship_id !== selectedRelationshipId) setSelectedConversationId('');
    }
  }, [patient, selectedRelationshipId, conversations.data, selectedConversationId]);

  useEffect(() => {
    setAcceptNotice(false);
    setMutationError(null);
  }, [selectedRelationshipId]);

  useEffect(() => {
    if (clinician && !selectedConversationId && conversations.data?.length) {
      setSelectedConversationId(conversations.data[0].id);
    }
  }, [clinician, selectedConversationId, conversations.data]);

  const chooseConversation = (conversation: Conversation) => {
    setSelectedConversationId(conversation.id);
    setSelectedRelationshipId(conversation.relationship_id);
  };

  const startConversation = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedRelationship || !acceptNotice || !draft.trim()) return;
    setSending(true);
    setMutationError(null);
    try {
      const result = await post<{ id: string }>('/conversations', {
        relationship_id: selectedRelationship.id,
        content: draft,
        accept_messaging_notice: true,
      });
      setDraft('');
      setAcceptNotice(false);
      setSelectedConversationId(result.id);
      await conversations.reload();
    } catch (error) {
      setMutationError(error);
    } finally {
      setSending(false);
    }
  };

  return (
    <>
      <PageHeader title={t('msg.title')} lead={t('msg.lead')} />
      <div className="mb-5 flex items-start gap-3 rounded-2xl border border-soon/20 bg-soon-bg px-4 py-3 text-sm text-soon" role="note">
        <ShieldAlert className="mt-0.5 size-5 shrink-0" aria-hidden />
        <p>{t('msg.notice')}</p>
      </div>
      {clinician && (verification.loading ? <Spinner /> : verification.error ? <ErrorBox error={verification.error} onRetry={verification.reload} /> :
        !clinicianApproved ? <p className="mb-5 rounded-xl bg-soon-bg px-4 py-3 text-sm text-soon" role="status">{t('ct.not_approved')}</p> : null)}

      <div className="grid gap-5 lg:grid-cols-[minmax(260px,0.8fr)_minmax(0,1.5fr)]" data-testid="secure-messaging">
        <Card>
          <CardHeader title={t('msg.threads')} action={<Button size="sm" variant="secondary" icon={<RefreshCw className="size-4" aria-hidden />} onClick={() => conversations.reload()}>{t('msg.refresh')}</Button>} />
          <div className="px-5 pb-5">
            {patient && activeRelationships.length > 0 && !selectedConversation?.can_send && (
              <Field label={t('msg.choose_clinician')} className="mb-4">
                {(id) => (
                  <Select id={id} value={selectedRelationshipId} onChange={(event) => {
                    setSelectedRelationshipId(event.target.value);
                    const match = conversations.data?.find((item) => item.relationship_id === event.target.value);
                    setSelectedConversationId(match?.id ?? '');
                  }}>
                    {activeRelationships.map((relationship) => (
                      <option key={relationship.id} value={relationship.id}>
                        {relationship.clinician_display_name ?? t('nav.review')}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            )}
            {conversations.error ? <ErrorBox error={conversations.error} onRetry={conversations.reload} /> : null}
            {relationships.error ? <ErrorBox error={relationships.error} onRetry={relationships.reload} /> : null}
            {conversations.loading || (patient && relationships.loading) ? <Spinner /> :
              conversations.data?.length ? (
                <ul className="space-y-2" data-testid="conversation-list">
                  {conversations.data.map((conversation) => (
                    <li key={conversation.id}>
                      <button
                        type="button"
                        onClick={() => chooseConversation(conversation)}
                        aria-current={selectedConversationId === conversation.id ? 'true' : undefined}
                        className={`w-full rounded-xl border p-3 text-start transition ${selectedConversationId === conversation.id ? 'border-cyan-700 bg-cyan-50' : 'border-ink-900/10 bg-white hover:bg-bone-100'}`}
                        data-testid={`conversation-${conversation.id}`}
                      >
                        <span className="flex items-center justify-between gap-2">
                          <span className="font-medium text-ink-900">{conversation.counterpart_name}</span>
                          {!!conversation.unread_count && <Badge tone="ok">{conversation.unread_count} {t('msg.unread')}</Badge>}
                        </span>
                        {clinician && <span className="mt-1 block text-xs text-ink-500">{conversation.profile_display_name}</span>}
                        {!conversation.can_send && <span className="mt-1 block text-xs text-ink-500">{t('msg.archive_label')}</span>}
                        {conversation.last_message_at && <time className="mt-1 block text-xs text-ink-400">{fmtDateTime(conversation.last_message_at, locale)}</time>}
                      </button>
                    </li>
                  ))}
                </ul>
              ) : <div data-testid="conversation-empty"><Empty>{t('msg.no_threads')}</Empty></div>}
          </div>
        </Card>

        <Card>
          {selectedConversation ? (
            <ConversationThread
              key={selectedConversation.id}
              conversation={selectedConversation}
              userId={me?.user.id ?? ''}
              locale={locale}
              onSent={conversations.reload}
            />
          ) : patient && selectedRelationship ? (
            <>
              <CardHeader title={selectedRelationship.clinician_display_name ?? t('msg.choose_clinician')} />
              {existingConversation && !existingConversation.can_send ? (
                <p className="px-5 pb-5 text-sm text-ink-600" role="note">{t('msg.archive_only')}</p>
              ) : (
                <form className="space-y-4 px-5 pb-5" onSubmit={startConversation} data-testid="new-message-form">
                  {!!mutationError && <ErrorBox error={mutationError} />}
                  <Field label={t('msg.message_label')}>
                    {(id) => <Textarea id={id} rows={4} maxLength={4000} value={draft} onChange={(event) => setDraft(event.target.value)} required />}
                  </Field>
                  {!existingConversation && <Checkbox checked={acceptNotice} onChange={setAcceptNotice}>{t('msg.start_consent')}</Checkbox>}
                  <Button type="submit" loading={sending} disabled={!draft.trim() || (!existingConversation && !acceptNotice)} icon={<Send className="size-4" aria-hidden />}>{t('msg.send')}</Button>
                </form>
              )}
            </>
          ) : patient && !activeRelationships.length ? (
            <Empty icon={<MessageCircle className="size-8" aria-hidden />} action={<Link href="/care-team"><Button variant="secondary">{t('msg.open_care_team')}</Button></Link>}>
              {t('msg.no_relationship')}
            </Empty>
          ) : selectedConversationId && !selectedConversation ? (
            <Spinner />
          ) : (
            <Empty>{t('msg.choose_thread')}</Empty>
          )}
        </Card>
      </div>
    </>
  );
}

function ConversationThread({
  conversation,
  userId,
  locale,
  onSent,
}: {
  conversation: Conversation;
  userId: string;
  locale: 'en' | 'fr' | 'ar';
  onSent: () => Promise<void>;
}) {
  const t = useT();
  const messages = useApi<SecureMessage[]>(`/conversations/${conversation.id}/messages`);
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const send = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!draft.trim() || !conversation.can_send) return;
    setSending(true);
    setError(null);
    try {
      await post(`/conversations/${conversation.id}/messages`, { content: draft });
      setDraft('');
      await Promise.all([messages.reload(), onSent()]);
    } catch (sendError) {
      setError(sendError);
    } finally {
      setSending(false);
    }
  };

  return (
    <>
      <CardHeader
        title={conversation.counterpart_name}
        eyebrow={conversation.profile_display_name}
        action={<Button size="sm" variant="secondary" icon={<RefreshCw className="size-4" aria-hidden />} onClick={() => messages.reload()}>{t('msg.refresh')}</Button>}
      />
      <div className="space-y-3 px-5 pb-5" data-testid="message-thread">
        {messages.loading ? <Spinner /> : messages.error ? <ErrorBox error={messages.error} onRetry={messages.reload} /> :
          !messages.data?.length ? <Empty>{t('msg.no_threads')}</Empty> : (
            <ol className="max-h-[55vh] space-y-3 overflow-y-auto rounded-xl border border-ink-900/8 bg-white p-3" aria-label={t('msg.threads')}>
              {messages.data.map((message) => {
                const own = message.sender_user_id === userId;
                return (
                  <li key={message.id} className={`max-w-[88%] rounded-2xl px-4 py-3 ${own ? 'ms-auto bg-brand-700 text-white' : 'me-auto bg-bone-100 text-ink-900'}`}>
                    <p className="whitespace-pre-wrap break-words text-sm">{message.content}</p>
                    <p className={`mt-2 text-[11px] ${own ? 'text-white/75' : 'text-ink-500'}`}>
                      {fmtDateTime(message.created_at, locale)}{own ? ` · ${message.read_at ? t('msg.read') : t('msg.sent')}` : ''}
                    </p>
                  </li>
                );
              })}
            </ol>
          )}
        {!conversation.can_send ? <p className="rounded-xl bg-soon-bg px-4 py-3 text-sm text-soon" role="note">{t('msg.archive_only')}</p> : (
          <form onSubmit={send} className="space-y-3" data-testid="reply-form">
            {error ? <ErrorBox error={error} /> : null}
            <Field label={t('msg.message_label')}>
              {(id) => <Textarea id={id} rows={3} maxLength={4000} value={draft} onChange={(event) => setDraft(event.target.value)} required />}
            </Field>
            <Button type="submit" loading={sending} disabled={!draft.trim()} icon={<Send className="size-4" aria-hidden />}>{t('msg.send')}</Button>
          </form>
        )}
      </div>
    </>
  );
}
