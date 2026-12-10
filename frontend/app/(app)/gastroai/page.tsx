'use client';

import { useEffect, useMemo, useState, type FormEvent } from 'react';
import Link from 'next/link';
import {
  AlertTriangle, BrainCircuit, CheckCircle2, FileText, LoaderCircle, MessageSquarePlus,
  Send, ShieldCheck, Share2, Trash2,
} from 'lucide-react';
import { del, post, qs } from '@/lib/api';
import { fmtDateTime } from '@/lib/format';
import { useApi } from '@/lib/hooks';
import { useT, type TKey } from '@/lib/i18n';
import { useProfile, useSession } from '@/lib/store';
import { Badge, Button, Card, Checkbox, ErrorBox, Field, PageHeader, Select, Spinner, Textarea } from '@/components/ui';
import { WorkspaceBackdrop } from '@/components/shell/WorkspaceBackdrop';

interface GastroMessage {
  id: string;
  seq: number;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
}

interface GastroConversation {
  id: string;
  profile_id: string;
  title: string | null;
  status: 'active' | 'escalated';
  created_at: string;
  updated_at: string;
  messages?: GastroMessage[];
}

interface GastroStatus {
  available: boolean;
  model: string;
}

interface CareRelationship {
  id: string;
  profile_id: string;
  clinician_id: string;
  clinician_display_name: string | null;
  status: string;
  revoked_at: string | null;
}

interface Clinician {
  id: string;
  display_name: string;
}

interface SharedSummary {
  id: string;
  clinician_name: string;
  created_at: string;
  revoked_at: string | null;
}

const SUGGESTIONS = ['ga.suggestion_1', 'ga.suggestion_2', 'ga.suggestion_3'] as const;

