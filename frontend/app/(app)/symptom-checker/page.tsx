'use client';
import { useState } from 'react';
import { post } from '@/lib/api';
import { useT } from '@/lib/i18n';
import { useProfile, useSession } from '@/lib/store';
import { regionLabel } from '@/lib/regions';
import type { Consultation, TurnOut } from '@/lib/types';
import { BodyMap2D } from '@/components/body/BodyMap2D';
import { CompactInterview } from '@/components/consult/CompactInterview';
import { Button, Card, ErrorBox, Field, PageHeader, Select, Textarea } from '@/components/ui';

const COPY = {
  lead: ['A quick written check using the same structured interview and safety rules as the 3D consultation.', 'Une vérification écrite rapide, avec le même entretien structuré et les mêmes règles de sécurité que la consultation 3D.', 'فحص كتابي سريع بنفس المقابلة المنظمة وقواعد السلامة المستخدمة في الاستشارة ثلاثية الأبعاد.'],
  main: ['Main problem, in your words', 'Problème principal, avec vos mots', 'المشكلة الرئيسية بكلماتك'],
  since: ['Since when?', 'Depuis quand ?', 'منذ متى؟'],
  where: ['Where (optional)', 'Où (facultatif)', 'أين (اختياري)'],
  sev: ['How strong, 0–10', 'Intensité, 0–10', 'الشدة من 0 إلى 10'],
  go: ['Check my symptoms', 'Vérifier mes symptômes', 'افحص أعراضي'],
  // [value, label en, fr, ar, phrase en, fr, ar] — phrases are what the interview engine parses
  durations: [
    ['', '—', '—', '—', '', '', ''],
    ['d0', 'Started today', "Depuis aujourd'hui", 'منذ اليوم', 'since today', "depuis aujourd'hui", 'منذ اليوم'],
    ['d2', '1–2 days', '1 à 2 jours', 'يوم أو يومان', 'for 2 days', 'depuis 2 jours', 'منذ يومين'],
    ['w1', 'About a week', 'Environ une semaine', 'حوالي أسبوع', 'for 1 week', 'depuis 1 semaine', 'منذ أسبوع'],
    ['w3', 'Several weeks', 'Plusieurs semaines', 'عدة أسابيع', 'for 3 weeks', 'depuis 3 semaines', 'منذ 3 أسابيع'],
    ['m3', 'Months', 'Des mois', 'أشهر', 'for 3 months', 'depuis 3 mois', 'منذ 3 أشهر'],
  ],
};

export default function SymptomChecker() {
  const t = useT();
  const locale = useSession((s) => s.locale);
  const L = locale === 'en' ? 0 : locale === 'fr' ? 1 : 2;
  const profile = useProfile();
  const [complaint, setComplaint] = useState('');
  const [since, setSince] = useState('');
  const [sev, setSev] = useState(4);
  const [regions, setRegions] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  const [session, setSession] = useState<{ c: Consultation; first: TurnOut; sent: string } | null>(null);

  const start = async () => {
    if (!profile) return;
    setBusy(true); setErr(null);
    try {
      const c = await post<Consultation>('/consultations', { profile_id: profile.id, persona_id: 'nour', language: locale, mode: 'text' });
      const durWord = COPY.durations.find((d) => d[0] === since)?.[L + 4] ?? '';
      const text = [complaint.trim(), durWord, `${sev}/10`].filter(Boolean).join(', ');
      const first = await post<TurnOut>(`/consultations/${c.id}/turn`, { text, input_mode: 'questionnaire', regions });
      setSession({ c, first, sent: text + (regions.length ? ` [${regions.join(', ')}]` : '') });
    } catch (e) { setErr(e); } finally { setBusy(false); }
  };

  return (
    <div className="max-w-4xl">
      <PageHeader eyebrow={profile?.display_name} title={t('nav.symptom')} lead={COPY.lead[L]} />
      {session ? <CompactInterview consult={session.c} initial={session.first} sent={session.sent} /> : (
        <Card className="p-6 grid md:grid-cols-[1fr_auto] gap-8">
          <div className="flex flex-col gap-5">
            <Field label={COPY.main[L]}>{(id) => <Textarea id={id} value={complaint} onChange={(e) => setComplaint(e.target.value)} maxLength={500} dir="auto" data-testid="sc-complaint" />}</Field>
            <Field label={COPY.since[L]}>{(id) => (
              <Select id={id} value={since} onChange={(e) => setSince(e.target.value)} data-testid="sc-since">
                {COPY.durations.map((d) => <option key={d[0]} value={d[0]}>{d[L + 1]}</option>)}
              </Select>
            )}</Field>
            <Field label={`${COPY.sev[L]}: ${sev}`}>{(id) => <input id={id} type="range" min={0} max={10} value={sev} onChange={(e) => setSev(+e.target.value)} className="accent-clay-500" />}</Field>
            {regions.length > 0 && <p className="text-[13px] text-ink-600">{regions.map((r) => regionLabel(r, locale)).join(' · ')}</p>}
            <ErrorBox error={err} />
            <Button size="lg" variant="clay" onClick={start} loading={busy} disabled={!complaint.trim() && !regions.length} data-testid="sc-start">{COPY.go[L]}</Button>
            <p className="text-[12.5px] text-ink-400">{t('c.not_doctor')}</p>
          </div>
          <div><div className="text-[13px] font-medium text-ink-700 mb-2">{COPY.where[L]}</div><BodyMap2D value={regions} onChange={setRegions} /></div>
        </Card>
      )}
    </div>
  );
}
