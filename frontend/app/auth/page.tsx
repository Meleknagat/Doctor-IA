'use client';
import Link from 'next/link';
import { Suspense, useEffect, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Eye, EyeOff } from 'lucide-react';
import { ApiError, post } from '@/lib/api';
import { LOCALES, useT } from '@/lib/i18n';
import { useSession } from '@/lib/store';
import { refreshMe } from '@/components/shell/Providers';
import { Logo } from '@/components/shell/Logo';
import { WorkspaceBackdrop } from '@/components/shell/WorkspaceBackdrop';
import { Button, Field, Input, Select, Tabs } from '@/components/ui';

function AuthForm() {
  const t = useT();
  const router = useRouter();
  const params = useSearchParams();
  const { locale, setLocale, me } = useSession();
  const [mode, setMode] = useState<'signin' | 'register'>(params.get('mode') === 'register' ? 'register' : 'signin');
  const [accountRole, setAccountRole] = useState<'patient' | 'clinician' | 'pharmacy'>('patient');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [passwordVisible, setPasswordVisible] = useState(false);
  const [name, setName] = useState('');
  const [organizationName, setOrganizationName] = useState('');
  const [region, setRegion] = useState<'TN' | 'FR' | 'DEFAULT'>('TN');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const next = params.get('next');

  const go = (role: string, consentRequired: boolean) => {
    if (consentRequired) return router.replace(`/onboarding${next ? `?next=${encodeURIComponent(next)}` : ''}`);
    if (next && next.startsWith('/') && !next.startsWith('//')) return router.replace(next);
    router.replace(role === 'clinician' ? '/doctor-portal' : role === 'pharmacy' ? '/pharmacy-portal' : role === 'admin' ? '/admin' : '/dashboard');
  };

  useEffect(() => { if (me) go(me.user.role, me.consent_required); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [me]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      if (mode === 'signin') await post('/auth/login', { email, password });
      else await post('/auth/register', {
        email,
        password,
        display_name: name,
        locale,
        region,
        role: accountRole,
        ...(accountRole === 'pharmacy' ? { organization_name: organizationName } : {}),
      });
      await refreshMe();
    } catch (e) {
      const code = (e as ApiError).code;
      setErr(code === 'invalid_credentials' ? t('a.invalid') : code === 'email_taken' ? t('a.taken') : code === 'weak_password' ? `${t('a.weak')} ${t('a.pw_rules')}` : code === 'organization_name_required' ? t('a.pharmacy_name_required') : code === 'validation_error' ? t('a.pw_rules') : t('c.error'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-dvh grid lg:grid-cols-[1fr_1.1fr]">
      <div className="relative isolate flex min-h-56 flex-col justify-between overflow-hidden bg-ink-900 p-6 text-bone-100 grain lg:min-h-dvh lg:p-12">
        <WorkspaceBackdrop scene="auth" />
        <div className="relative z-10 flex min-h-full flex-col justify-between">
          <Link href="/"><Logo light /></Link>
          <div className="max-w-xl py-5 lg:py-12">
            <p className="eyebrow mb-5 text-cyan-200">MEDVERSE · {t('brand.tagline')}</p>
            <p className="font-display text-2xl leading-[1.05] sm:text-3xl lg:text-[3.4rem]">{t('l.hero1')} <em className="text-cyan-200">{t('l.hero2')}</em></p>
            <p className="mt-3 max-w-md text-xs leading-relaxed text-bone-100/85 sm:mt-4 sm:text-sm lg:mt-6 lg:text-[15px]">{t('c.not_doctor')}</p>
          </div>
          <p className="eyebrow text-[0.58rem] text-bone-100/70 lg:text-[0.68rem]">{t('banner.synthetic')}</p>
        </div>
      </div>
      <div className="flex flex-col bg-[var(--bg)] px-6 py-8 md:px-16">
        <div className="flex items-center justify-between">
          <select aria-label="Language" value={locale} onChange={(e) => setLocale(e.target.value as typeof locale)} className="ms-auto h-9 rounded-full bg-transparent px-2 text-[13px] text-ink-600">
            {LOCALES.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
          </select>
        </div>
        <div className="my-auto w-full max-w-md mx-auto py-10 animate-rise">
          <Tabs value={mode} onChange={(m) => { setMode(m); setErr(null); }} items={[{ id: 'signin', label: t('a.signin') }, { id: 'register', label: t('a.register') }]} />
          <h1 className="font-display text-4xl mt-6 mb-6 text-ink-900">{mode === 'signin' ? t('a.signin') : t('a.register')}</h1>
          <form onSubmit={submit} className="flex flex-col gap-4">
            {mode === 'register' && (
              <Tabs value={accountRole} onChange={setAccountRole} items={[
                { id: 'patient', label: t('a.patient_account') },
                { id: 'clinician', label: t('a.clinician_account') },
                { id: 'pharmacy', label: t('a.pharmacy_account') },
              ]} />
            )}
            {mode === 'register' && accountRole === 'clinician' && (
              <p className="text-[13px] leading-relaxed text-ink-500" role="note">{t('a.clinician_registration_notice')}</p>
            )}
            {mode === 'register' && (
              <Field label={t('a.name')}>{(id) => <Input id={id} value={name} onChange={(e) => setName(e.target.value)} required autoComplete="name" maxLength={80} />}</Field>
            )}
            {mode === 'register' && accountRole === 'pharmacy' && (
              <Field label={t('a.pharmacy_name')}>
                {(id) => <Input id={id} value={organizationName} onChange={(e) => setOrganizationName(e.target.value)} required autoComplete="organization" maxLength={160} />}
              </Field>
            )}
            <Field label={t('a.email')}>{(id) => <Input id={id} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />}</Field>
            <Field label={t('a.password')} hint={mode === 'register' ? t('a.pw_rules') : undefined}>
              {(id) => (
                <div className="relative">
                  <Input
                    id={id}
                    type={passwordVisible ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    autoComplete={mode === 'signin' ? 'current-password' : 'new-password'}
                    className="pe-12"
                  />
                  <button
                    type="button"
                    aria-label={t(passwordVisible ? 'a.password_hide' : 'a.password_show')}
                    aria-pressed={passwordVisible}
                    onClick={() => setPasswordVisible((visible) => !visible)}
                    className="absolute inset-y-0 end-2 grid w-9 place-items-center rounded-full text-ink-500 transition hover:bg-brand-600/5 hover:text-ink-900 focus-visible:outline"
                  >
                    {passwordVisible ? <EyeOff className="size-4" aria-hidden /> : <Eye className="size-4" aria-hidden />}
                  </button>
                </div>
              )}
            </Field>
            {mode === 'register' && (
              <Field label={t('a.region')}>{(id) => (
                <Select id={id} value={region} onChange={(e) => setRegion(e.target.value as typeof region)}>
                  <option value="TN">Tunisie / Tunisia / تونس</option>
                  <option value="FR">France</option>
                  <option value="DEFAULT">Other (112)</option>
                </Select>
              )}</Field>
            )}
            {err && <p role="alert" className="text-[14px] text-emergency">{err}</p>}
            <Button type="submit" size="lg" loading={busy} className="mt-2" disabled={!email || !password || (mode === 'register' && (!name || (accountRole === 'pharmacy' && !organizationName.trim())))}>
              {mode === 'signin' ? t('a.signin') : t('a.register')}
            </Button>
          </form>
          <p className="mt-6 text-[13px] text-ink-400">{t('a.demo')}</p>
        </div>
      </div>
    </div>
  );
}

export default function AuthPage() {
  return <Suspense><AuthForm /></Suspense>;
}