export default function GastroAIPage() {
  const t = useT();
  const locale = useSession((state) => state.locale);
  const profile = useProfile();
  const profileId = profile?.id ?? null;
  const conversationsPath = profileId
    ? `/gastroai/conversations${qs({ profile_id: profileId })}`
    : null;
  const conversations = useApi<GastroConversation[]>(conversationsPath);
  const status = useApi<GastroStatus>('/gastroai/status');
  const relationships = useApi<CareRelationship[]>(profileId ? '/care-relationships' : null);
  const clinicians = useApi<Clinician[]>(
    profile?.relationship === 'self' ? '/care-relationships/clinicians' : null,
  );
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draft, setDraft] = useState('');
  const [includeContext, setIncludeContext] = useState(false);
  const [sending, setSending] = useState(false);
  const [mutationError, setMutationError] = useState<unknown>(null);
  const conversationPath = selectedId
    ? `/gastroai/conversations/${selectedId}`
    : null;
  const conversation = useApi<GastroConversation>(conversationPath);
  const sharedSummaries = useApi<SharedSummary[]>(
    selectedId ? `/gastroai/conversations/${selectedId}/shares` : null,
  );
  const [shareOpen, setShareOpen] = useState(false);
  const [summaryDraft, setSummaryDraft] = useState('');
  const [shareClinicianId, setShareClinicianId] = useState('');
  const [shareBusy, setShareBusy] = useState(false);
  const [shareError, setShareError] = useState<unknown>(null);
  const [shareNotice, setShareNotice] = useState('');
  const selected = useMemo(
    () => conversations.data?.find((item) => item.id === selectedId) ?? null,
    [conversations.data, selectedId],
  );
  const activeConversation = conversation.data?.id === selectedId
    ? conversation.data
    : null;
  const shareableClinicians = useMemo(() => {
    const activeClinicianIds = new Set(
      (relationships.data ?? [])
        .filter((relationship) =>
          relationship.profile_id === profileId
          && relationship.status === 'accepted'
          && !relationship.revoked_at,
        )
        .map((relationship) => relationship.clinician_id),
    );
    return (clinicians.data ?? []).filter((clinician) => activeClinicianIds.has(clinician.id));
  }, [clinicians.data, profileId, relationships.data]);

  useEffect(() => {
    setSelectedId(null);
    setDraft('');
    setIncludeContext(false);
  }, [profileId]);

  useEffect(() => {
    if (!selectedId && conversations.data?.length) {
      setSelectedId(conversations.data[0].id);
    }
  }, [conversations.data, selectedId]);

  const createConversation = async () => {
    if (!profileId) throw new Error('patient_profile_required');
    const created = await post<GastroConversation>('/gastroai/conversations', {
      profile_id: profileId,
    });
    setSelectedId(created.id);
    await conversations.reload();
    return created.id;
  };

  const sendMessage = async (text: string) => {
    const message = text.trim();
    if (!message || sending || !profileId) return;
    setSending(true);
    setMutationError(null);
    setDraft('');
    try {
      const conversationId = selectedId ?? await createConversation();
      await post('/gastroai/chat', {
        conversation_id: conversationId,
        message,
        include_context: includeContext,
      });
      await Promise.all([conversation.reload(), conversations.reload()]);
    } catch (error) {
      setMutationError(error);
      await Promise.all([conversation.reload(), conversations.reload()]);
    } finally {
      setSending(false);
    }
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    await sendMessage(draft);
  };

  const startFresh = async () => {
    setMutationError(null);
    setDraft('');
    setIncludeContext(false);
    try {
      await createConversation();
    } catch (error) {
      setMutationError(error);
    }
  };

  const deleteSelected = async () => {
    if (!selectedId || !window.confirm(t('ga.confirm_delete'))) return;
    setMutationError(null);
    try {
      await del(`/gastroai/conversations/${selectedId}`);
      setSelectedId(null);
      await conversations.reload();
    } catch (error) {
      setMutationError(error);
    }
  };

  const prepareSummary = () => {
    if (!activeConversation) return;
    const userMessages = (activeConversation.messages ?? [])
      .filter((message) => message.role === 'user')
      .map((message) => `• ${message.content}`);
    setSummaryDraft(userMessages.join('\n').slice(0, 2000));
    setShareClinicianId(shareableClinicians[0]?.id ?? '');
    setShareError(null);
    setShareNotice('');
    setShareOpen(true);
  };

  const shareSummary = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedId || !shareClinicianId || !summaryDraft.trim()) return;
    setShareBusy(true);
    setShareError(null);
    try {
      await post(`/gastroai/conversations/${selectedId}/share-summary`, {
        clinician_id: shareClinicianId,
        summary: summaryDraft.trim(),
      });
      setShareOpen(false);
      setShareNotice(t('ga.shared_success'));
      await sharedSummaries.reload();
    } catch (error) {
      setShareError(error);
    } finally {
      setShareBusy(false);
    }
  };

  const revokeSummary = async (shareId: string) => {
    if (!selectedId) return;
    try {
      await del(`/gastroai/conversations/${selectedId}/shares/${shareId}`);
      await sharedSummaries.reload();
    } catch (error) {
      setShareError(error);
    }
  };

  const sendSuggestion = async (key: (typeof SUGGESTIONS)[number]) => {
    await sendMessage(t(key));
  };

  return (
    <div className="mx-auto max-w-7xl" data-testid="gastroai-page">
      <PageHeader
        eyebrow={profile?.display_name}
        title={t('ga.title')}
        lead={t('ga.intro')}
        actions={(
          <Badge tone={status.data?.available ? 'ok' : 'warn'}>
            {status.data?.available ? (
              <CheckCircle2 className="size-3.5" aria-hidden />
            ) : (
              <AlertTriangle className="size-3.5" aria-hidden />
            )}
            {status.data?.available ? t('ga.connected') : t('ga.disconnected')}
          </Badge>
        )}
      />

      <section className="dashboard-reveal relative isolate mb-6 overflow-hidden rounded-3xl border border-brand-600/10 bg-ink-900 p-6 text-white shadow-soft sm:p-8">
        <WorkspaceBackdrop scene="assistant" />
        <div className="relative z-10">
        <div className="flex items-start gap-4">
          <span className="grid size-12 shrink-0 place-items-center rounded-2xl border border-brand-600/10 bg-white text-brand-700 shadow-soft">
            <BrainCircuit className="size-6" aria-hidden />
          </span>
          <div className="min-w-0">
            <p className="eyebrow text-cyan-200">{t('ga.title')}</p>
            <h2 className="mt-2 font-display text-2xl leading-tight sm:text-3xl">{t('ga.subtitle')}</h2>
            <p className="mt-3 max-w-3xl text-sm leading-relaxed text-bone-100/80">{t('ga.intro')}</p>
          </div>
        </div>
        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          {[
            ['ga.feature_conversation', 'ga.feature_conversation_body'],
            ['ga.feature_context', 'ga.feature_context_body'],
            ['ga.feature_followup', 'ga.feature_followup_body'],
          ].map(([titleKey, bodyKey]) => (
            <div key={titleKey} className="rounded-2xl border border-white/15 bg-ink-950/45 p-4 shadow-soft backdrop-blur-sm">
              <p className="flex items-center gap-2 text-sm font-medium text-cyan-100">
              <ShieldCheck className="size-4 shrink-0" aria-hidden />{t(titleKey as TKey)}
              </p>
              <p className="mt-2 text-xs leading-relaxed text-bone-100/75">{t(bodyKey as TKey)}</p>
            </div>
          ))}
        </div>
        </div>
      </section>

      <Card className="mb-5 flex flex-wrap items-center justify-between gap-4 border-brand-600/15 bg-white p-5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-700">
            <FileText className="size-5" aria-hidden />
          </span>
          <div>
            <h2 className="font-display text-lg text-ink-900">{t('ga.guided_title')}</h2>
            <p className="mt-1 max-w-3xl text-sm leading-relaxed text-ink-600">{t('ga.guided_description')}</p>
          </div>
        </div>
        <Link href="/consultation?flow=gastroai" data-testid="gastroai-guided-consultation">
          <Button variant="clay" icon={<MessageSquarePlus className="size-4" aria-hidden />}>
            {t('ga.guided_cta')}
          </Button>
        </Link>
      </Card>

      <div className="mb-5 flex items-start gap-3 rounded-2xl border border-urgent/20 bg-urgent-bg px-4 py-3 text-sm text-urgent" role="note">
        <AlertTriangle className="mt-0.5 size-5 shrink-0" aria-hidden />
        <p>{t('ga.not_doctor')} <a href="/emergency" className="font-semibold underline underline-offset-2">{t('nav.emergency')}</a></p>
      </div>

      {!profileId ? (
        <Card className="p-6"><ErrorBox error={{ code: 'patient_profile_required' }} /></Card>
      ) : (
        <div className="grid gap-5 lg:grid-cols-[minmax(230px,0.72fr)_minmax(0,1.7fr)]">
          <Card className="dashboard-card overflow-hidden">
            <div className="flex items-center justify-between gap-2 border-b hairline px-4 py-4">
              <h2 className="font-display text-lg text-ink-900">{t('ga.history')}</h2>
              <Button size="sm" variant="secondary" icon={<MessageSquarePlus className="size-4" aria-hidden />} onClick={startFresh} data-testid="gastroai-new-conversation">
                {t('ga.new_chat')}
              </Button>
            </div>
            <div className="max-h-[34rem] space-y-2 overflow-y-auto p-3">
              {conversations.loading ? <Spinner /> : conversations.error ? (
                <ErrorBox error={conversations.error} onRetry={conversations.reload} />
              ) : !conversations.data?.length ? (
                <p className="px-2 py-4 text-sm leading-relaxed text-ink-500">{t('ga.empty_history')}</p>
              ) : conversations.data.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => { setSelectedId(item.id); setMutationError(null); }}
                  aria-current={item.id === selectedId ? 'true' : undefined}
                  className={`w-full rounded-xl border p-3 text-start transition ${item.id === selectedId ? 'gastroai-conversation-selected border-cyan-700 bg-cyan-50' : 'border-ink-900/10 bg-white hover:bg-bone-100'}`}
                  data-testid={`gastroai-conversation-${item.id}`}
                >
                  <span className="block truncate text-sm font-medium text-ink-900">{item.title || t('ga.new_chat')}</span>
                  <span className="mt-1 block text-xs text-ink-400">{fmtDateTime(item.updated_at, locale)}</span>
                </button>
              ))}
            </div>
          </Card>

          <Card className="dashboard-card flex min-h-[38rem] min-w-0 flex-col overflow-hidden" data-testid="gastroai-chat">
            <div className="flex items-center justify-between gap-3 border-b hairline px-5 py-4">
              <div className="min-w-0">
                <p className="eyebrow text-cyan-700">{t('ga.title')}</p>
                <h2 className="mt-1 truncate font-display text-xl text-ink-900">
                  {selected?.title || t('ga.welcome')}
                </h2>
              </div>
              {selected && (
                <Button size="sm" variant="ghost" icon={<Trash2 className="size-4" aria-hidden />} onClick={deleteSelected} aria-label={t('ga.delete')}>
                  <span className="hidden sm:inline">{t('ga.delete')}</span>
                </Button>
              )}
            </div>

            <div className="flex-1 space-y-4 overflow-y-auto px-4 py-5 sm:px-6" aria-live="polite">
              {!selectedId ? (
                <div className="mx-auto flex min-h-72 max-w-xl flex-col justify-center">
                  <div className="mx-auto mb-4 grid size-14 place-items-center rounded-2xl bg-cyan-50 text-cyan-800"><BrainCircuit className="size-7" aria-hidden /></div>
                  <h3 className="text-center font-display text-2xl text-ink-900">{t('ga.welcome')}</h3>
                  <p className="mt-2 text-center text-sm text-ink-500">{t('ga.no_messages')}</p>
                  <div className="mt-6 grid gap-2">
                    {SUGGESTIONS.map((key) => (
                      <button key={key} type="button" onClick={() => sendSuggestion(key)} disabled={sending} className="gastroai-suggestion rounded-xl border hairline bg-white px-4 py-3 text-start text-sm text-ink-700 transition hover:border-cyan-600 hover:bg-cyan-50 disabled:opacity-50">
                        {t(key)}
                      </button>
                    ))}
                  </div>
                </div>
              ) : conversation.loading && !activeConversation ? <Spinner /> :
                conversation.error && !activeConversation ? <ErrorBox error={conversation.error} onRetry={conversation.reload} /> :
                activeConversation?.messages?.length ? activeConversation.messages.map((message) => (
                  <div key={message.id} className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`} data-testid={`gastroai-message-${message.role}`}>
                    <article dir={locale === 'ar' ? 'rtl' : 'auto'} className={`max-w-[90%] rounded-2xl px-4 py-3 sm:max-w-[82%] ${message.role === 'user' ? 'rounded-ee-md bg-ink-950 text-white' : 'gastroai-assistant-bubble rounded-es-md border hairline bg-bone-100 text-ink-800'}`}>
                      <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{message.content}</p>
                      <time className={`mt-2 block text-[10px] ${message.role === 'user' ? 'text-white/60' : 'text-ink-400'}`} dateTime={message.created_at}>
                        {fmtDateTime(message.created_at, locale)}
                      </time>
                    </article>
                  </div>
                )) : !sending ? (
                  <div className="mx-auto flex min-h-72 max-w-xl flex-col justify-center">
                    <h3 className="text-center font-display text-2xl text-ink-900">{t('ga.welcome')}</h3>
                    <p className="mt-2 text-center text-sm text-ink-500">{t('ga.no_messages')}</p>
                    <div className="mt-6 grid gap-2">
                      {SUGGESTIONS.map((key) => (
                        <button key={key} type="button" onClick={() => sendSuggestion(key)} disabled={sending} className="gastroai-suggestion rounded-xl border hairline bg-white px-4 py-3 text-start text-sm text-ink-700 transition hover:border-cyan-600 hover:bg-cyan-50 disabled:opacity-50">
                          {t(key)}
                        </button>
                      ))}
                    </div>
                  </div>
                ) : null}
              {sending && (
                <div className="flex items-center gap-2 text-sm text-ink-500" role="status">
                  <LoaderCircle className="size-4 animate-spin text-cyan-700" aria-hidden />{t('ga.thinking')}
                </div>
              )}
              {mutationError !== null && <ErrorBox error={t('ga.error')} />}
            </div>

            {activeConversation?.messages?.some((message) => message.role === 'user')
              && profile?.relationship === 'self' && (
                <section className="space-y-3 border-t hairline px-4 py-4 sm:px-6" data-testid="gastroai-sharing">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <p className="max-w-xl text-xs leading-relaxed text-ink-500">{t('ga.share_notice')}</p>
                    <Button size="sm" variant="secondary" icon={<Share2 className="size-4" aria-hidden />} onClick={prepareSummary}>
                      {t('ga.prepare_share')}
                    </Button>
                  </div>
                  {shareNotice && <p className="text-sm text-routine" role="status">{shareNotice}</p>}
                  {sharedSummaries.data?.filter((item) => !item.revoked_at).map((item) => (
                    <div key={item.id} className="gastroai-panel flex flex-wrap items-center gap-2 rounded-xl bg-bone-100 px-3 py-2 text-xs">
                      <span className="flex-1 text-ink-700">{t('ga.shared_with')} {item.clinician_name} · {fmtDateTime(item.created_at, locale)}</span>
                      <button type="button" className="font-medium text-emergency underline" onClick={() => revokeSummary(item.id)}>{t('ga.revoke_share')}</button>
                    </div>
                  ))}
                  {shareOpen && (
                    <form className="gastroai-panel space-y-3 rounded-2xl border hairline bg-bone-100 p-4" onSubmit={shareSummary} data-testid="gastroai-share-form">
                      <p className="text-sm leading-relaxed text-ink-600">{t('ga.summary_editor_notice')}</p>
                      {shareableClinicians.length ? (
                        <Field label={t('ga.choose_clinician')}>{(id) => (
                          <Select id={id} value={shareClinicianId} onChange={(event) => setShareClinicianId(event.target.value)} required>
                            <option value="">—</option>
                            {shareableClinicians.map((clinician) => <option key={clinician.id} value={clinician.id}>{clinician.display_name}</option>)}
                          </Select>
                        )}</Field>
                      ) : (
                        <p className="text-sm text-ink-600">
                          {t('ga.no_authorized_clinician')} <a href="/care-team" className="font-medium text-cyan-700 underline">{t('nav.care_team')}</a>
                        </p>
                      )}
                      <Field label={t('ga.summary_label')}>{(id) => (
                        <Textarea id={id} rows={5} maxLength={2000} value={summaryDraft} onChange={(event) => setSummaryDraft(event.target.value)} required />
                      )}</Field>
                      {shareError !== null && <ErrorBox error={shareError} />}
                      <div className="flex flex-wrap justify-end gap-2">
                        <Button type="button" variant="ghost" onClick={() => setShareOpen(false)}>{t('c.cancel')}</Button>
                        <Button type="submit" loading={shareBusy} disabled={!shareableClinicians.length || !summaryDraft.trim()}>{t('ga.share_now')}</Button>
                      </div>
                    </form>
                  )}
                </section>
              )}

            <form onSubmit={submit} className="space-y-3 border-t hairline bg-white px-4 py-4 sm:px-6">
              <Checkbox checked={includeContext} onChange={setIncludeContext}>{t('ga.context_label')}</Checkbox>
              {includeContext && <p className="-mt-1 text-xs leading-relaxed text-ink-500">{t('ga.context_help')}</p>}
              <div className="flex items-end gap-2">
                <Textarea
                  rows={2}
                  maxLength={4000}
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  placeholder={t('ga.message_placeholder')}
                  aria-label={t('ga.message_placeholder')}
                  data-testid="gastroai-message-input"
                  required
                  className="min-h-12 flex-1"
                />
                <Button type="submit" disabled={!draft.trim() || sending || selected?.status === 'escalated'} loading={sending} icon={<Send className="size-4 rtl:rotate-180" aria-hidden />} aria-label={t('ga.send')} data-testid="gastroai-send">
                  <span className="hidden sm:inline">{t('ga.send')}</span>
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
