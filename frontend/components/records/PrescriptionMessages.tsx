'use client';

import { FormEvent, useState } from 'react';
import { post } from '@/lib/api';
import { fmtDateTime } from '@/lib/format';
import { useApi } from '@/lib/hooks';
import { useT } from '@/lib/i18n';
import { useSession } from '@/lib/store';
import { Button, ErrorBox, Spinner } from '@/components/ui';

interface OrderMessage {
  id: string;
  sender_user_id: string;
  content: string;
  created_at: string;
  read_at: string | null;
}

export function PrescriptionMessages({ prescriptionId }: { prescriptionId: string }) {
  const t = useT();
  const { me, locale } = useSession();
  const messages = useApi<OrderMessage[]>(`/prescriptions/${prescriptionId}/messages`);
  const [content, setContent] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const send = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!content.trim()) return;
    setSending(true);
    setError(null);
    try {
      await post(`/prescriptions/${prescriptionId}/messages`, { content });
      setContent('');
      await messages.reload();
    } catch (sendError) {
      setError(sendError);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="mt-4 border-t border-ink-900/10 pt-4">
      <h4 className="text-sm font-medium text-ink-900">{t('rx.message')}</h4>
      {messages.error ? <div className="mt-2"><ErrorBox error={messages.error} onRetry={messages.reload} /></div> : messages.loading ? <Spinner /> : (
        <ul className="mt-2 max-h-40 space-y-2 overflow-auto text-sm">
          {(messages.data ?? []).map((message) => (
            <li key={message.id} className={`max-w-[90%] rounded-xl px-3 py-2 ${message.sender_user_id === me?.user.id ? 'ms-auto bg-brand-700 text-white' : 'bg-white text-ink-800'}`}>
              <p className="whitespace-pre-wrap">{message.content}</p>
              <time className="mt-1 block text-[10px] opacity-70">{fmtDateTime(message.created_at, locale)}</time>
            </li>
          ))}
        </ul>
      )}
      {error !== null && <div className="mt-2"><ErrorBox error={error} /></div>}
      <form className="mt-3 flex flex-col gap-2 sm:flex-row" onSubmit={send}>
        <input required maxLength={4000} value={content} onChange={(event) => setContent(event.target.value)} aria-label={t('rx.message')} className="h-10 min-w-0 flex-1 rounded-xl border hairline bg-white px-3 text-sm text-ink-900" />
        <Button size="sm" loading={sending} disabled={sending || !content.trim()}>{t('rx.send')}</Button>
      </form>
    </div>
  );
}
