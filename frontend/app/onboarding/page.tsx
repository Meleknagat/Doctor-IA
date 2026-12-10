'use client';
import { Suspense, useEffect, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Lock, MessageCircleHeart, Mic } from 'lucide-react';
import { post } from '@/lib/api';
import { useT } from '@/lib/i18n';
import { useSession } from '@/lib/store';
import { refreshMe } from '@/components/shell/Providers';
import { Logo } from '@/components/shell/Logo';
import { WorkspaceBackdrop } from '@/components/shell/WorkspaceBackdrop';
import { Button, Checkbox, Spinner, cx } from '@/components/ui';

function Onboarding() {
  const t = useT();
  const router = useRouter();
  const params = useSearchParams();
  const { me, loaded } = useSession();
  const [step, setStep] = useState(0);
  const [core, setCore] = useState(false);
  // optional consents are opt-in: never pre-ticked (GDPR art. 7, recital 32)
  const [voice, setVoice] = useState(false);
  const [browserStt, setBrowserStt] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => { if (loaded && !me) router.replace('/auth'); }, [loaded, me, router]);
  if (!me) return <div className="min-h-dvh grid place-items-center"><Spinner /></div>;

  const finish = async () => {
    setBusy(true);
    try {
      await post('/me/consents', { scope: 'core', granted: core });
      await post('/me/consents', { scope: 'voice', granted: voice });
      await post('/me/consents', { scope: 'browser_stt', granted: browserStt });
      await post('/me/consents', { scope: 'sharing', granted: sharing });
      await refreshMe();
      const next = params.get('next');
      router.replace(next && next.startsWith('/') && !next.startsWith('//') ? next : '/dashboard');
    } finally {
      setBusy(false);
    }
  };

  const steps = [
    { icon: MessageCircleHeart, title: t('o.s1') },
    { icon: Lock, title: t('o.s2') },
    { icon: Mic, title: t('o.s3') },
  ];

  return (
    <div className="relative isolate flex min-h-dvh flex-col overflow-hidden">
      <WorkspaceBackdrop scene="patient" className="opacity-60" />
      <header className="relative z-10 flex h-20 items-center px-6 md:px-10"><Logo /></header>
      <main className="relative z-10 grid flex-1 place-items-center px-6 pb-16">
        <div className="w-full max-w-xl animate-rise">
          <div className="eyebrow text-clay-600 mb-3">{me.user.display_name}</div>
          <h1 className="font-display text-[2.6rem] leading-tight text-ink-900 mb-8">{t('o.title')}</h1>
          <ol className="flex gap-2 mb-8" aria-label="Steps">
            {steps.map((s, i) => (
              <li key={i} className={cx('flex-1 h-1 rounded-full', i <= step ? 'bg-clay-500' : 'bg-ink-900/10')} aria-current={i === step ? 'step' : undefined}><span className="sr-only">{s.title}</span></li>
            ))}
          </ol>
          <section className="rounded-2xl bg-bone-50 border hairline shadow-soft p-6 md:p-8 min-h-[260px]">
            <div className="flex items-center gap-3 mb-5">
              {(() => { const I = steps[step].icon; return <I className="size-5 text-clay-500" strokeWidth={1.6} />; })()}
              <h2 className="font-display text-2xl">{steps[step].title}</h2>
            </div>
            {step === 0 && (
              <div className="flex flex-col gap-5">
                <p className="text-[15px] leading-relaxed text-ink-600">{t('l.limits.d')}</p>
                <Checkbox checked={core} onChange={setCore} id="consent-core">{t('o.core')}</Checkbox>
              </div>
            )}
            {step === 1 && <p className="text-[15px] leading-relaxed text-ink-600">{t('o.data')}</p>}
            {step === 2 && (
              <div className="flex flex-col gap-4">
                <Checkbox checked={voice} onChange={setVoice} id="consent-voice">{t('o.voice')}</Checkbox>
                <Checkbox checked={browserStt} onChange={setBrowserStt} id="consent-browser-stt">{t('o.browser_stt')}</Checkbox>
                <Checkbox checked={sharing} onChange={setSharing} id="consent-sharing">{t('o.sharing')}</Checkbox>
              </div>
            )}
          </section>
          <div className="flex justify-between mt-6">
            <Button variant="ghost" onClick={() => setStep((s) => Math.max(0, s - 1))} disabled={step === 0}>{t('c.back')}</Button>
            {step < 2
              ? <Button onClick={() => setStep((s) => s + 1)} disabled={step === 0 && !core}>{t('c.continue')}</Button>
              : <Button variant="clay" onClick={finish} loading={busy} disabled={!core} data-testid="onboarding-finish">{t('o.done')}</Button>}
          </div>
        </div>
      </main>
    </div>
  );
}

export default function OnboardingPage() {
  return <Suspense><Onboarding /></Suspense>;
}
