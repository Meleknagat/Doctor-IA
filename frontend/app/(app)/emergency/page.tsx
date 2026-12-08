'use client';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ExternalLink, Phone, ShieldAlert } from 'lucide-react';
import { post, qs } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT } from '@/lib/i18n';
import { useSession } from '@/lib/store';
import type { EmergencyNumber, Safety } from '@/lib/types';
import { Button, Card, CardHeader, ErrorBox, Select, Spinner, Textarea, TriageBadge } from '@/components/ui';
import { SafetyTakeover } from '@/components/consult/SafetyTakeover';

interface Resources { region: string; country: string; verified_on: string; source_url: string; notes?: string; numbers: EmergencyNumber[]; available_regions: string[] }
interface Rules { rules: { id: string; level: string; category: string; title: string }[]; protocol_version: string; clinically_reviewed: boolean }

export default function EmergencyPage() {
  const t = useT();
  const { me, locale } = useSession();
  const [region, setRegion] = useState<string>(me?.user.region ?? 'TN');
  useEffect(() => { if (me?.user.region) setRegion(me.user.region); }, [me?.user.region]);
  const res = useApi<Resources>(`/emergency/resources${qs({ region, lang: locale })}`);
  const rules = useApi<Rules>(`/safety/rules${qs({ lang: locale })}`);
  const [text, setText] = useState('');
  const [checking, setChecking] = useState(false);
  const [result, setResult] = useState<Safety | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const [takeover, setTakeover] = useState(false);

  const check = async () => {
    setChecking(true);
    setErr(null);
    try {
      const r = await post<{ assessment: Safety }>('/safety/check', { text, lang: locale, region });
      setResult(r.assessment);
      if (r.assessment.level === 'emergency') setTakeover(true);
    } catch (e) { setErr(e); } finally { setChecking(false); }
  };

  const emergencyRules = rules.data?.rules.filter((r) => r.level === 'emergency') ?? [];

  return (
    <div className="max-w-5xl">
      <div className="rounded-3xl bg-emergency text-white p-7 md:p-10 mb-8 shadow-lift">
        <div className="flex items-center gap-3 mb-4"><ShieldAlert className="size-6" /><span className="eyebrow text-white/80">{t('nav.emergency')}</span></div>
        <h1 className="font-display text-[2.2rem] md:text-[3rem] leading-[1.02] max-w-2xl">{t('e.title')}</h1>
        {res.loading ? <div className="mt-6 text-white/70">{t('c.loading')}</div> : res.data && (
          <div className="mt-8 grid sm:grid-cols-2 gap-3" data-testid="emergency-numbers">
            {res.data.numbers.map((n) => (
              <a key={n.number} href={`tel:${n.number}`} className={`flex items-center gap-4 rounded-2xl px-5 py-4 transition ${n.primary ? 'bg-white text-emergency sm:col-span-2' : 'bg-white/10 hover:bg-white/20'}`}>
                <Phone className={n.primary ? 'size-7' : 'size-5'} />
                <span className={`font-display tabular ${n.primary ? 'text-5xl' : 'text-3xl'}`}>{n.number}</span>
                <span className="text-[14px] leading-tight">{n.label}</span>
              </a>
            ))}
          </div>
        )}
        <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-[13px] text-white/80">
          <label className="flex items-center gap-2">{t('e.region')}
            <select value={region} onChange={(e) => setRegion(e.target.value)} className="h-8 rounded-full bg-white/15 px-3 text-white border-0" data-testid="emergency-region">
              {(res.data?.available_regions ?? ['TN', 'FR', 'DEFAULT']).map((r) => <option key={r} value={r} className="text-ink-900">{r === 'DEFAULT' ? 'Other / Autre (112)' : r}</option>)}
            </select>
          </label>
          {res.data && <span>{res.data.country} · {t('e.verified')} {res.data.verified_on}</span>}
          {res.data && <a href={res.data.source_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 underline">{t('c.source')} <ExternalLink className="size-3" /></a>}
        </div>
        {res.data?.notes && <p className="mt-3 text-[13px] text-white/75 max-w-2xl">{res.data.notes}</p>}
      </div>

      <div className="grid lg:grid-cols-[1.1fr_1fr] gap-6">
        <Card>
          <CardHeader eyebrow={`protocol ${rules.data?.protocol_version ?? ''}`} title={t('e.signs')} />
          <div className="px-5 pb-5">
            {rules.loading ? <Spinner /> : (
              <ul className="flex flex-col gap-2">
                {emergencyRules.map((r) => (
                  <li key={r.id} className="flex items-start gap-3 text-[14.5px] text-ink-800 border-b hairline pb-2">
                    <span className="mt-2 size-1.5 rounded-full bg-emergency shrink-0" />{r.title}
                  </li>
                ))}
              </ul>
            )}
            {rules.data && !rules.data.clinically_reviewed && <p className="text-[12px] text-ink-400 mt-3">Draft rule set — pending clinical validation.</p>}
          </div>
        </Card>

        <Card>
          <CardHeader title={t('e.check')} />
          <div className="px-5 pb-5 flex flex-col gap-3">
            <p className="text-[13.5px] text-ink-500">{t('e.check.d')}</p>
            {me ? (
              <>
                <Textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} dir="auto" aria-label={t('e.check')} data-testid="safety-check-input" />
                <Button onClick={check} loading={checking} disabled={!text.trim()} data-testid="safety-check-submit">{t('e.check')}</Button>
                <ErrorBox error={err} />
                {result && (
                  <div className="rounded-xl border hairline p-4 bg-white/50" data-testid="safety-check-result">
                    <TriageBadge level={result.level} />
                    <p className="mt-2 text-[14.5px] text-ink-900">{result.headline}</p>
                    {result.triggered.length > 0 && <p className="mt-1 text-[12.5px] text-ink-400">{result.triggered.map((r) => r.title).join(' · ')}</p>}
                  </div>
                )}
              </>
            ) : <Link href="/auth?next=/emergency" className="text-clay-600 underline text-[14px]">{t('l.signin')}</Link>}
          </div>
        </Card>
      </div>
      {takeover && result && <SafetyTakeover safety={result} onAcknowledge={() => setTakeover(false)} />}
    </div>
  );
}
