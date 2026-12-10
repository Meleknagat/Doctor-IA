'use client';
import Link from 'next/link';
import { Suspense, useRef, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { ArrowLeft, FileText, FlaskConical, TrendingDown, TrendingUp, Trash2, Upload } from 'lucide-react';
import { ApiError, api, del, download, qs } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT, type TKey } from '@/lib/i18n';
import { useProfile, useSession } from '@/lib/store';
import { labLabel } from '@/lib/labs';
import { fmtBytes, fmtDateTime, fmtRange, isOut } from '@/lib/format';
import type { Doc, LabSeries } from '@/lib/types';
import { Badge, Button, Card, CardHeader, ConfirmButton, Empty, ErrorBox, PageHeader, Spinner, cx } from '@/components/ui';

function Spark({ s }: { s: LabSeries }) {
  const pts = s.points;
  if (pts.length < 2) return null;
  const vals = pts.map((p) => p.value);
  const lo = Math.min(...vals, s.latest.ref_low ?? Infinity), hi = Math.max(...vals, s.latest.ref_high ?? -Infinity);
  const pad = (hi - lo) * 0.15 || 1;
  const y = (v: number) => 36 - ((v - (lo - pad)) / (hi - lo + pad * 2)) * 32;
  const x = (i: number) => 4 + (i / (pts.length - 1)) * 112;
  return (
    <svg viewBox="0 0 120 40" className="w-28 h-10" aria-hidden>
      {s.latest.ref_low != null && s.latest.ref_high != null && <rect x="0" width="120" y={y(s.latest.ref_high)} height={Math.max(1, y(s.latest.ref_low) - y(s.latest.ref_high))} fill="#4f7a5f" opacity="0.12" />}
      <polyline points={pts.map((p, i) => `${x(i)},${y(p.value)}`).join(' ')} fill="none" stroke="#0b1b2b" strokeWidth="1.4" />
      {pts.map((p, i) => <circle key={i} cx={x(i)} cy={y(p.value)} r="2.2" fill={p.flag === 'high' || p.flag === 'low' ? '#b4501f' : '#0b1b2b'} />)}
    </svg>
  );
}

function DocsInner() {
  const id = useSearchParams().get('id');
  return id ? <DocDetail id={id} /> : <DocList />;
}

