'use client';
import { Suspense, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Download } from 'lucide-react';
import { ApiError, download, post } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT } from '@/lib/i18n';
import { useSession } from '@/lib/store';
import { fmtDateTime } from '@/lib/format';
import type { Report } from '@/lib/types';
import { AssessmentView } from '@/components/consult/AssessmentView';
import { Badge, Button, Card, CardHeader, Empty, ErrorBox, PageHeader, Spinner, Tabs, Textarea, TriageBadge, cx } from '@/components/ui';

function ReviewInner() {
  const t = useT();
  const router = useRouter();
  const { me, locale } = useSession();
  const selected = useSearchParams().get('report');
  const [filter, setFilter] = useState<'pending' | 'all'>('pending');
  const queue = useApi<Report[]>(me?.user.role === 'clinician' ? '/review/queue' : null);
  if (me && me.user.role !== 'clinician') return <ErrorBox error={{ code: 'forbidden: clinician role required' }} />;
  const items = (queue.data ?? []).filter((r) => filter === 'all' || r.status === 'shared');
  return (
    <>
      <PageHeader title={t('nav.review')} lead={t('p.only_shared')} />
      <div className="grid lg:grid-cols-[340px_1fr] gap-6 items-start">
        <Card className="lg:sticky lg:top-24">
          <div className="p-3 border-b hairline"><Tabs value={filter} onChange={setFilter} items={[{ id: 'pending', label: t('p.pending') }, { id: 'all', label: t('c.filter_all') }]} /></div>
          {queue.loading ? <Spinner /> : !items.length ? <Empty scene="reports">{t('c.none')}</Empty> : (
            <ul className="divide-y divide-ink-900/8 max-h-[70vh] overflow-y-auto scroll-thin" data-testid="review-queue">
              {items.map((r) => (
                <li key={r.id}>
                  <button onClick={() => router.replace(`/clinical-review?report=${r.id}`)} className={cx('w-full text-start px-4 py-3 hover:bg-bone-200/40', selected === r.id && 'bg-bone-200/70')}>
                    <div className="flex items-center gap-2"><span className="text-[14px] text-ink-900 flex-1 truncate">{r.title}</span><TriageBadge level={r.triage_level} /></div>
                    <div className="text-[12px] text-ink-400 mt-0.5">{r.patient?.display_name} · {r.shared_at && fmtDateTime(r.shared_at, locale)} · {r.status}</div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>
        {selected ? <ReviewPanel id={selected} key={selected} onDone={queue.reload} /> : <Card><Empty scene="reports">{t('p.select')}</Empty></Card>}
      </div>
    </>
  );
}

interface Hist { at: string; action: string; actor: string; role: string; meta: Record<string, unknown> | null }

function ReviewPanel({ id, onDone }: { id: string; onDone: () => void }) {
  const t = useT();
  const locale = useSession((s) => s.locale);
  const r = useApi<Report>(`/reports/${id}`);
  const hist = useApi<Hist[]>(`/review/${id}/history`);
  const [comments, setComments] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  if (r.loading) return <Spinner />;
  if (!r.data) return <ErrorBox error={r.error} />;
  const rep = r.data;
  const decide = async (decision: 'approve' | 'reject' | 'request_changes') => {
    if (decision !== 'approve' && !comments.trim()) { setErr(t('p.comments_req')); return; }
    setBusy(decision); setErr(null);
    try { await post(`/review/${id}`, { decision, comments: comments || null }); setComments(''); r.reload(); hist.reload(); onDone(); }
    catch (e) { setErr((e as ApiError).code); } finally { setBusy(null); }
  };
  return (
    <div className="flex flex-col gap-6">
      <Card className="p-6">
        <div className="flex flex-wrap items-center gap-3 mb-5">
          <h2 className="font-display text-2xl text-ink-900 flex-1">{rep.title}</h2>
          <Badge tone="clay">{rep.status_label[locale] ?? rep.status}</Badge>
          <Button size="sm" variant="secondary" icon={<Download className="size-3.5" />} onClick={() => download(`/reports/${rep.id}/pdf`, 'report.pdf')}>PDF</Button>
        </div>
        {rep.content?.assessment && <AssessmentView a={rep.content.assessment} />}
        {rep.content?.transcript_excerpt && (
          <details className="mt-6 border-t hairline pt-4"><summary className="cursor-pointer eyebrow text-ink-400">{t('r.transcript')}</summary>
            <ol className="mt-3 flex flex-col gap-2 text-[13.5px]" dir="auto">{rep.content.transcript_excerpt.map((m, i) => <li key={i} className={m.role === 'patient' ? 'text-ink-900' : 'text-ink-500'}><span className="font-mono text-[11px] text-ink-400 me-2">{m.role}</span>{m.text}</li>)}</ol>
          </details>
        )}
        <p className="font-mono text-[11px] text-ink-400 mt-4 break-all">{t('r.integrity')}: {rep.integrity_hash}</p>
      </Card>
      <Card className="p-5">
        <h3 className="font-display text-xl mb-3">{t('p.comments')}</h3>
        <Textarea value={comments} onChange={(e) => setComments(e.target.value)} maxLength={2000} dir="auto" data-testid="review-comments" />
        {err && <p className="text-[13px] text-emergency mt-2" role="alert">{err}</p>}
        <div className="flex flex-wrap gap-2 mt-4">
          <Button onClick={() => decide('approve')} loading={busy === 'approve'} data-testid="review-approve">{t('p.approve')}</Button>
          <Button variant="secondary" onClick={() => decide('request_changes')} loading={busy === 'request_changes'} data-testid="review-changes">{t('p.changes')}</Button>
          <Button variant="ghost" className="text-emergency" onClick={() => decide('reject')} loading={busy === 'reject'} data-testid="review-reject">{t('p.reject')}</Button>
        </div>
        {rep.reviews.length > 0 && (
          <ul className="mt-5 border-t hairline pt-4 flex flex-col gap-2 text-[13.5px]">
            {rep.reviews.map((rv) => <li key={rv.id}><Badge tone={rv.decision === 'approve' ? 'ok' : rv.decision === 'reject' ? 'bad' : 'warn'}>{rv.decision}</Badge> <span className="text-ink-600">{rv.reviewer} · {fmtDateTime(rv.at, locale)}</span>{rv.comments && <p className="text-ink-800 mt-0.5">{rv.comments}</p>}</li>)}
          </ul>
        )}
      </Card>
      <Card>
        <CardHeader title={t('p.history')} />
        <ol className="px-5 pb-5 flex flex-col gap-1.5 font-mono text-[12px] text-ink-600" data-testid="review-history">
          {hist.data?.map((h, i) => <li key={i}>{h.at.slice(0, 19).replace('T', ' ')} · {h.action} · {h.actor} ({h.role})</li>)}
        </ol>
      </Card>
    </div>
  );
}

export default function ClinicalReviewPage() {
  return <Suspense fallback={<Spinner />}><ReviewInner /></Suspense>;
}
