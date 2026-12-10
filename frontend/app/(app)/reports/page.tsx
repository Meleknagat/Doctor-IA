'use client';
import Link from 'next/link';
import { Suspense, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { ArrowLeft, Download, FileStack, Printer, Share2, Trash2 } from 'lucide-react';
import { del, download, post, qs } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT } from '@/lib/i18n';
import { useProfile, useSession } from '@/lib/store';
import { fmtDateTime } from '@/lib/format';
import type { Report } from '@/lib/types';
import { AssessmentView } from '@/components/consult/AssessmentView';
import { Badge, Button, Card, ConfirmButton, CardHeader, Empty, ErrorBox, Field, Modal, PageHeader, Select, Spinner, Textarea, TriageBadge } from '@/components/ui';

const STATUS_TONE: Record<string, 'neutral' | 'clay' | 'ok' | 'warn' | 'bad'> = { draft: 'neutral', shared: 'clay', approved: 'ok', changes_requested: 'warn', rejected: 'bad' };

function ReportsInner() {
  const params = useSearchParams();
  const id = params.get('id');
  return id ? <ReportDetail id={id} /> : <ReportList />;
}

function ReportList() {
  const t = useT();
  const locale = useSession((s) => s.locale);
  const profile = useProfile();
  const list = useApi<Report[]>(profile ? `/reports${qs({ profile_id: profile.id })}` : null);
  return (
    <>
      <PageHeader eyebrow={profile?.display_name} title={t('r.title')} />
      <Card>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : list.loading ? <Spinner /> : !list.data?.length ? (
          <Empty scene="reports" action={<Link href="/consultation"><Button>{t('l.cta')}</Button></Link>}>{t('r.none')}</Empty>
        ) : (
          <ul className="divide-y divide-ink-900/8" data-testid="report-list">
            {list.data.map((r) => (
              <li key={r.id}>
                <Link href={`/reports?id=${r.id}`} className="flex flex-wrap items-center gap-3 px-5 py-4 hover:bg-bone-200/40">
                  <div className="flex-1 min-w-48">
                    <div className="text-[15px] text-ink-900">{r.title}</div>
                    <div className="text-[12.5px] text-ink-400">{fmtDateTime(r.created_at, locale)} · {r.shares.filter((s) => !s.revoked_at).length} share(s)</div>
                  </div>
                  <TriageBadge level={r.triage_level} />
                  <Badge tone={STATUS_TONE[r.status]}>{r.status_label[locale] ?? r.status}</Badge>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}

function ReportDetail({ id }: { id: string }) {
  const t = useT();
  const router = useRouter();
  const locale = useSession((s) => s.locale);
  const r = useApi<Report>(`/reports/${id}`);
  const clinicians = useApi<{ id: string; display_name: string; email: string }[]>('/clinicians');
  const [shareOpen, setShareOpen] = useState(false);
  const [clinician, setClinician] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<unknown>(null);

  if (r.loading) return <Spinner />;
  if (r.error || !r.data) return <ErrorBox error={r.error} onRetry={r.reload} />;
  const rep = r.data;
  const a = rep.content?.assessment;
  const activeShares = rep.shares.filter((s) => !s.revoked_at);

  const share = async () => {
    setBusy(true); setErr(null);
    try { await post(`/reports/${rep.id}/share`, { clinician_id: clinician, message: message || null }); setShareOpen(false); setMessage(''); r.reload(); }
    catch (e) { setErr(e); } finally { setBusy(false); }
  };
  const revoke = async (gid: string) => { await post(`/reports/${rep.id}/shares/${gid}/revoke`); r.reload(); };
  const remove = async () => {
    await del(`/reports/${rep.id}`);
    router.replace('/reports');
  };

  return (
    <div className="max-w-4xl">
      <Link href="/reports" className="no-print inline-flex items-center gap-1.5 text-[13px] text-ink-500 hover:text-ink-900 mb-4"><ArrowLeft className="size-4 rtl:rotate-180" /> {t('r.title')}</Link>
      <PageHeader eyebrow={fmtDateTime(rep.created_at, locale)} title={rep.title}
        lead={<span className="inline-flex flex-wrap items-center gap-2"><Badge tone={STATUS_TONE[rep.status]}>{rep.status_label[locale] ?? rep.status}</Badge>{rep.status === 'draft' && <span className="text-[13px] text-ink-400">{t('r.draft_note')}</span>}</span>}
        actions={<div className="no-print flex flex-wrap gap-2">
          <Button variant="secondary" icon={<Download className="size-4" />} onClick={() => download(`/reports/${rep.id}/pdf`, 'medverse-report.pdf')} data-testid="report-pdf">{t('r.pdf')}</Button>
          <Button variant="secondary" icon={<Printer className="size-4" />} onClick={() => window.print()}>{t('c.print')}</Button>
          <Button icon={<Share2 className="size-4" />} onClick={() => setShareOpen(true)} data-testid="report-share">{t('r.share')}</Button>
        </div>} />

      <div className="grid lg:grid-cols-[1fr_300px] gap-6 items-start">
        <Card className="p-6">{a ? <AssessmentView a={a} /> : <p className="text-ink-400">—</p>}
          {rep.content?.transcript_excerpt && rep.content.transcript_excerpt.length > 0 && (
            <details className="mt-6 border-t hairline pt-4">
              <summary className="cursor-pointer eyebrow text-ink-400">{t('r.transcript')}</summary>
              <ol className="mt-3 flex flex-col gap-2 text-[13.5px]" dir="auto">
                {rep.content.transcript_excerpt.map((m, i) => <li key={i} className={m.role === 'patient' ? 'text-ink-900' : 'text-ink-500'}><span className="font-mono text-[11px] text-ink-400 me-2">{m.role}</span>{m.text}</li>)}
              </ol>
            </details>
          )}
        </Card>

        <div className="flex flex-col gap-4 no-print">
          <Card>
            <CardHeader title={t('r.shares')} />
            <ul className="px-5 pb-4 flex flex-col gap-2">
              {rep.shares.length === 0 && <li className="text-[13px] text-ink-400">—</li>}
              {rep.shares.map((s) => (
                <li key={s.id} className="flex items-center gap-2 text-[13.5px]">
                  <span className={s.revoked_at ? 'line-through text-ink-400 flex-1' : 'flex-1 text-ink-900'}>{s.grantee}</span>
                  {!s.revoked_at && <Button size="sm" variant="ghost" onClick={() => revoke(s.id)} data-testid="revoke-share">{t('r.revoke')}</Button>}
                </li>
              ))}
            </ul>
          </Card>
          <Card>
            <CardHeader title={t('r.reviews')} />
            <ul className="px-5 pb-4 flex flex-col gap-3">
              {rep.reviews.length === 0 && <li className="text-[13px] text-ink-400">—</li>}
              {rep.reviews.map((rv) => (
                <li key={rv.id} className="text-[13.5px]">
                  <div className="flex items-center gap-2"><Badge tone={rv.decision === 'approve' ? 'ok' : rv.decision === 'reject' ? 'bad' : 'warn'}>{rv.decision}</Badge><span className="text-ink-600">{rv.reviewer}</span></div>
                  {rv.comments && <p className="text-ink-700 mt-1">{rv.comments}</p>}
                  <p className="text-[11.5px] text-ink-400">{fmtDateTime(rv.at, locale)}</p>
                </li>
              ))}
            </ul>
          </Card>
          <div className="text-[11px] text-ink-400 font-mono break-all px-1">{t('r.integrity')}: {rep.integrity_hash}</div>
          <ConfirmButton className="text-emergency self-start" icon={<Trash2 className="size-4" />} onConfirm={remove} testId="report-delete">{t('c.delete')}</ConfirmButton>
        </div>
      </div>

      <Modal open={shareOpen} onClose={() => setShareOpen(false)} title={t('r.share')}>
        <div className="flex flex-col gap-4">
          {activeShares.length > 0 && <p className="text-[13px] text-ink-500">{activeShares.map((s) => s.grantee).join(', ')}</p>}
          <p className="text-sm text-ink-500">{t('r.clinician_directory')}</p>
          {clinicians.loading ? <Spinner /> : clinicians.error ? <ErrorBox error={clinicians.error} onRetry={clinicians.reload} /> :
            !clinicians.data?.length ? (
              <p className="rounded-xl bg-bone-200/50 px-4 py-3 text-sm text-ink-600">
                {t('r.no_clinicians')} <Link className="text-cyan-700 underline" href="/care-team">{t('p.open_care_team')}</Link>
              </p>
            ) : (
              <Field label={t('ap.with')}>{(fid) => (
                <Select id={fid} value={clinician} onChange={(e) => setClinician(e.target.value)} data-testid="share-clinician">
                  <option value="">—</option>
                  {clinicians.data?.map((c) => <option key={c.id} value={c.id}>{c.display_name} · {c.email}</option>)}
                </Select>
              )}</Field>
            )}
          <Field label={t('r.message')} hint={t('c.optional')}>{(fid) => <Textarea id={fid} value={message} onChange={(e) => setMessage(e.target.value)} maxLength={500} />}</Field>
          <ErrorBox error={err} />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setShareOpen(false)}>{t('c.cancel')}</Button>
            <Button onClick={share} loading={busy} disabled={!clinician || !clinicians.data?.length} data-testid="share-confirm">{t('r.share')}</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

export default function ReportsPage() {
  return <Suspense fallback={<Spinner />}><ReportsInner /></Suspense>;
}
