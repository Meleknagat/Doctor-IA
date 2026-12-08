'use client';
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { ArrowRight, ShieldAlert, Volume2, Square } from 'lucide-react';
import { ClinicStage } from '@/components/three/ClinicStage';
import { Logo } from '@/components/shell/Logo';
import { Button } from '@/components/ui';
import { LOCALES, useT } from '@/lib/i18n';
import { useSession } from '@/lib/store';
import { useAvatar } from '@/lib/avatar/controller';
import { speak, unlockAudio, type Utterance } from '@/lib/voice/tts';

const GREETING: Record<string, string> = {
  fr: "Bonjour, je suis Nour, une assistante santé basée sur l'intelligence artificielle. Je ne suis pas médecin, mais je peux vous aider à décrire ce que vous ressentez et à savoir quand consulter.",
  en: "Hello, I'm Nour, an AI health assistant. I'm not a doctor, but I can help you describe what you're feeling and decide when to seek care.",
  ar: 'مرحباً، أنا نور، مساعدة صحية تعمل بالذكاء الاصطناعي. لست طبيبة، لكن يمكنني مساعدتك في وصف ما تشعر به ومعرفة متى تطلب الرعاية.',
};

export default function Landing() {
  const t = useT();
  const { locale, setLocale, me } = useSession();
  const [talking, setTalking] = useState(false);
  const utt = useRef<Utterance | null>(null);
  const home = me ? (me.user.role === 'clinician' ? '/doctor-portal' : me.user.role === 'pharmacy' ? '/pharmacy-portal' : me.user.role === 'admin' ? '/admin' : '/dashboard') : '/auth?mode=register';

  useEffect(() => () => utt.current?.stop(), []);

  const hear = async () => {
    if (talking) { utt.current?.stop(); return; }
    unlockAudio();
    const av = useAvatar.getState();
    av.transition('SPEAKING', 'landing-demo');
    setTalking(true);
    utt.current = speak(GREETING[locale], { lang: locale, gender: 'female', pitch: 1.05, rate: 0.98 });
    await utt.current.done;
    useAvatar.getState().transition('IDLE', 'landing-demo-end');
    setTalking(false);
  };

  return (
    <div className="min-h-dvh">
      <header className="flex items-center gap-4 px-5 md:px-10 h-20 max-w-[1360px] mx-auto">
        <Logo />
        <nav className="ms-auto flex items-center gap-1 md:gap-3">
          <select aria-label="Language" value={locale} onChange={(e) => setLocale(e.target.value as typeof locale)} className="h-9 rounded-full bg-transparent px-2 text-[13px] text-ink-600 hover:bg-ink-900/5">
            {LOCALES.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
          </select>
          <Link href="/emergency" className="hidden sm:inline-flex items-center gap-1.5 text-[14px] text-emergency px-3 h-9 rounded-full hover:bg-emergency-bg">
            <ShieldAlert className="size-4" /> {t('nav.emergency')}
          </Link>
          {!me && <Link href="/auth" className="text-[14px] font-medium px-3 h-9 inline-flex items-center rounded-full hover:bg-ink-900/5">{t('l.signin')}</Link>}
          <Link href={home}><Button size="sm">{me ? t('nav.dashboard') : t('l.cta')}</Button></Link>
        </nav>
      </header>

      <section className="max-w-[1360px] mx-auto px-5 md:px-10 pt-6 pb-16 grid lg:grid-cols-[1.05fr_1fr] gap-10 lg:gap-14 items-center">
        <div className="animate-rise">
          <div className="eyebrow text-clay-600 mb-5">MEDVERSE · {t('brand.tagline')}</div>
          <h1 className="font-display text-[2.8rem] sm:text-[3.6rem] lg:text-[4.3rem] leading-[0.98] tracking-[-0.02em] text-ink-900">
            {t('l.hero1')}<br /><em className="text-clay-600 not-italic lg:italic">{t('l.hero2')}</em>
          </h1>
          <p className="mt-6 text-[17px] leading-relaxed text-ink-600 max-w-xl">{t('l.sub')}</p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link href={me ? '/consultation' : '/auth?mode=register&next=/consultation'}><Button size="lg" icon={<ArrowRight className="size-4 rtl:rotate-180" />}>{t('l.cta')}</Button></Link>
            <Button size="lg" variant="secondary" onClick={hear} icon={talking ? <Square className="size-4" /> : <Volume2 className="size-4" />} data-testid="hear-nour">
              {talking ? '…' : locale === 'ar' ? 'استمع إلى نور' : locale === 'en' ? 'Hear Nour' : 'Écouter Nour'}
            </Button>
          </div>
          <p className="mt-6 text-[13px] text-ink-400 max-w-lg">{t('c.not_doctor')}</p>
        </div>
        <div className="relative">
          <div className="relative aspect-[4/5] sm:aspect-[5/5] lg:aspect-[4/5] rounded-[28px] overflow-hidden shadow-lift border hairline">
            <ClinicStage avatar="nour" phase="reception" className="absolute inset-0" />
          </div>
          <div className="absolute -bottom-5 start-6 end-6 sm:end-auto rounded-2xl bg-bone-50/95 backdrop-blur border hairline shadow-soft px-4 py-3 text-[12.5px] text-ink-600">
            <span className="eyebrow text-ink-400 block mb-0.5">Live 3D</span>
            Nour · rigged human, 49 blendshapes, viseme lip sync
          </div>
        </div>
      </section>

      <section className="border-t hairline bg-bone-50/60">
        <div className="max-w-[1360px] mx-auto px-5 md:px-10 py-16 grid md:grid-cols-3 gap-10">
          {(['l.f1', 'l.f2', 'l.f3'] as const).map((k, i) => (
            <article key={k} className="animate-rise" style={{ animationDelay: `${i * 80}ms` }}>
              <div className="font-display text-clay-500 text-3xl mb-3 tabular">0{i + 1}</div>
              <h2 className="font-display text-2xl text-ink-900 mb-2">{t(`${k}.t` as 'l.f1.t')}</h2>
              <p className="text-[15px] leading-relaxed text-ink-600">{t(`${k}.d` as 'l.f1.d')}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="bg-ink-900 text-bone-100 grain">
        <div className="max-w-[1360px] mx-auto px-5 md:px-10 py-16 grid md:grid-cols-[1fr_1.2fr] gap-10 items-start">
          <h2 className="font-display text-4xl leading-tight">{t('l.limits.t')}</h2>
          <div>
            <p className="text-[17px] leading-relaxed text-bone-200">{t('l.limits.d')}</p>
            <Link href="/emergency" className="mt-6 inline-flex items-center gap-2 text-clay-300 hover:text-clay-400 text-[15px]">
              <ShieldAlert className="size-4" /> {t('l.emergency')} <ArrowRight className="size-4 rtl:rotate-180" />
            </Link>
          </div>
        </div>
      </section>

      <footer className="max-w-[1360px] mx-auto px-5 md:px-10 py-10 text-[12.5px] text-ink-400 flex flex-wrap gap-x-6 gap-y-2">
        <span>© 2026 MEDVERSE prototype</span>
        <span>Avatars: Microsoft Rocketbox (MIT)</span>
        <span>Health topics: MedlinePlus, U.S. National Library of Medicine (public domain)</span>
        <span>{t('banner.synthetic')}</span>
      </footer>
    </div>
  );
}