function DocList() {
  const t = useT();
  const locale = useSession((s) => s.locale);
  const profile = useProfile();
  const docs = useApi<Doc[]>(profile ? `/documents${qs({ profile_id: profile.id })}` : null);
  const labs = useApi<LabSeries[]>(profile ? `/labs${qs({ profile_id: profile.id })}` : null);
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [last, setLast] = useState<Doc | null>(null);

  const upload = async (f: File) => {
    if (!profile) return;
    setBusy(true); setErr(null);
    const fd = new FormData();
    fd.append('profile_id', profile.id);
    fd.append('file', f);
    try {
      const d = await api<Doc>('/documents', { form: fd });
      setLast(d);
      docs.reload(); labs.reload();
    } catch (e) {
      const c = (e as ApiError).code;
      setErr(c === 'unsupported_type' ? 'PDF, JPEG, PNG' : c === 'file_too_large' ? '> max size' : c);
    } finally { setBusy(false); if (input.current) input.current.value = ''; }
  };

  return (
    <>
      <PageHeader eyebrow={profile?.display_name} title={t('doc.title')} lead={t('doc.drop')}
        actions={<>
          <input ref={input} type="file" accept="application/pdf,image/png,image/jpeg" className="hidden" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} data-testid="doc-input" />
          <Button icon={<Upload className="size-4" />} loading={busy} onClick={() => input.current?.click()} data-testid="doc-upload">{t('doc.upload')}</Button>
        </>} />
      {err && <div className="mb-4"><ErrorBox error={{ code: err }} /></div>}
      {last && (
        <div className="mb-6 rounded-2xl border hairline bg-bone-50 p-4 text-[14px] flex flex-wrap items-center gap-3" role="status">
          <FileText className="size-4 text-ink-400" /> <span className="flex-1">{last.filename} · <Badge tone={last.status === 'processed' ? 'ok' : 'warn'}>{last.status}</Badge> · {last.labs?.length ?? 0} {t('doc.extracted').toLowerCase()}</span>
          <Link href={`/medical-documents?id=${last.id}`} className="text-clay-600 underline">{t('c.open')}</Link>
        </div>
      )}
      <div className="grid lg:grid-cols-[1.25fr_1fr] gap-6 items-start">
        <Card>
          <CardHeader title={t('doc.trends')} eyebrow={t('doc.verify')} />
          {labs.loading ? <Spinner /> : !labs.data?.length ? <Empty scene="labs">{t('c.none')}</Empty> : (
            <table className="w-full text-[14px]" data-testid="lab-table">
              <tbody>
                {labs.data.map((s) => {
                  const out = s.latest.flag === 'high' || s.latest.flag === 'low';
                  return (
                    <tr key={s.code} className="border-t hairline">
                      <td className="ps-5 py-3"><div className="text-ink-900">{labLabel(s.code, s.label, locale)}</div><div className="text-[11.5px] text-ink-400">{t('doc.range')} {fmtRange(s.latest.ref_low, s.latest.ref_high)} {s.unit}</div></td>
                      <td className="py-3 text-end tabular"><span className={cx('font-medium', out ? 'text-urgent' : 'text-ink-900')}>{s.latest.value}</span> <span className="text-ink-400 text-[12px]">{s.unit}</span>
                        {s.change && !s.change.unit_mismatch && <div className="text-[11.5px] text-ink-400 inline-flex items-center gap-1 ms-2">{s.change.delta > 0 ? <TrendingUp className="size-3" /> : <TrendingDown className="size-3" />}{s.change.pct != null ? `${s.change.pct}%` : s.change.delta}</div>}
                      </td>
                      <td className="pe-5 py-3 ps-3 w-32"><Spark s={s} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </Card>
        <Card>
          <CardHeader title={t('nav.documents')} />
          {docs.loading ? <Spinner /> : !docs.data?.length ? <Empty scene="documents">{t('c.none')}</Empty> : (
            <ul className="divide-y divide-ink-900/8" data-testid="doc-list">
              {docs.data.map((d) => (
                <li key={d.id}>
                  <Link href={`/medical-documents?id=${d.id}`} className="flex items-center gap-3 px-5 py-3 hover:bg-bone-200/40">
                    <FileText className="size-4 text-ink-400 shrink-0" />
                    <div className="min-w-0 flex-1"><div className="text-[14px] text-ink-900 truncate">{d.filename}</div><div className="text-[12px] text-ink-400">{fmtDateTime(d.created_at, locale)} · {fmtBytes(d.size)}</div></div>
                    <Badge tone={d.status === 'processed' ? 'ok' : d.status === 'ocr_required' ? 'warn' : 'neutral'}>{d.doc_type ?? d.status}</Badge>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}

function DocDetail({ id }: { id: string }) {
  const t = useT();
  const router = useRouter();
  const locale = useSession((s) => s.locale);
  const d = useApi<Doc>(`/documents/${id}`);
  if (d.loading) return <Spinner />;
  if (!d.data) return <ErrorBox error={d.error} />;
  const doc = d.data;
  return (
    <div className="max-w-5xl">
      <Link href="/medical-documents" className="inline-flex items-center gap-1.5 text-[13px] text-ink-500 hover:text-ink-900 mb-4"><ArrowLeft className="size-4 rtl:rotate-180" /> {t('nav.documents')}</Link>
      <PageHeader eyebrow={fmtDateTime(doc.created_at, locale)} title={doc.filename}
        lead={<span className="inline-flex flex-wrap gap-2 items-center"><Badge tone={doc.status === 'processed' ? 'ok' : 'warn'}>{doc.status}</Badge>{doc.page_count && <span className="text-[13px]">{doc.page_count} p.</span>}{doc.collected_on && <span className="text-[13px]">· {doc.collected_on}</span>}<span className="font-mono text-[11px] text-ink-400 break-all">sha256 {doc.sha256.slice(0, 16)}…</span></span>}
        actions={<>
          <Button variant="secondary" onClick={() => download(`/documents/${doc.id}/file`, doc.filename)} data-testid="doc-download">{t('c.download')}</Button>
          <ConfirmButton icon={<Trash2 className="size-4" />} className="text-emergency" onConfirm={async () => { await del(`/documents/${doc.id}`); router.replace('/medical-documents'); }} testId="doc-delete">{t('c.delete')}</ConfirmButton>
        </>} />
      {doc.status === 'ocr_required' && <p className="mb-6 rounded-xl bg-soon-bg text-soon px-4 py-3 text-[14px]">{t('doc.ocr')}</p>}
      <Card>
        <CardHeader title={t('doc.extracted')} eyebrow={t('doc.verify')} />
        {!doc.labs?.length ? <Empty scene="labs">{t('c.none')}</Empty> : (
          <div className="overflow-x-auto">
            <table className="w-full text-[13.5px]">
              <thead><tr className="text-start text-ink-400 text-[12px]"><th className="ps-5 py-2 text-start font-normal">{t('doc.analyte')}</th><th className="text-end font-normal">{t('doc.value')}</th><th className="text-start ps-4 font-normal">{t('doc.range')}</th><th className="text-start font-normal">{t('doc.flag')}</th><th className="text-start pe-5 font-normal">{t('doc.source')}</th></tr></thead>
              <tbody>
                {doc.labs.map((l) => (
                  <tr key={l.id} className="border-t hairline align-top">
                    <td className="ps-5 py-2.5 text-ink-900">{labLabel(l.code, l.label, locale)}</td>
                    <td className={cx('py-2.5 text-end tabular font-medium', l.flag === 'high' || l.flag === 'low' ? 'text-urgent' : 'text-ink-900')}>{l.value} <span className="text-ink-400 font-normal">{l.unit}</span></td>
                    <td className="ps-4 py-2.5 text-ink-500 tabular">{fmtRange(l.ref_low, l.ref_high)}</td>
                    <td className="py-2.5">{l.flag && <Badge tone={isOut(l.flag) ? 'warn' : 'ok'}>{t(`doc.flag.${l.flag}` as TKey)}</Badge>}</td>
                    <td className="pe-5 py-2.5 font-mono text-[11.5px] text-ink-400">p{l.page}:{l.line} · {l.raw}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {doc.text_preview && (
        <details className="mt-6"><summary className="cursor-pointer eyebrow text-ink-400">{t('doc.text')}</summary><pre className="mt-3 whitespace-pre-wrap text-[12px] font-mono text-ink-600 bg-bone-50 border hairline rounded-xl p-4 max-h-96 overflow-auto">{doc.text_preview}</pre></details>
      )}
    </div>
  );
}

export default function DocumentsPage() {
  return <Suspense fallback={<Spinner />}><DocsInner /></Suspense>;
}
