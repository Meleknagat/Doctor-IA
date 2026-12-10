'use client';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import {
  Activity, Bell, BookOpenText, BrainCircuit, Building2, CalendarClock, ClipboardCheck, FileStack, FlaskConical, HeartPulse, LayoutGrid, LogOut, Menu, MessageCircle, Pill,
  Settings, ShieldAlert, ShieldCheck, Stethoscope, UserRound, Waypoints, X,
} from 'lucide-react';
import { post } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { LOCALES, useT, type TKey } from '@/lib/i18n';
import { useSession } from '@/lib/store';
import { fmtRelative } from '@/lib/format';
import type { Notification, Role } from '@/lib/types';
import { Empty, Spinner, cx } from '@/components/ui';
import { Logo } from './Logo';
import { WorkspaceBackdrop } from './WorkspaceBackdrop';
import type { WorkspaceScene } from '@/lib/visual-assets';

type NavItem = { href: string; key: TKey; icon: typeof Activity; roles: Role[] };
const NAV: { group: TKey; items: NavItem[] }[] = [
  { group: 'nav.group.care', items: [
    { href: '/dashboard', key: 'nav.dashboard', icon: LayoutGrid, roles: ['patient'] },
    { href: '/gastroai', key: 'nav.gastroai', icon: BrainCircuit, roles: ['patient'] },
    { href: '/consultation', key: 'nav.consultation', icon: Stethoscope, roles: ['patient'] },
    { href: '/symptom-checker', key: 'nav.symptom', icon: ClipboardCheck, roles: ['patient'] },
    { href: '/body-map', key: 'nav.bodymap', icon: Waypoints, roles: ['patient'] },
    { href: '/health-insights', key: 'nav.insights', icon: Activity, roles: ['patient'] },
    { href: '/care-team', key: 'nav.care_team', icon: HeartPulse, roles: ['patient'] },
  ] },
  { group: 'nav.group.messages', items: [
    { href: '/messages', key: 'nav.messages', icon: MessageCircle, roles: ['patient', 'clinician'] },
  ] },
  { group: 'nav.group.records', items: [
    { href: '/reports', key: 'nav.reports', icon: FileStack, roles: ['patient'] },
    { href: '/health-timeline', key: 'nav.timeline', icon: BookOpenText, roles: ['patient'] },
    { href: '/medical-documents', key: 'nav.documents', icon: FlaskConical, roles: ['patient'] },
    { href: '/medications', key: 'nav.medications', icon: Pill, roles: ['patient'] },
    { href: '/appointments', key: 'nav.appointments', icon: CalendarClock, roles: ['patient'] },
  ] },
  { group: 'nav.group.pro', items: [
    { href: '/doctor-portal', key: 'nav.portal', icon: HeartPulse, roles: ['clinician'] },
    { href: '/care-team', key: 'nav.care_team', icon: HeartPulse, roles: ['clinician'] },
    { href: '/clinical-review', key: 'nav.review', icon: ShieldCheck, roles: ['clinician'] },
    { href: '/pharmacy-portal', key: 'nav.pharmacy_portal', icon: Pill, roles: ['pharmacy'] },
    { href: '/admin', key: 'nav.admin', icon: UserRound, roles: ['admin'] },
  ] },
  { group: 'nav.group.organizations', items: [
    { href: '/organizations', key: 'nav.organizations', icon: Building2, roles: ['patient', 'clinician', 'pharmacy', 'admin'] },
  ] },
];

const PUBLIC = ['/emergency'];
const ROUTE_ROLES = new Map<string, Role[]>();
for (const item of NAV.flatMap((group) => group.items)) {
  ROUTE_ROLES.set(item.href, [...new Set([...(ROUTE_ROLES.get(item.href) ?? []), ...item.roles])]);
}
export const homeFor = (role?: Role) => (
  role === 'clinician' ? '/doctor-portal'
    : role === 'pharmacy' ? '/pharmacy-portal'
      : role === 'admin' ? '/admin'
        : '/dashboard'
);

function sceneForRoute(path: string, role?: Role): WorkspaceScene | null {
  if (['/emergency', '/dashboard', '/doctor-portal', '/pharmacy-portal', '/admin', '/gastroai'].includes(path)) {
    return null;
  }
  if (path === '/consultation') return 'assistant';
  if (path === '/clinical-review') return 'doctor';
  if (path === '/care-team' || path === '/messages') {
    return role === 'clinician' ? 'doctor' : role === 'pharmacy' ? 'pharmacy' : 'patient';
  }
  if (path === '/organizations' || path === '/settings') {
    return role === 'clinician' ? 'doctor' : role === 'pharmacy' ? 'pharmacy' : role === 'admin' ? 'admin' : 'patient';
  }
  if (role === 'clinician') return 'doctor';
  if (role === 'pharmacy') return 'pharmacy';
  if (role === 'admin') return 'admin';
  return 'patient';
}

export function AppShell({ children }: { children: ReactNode }) {
  const t = useT();
  const path = usePathname();
  const router = useRouter();
  const { me, loaded, locale, setLocale, profileId, setProfile, setMe } = useSession();
  const [open, setOpen] = useState(false);
  const clinicianVerification = useApi<{ status: string }>(me?.user.role === 'clinician' ? '/me/clinician-verification' : null);
  const clinicianApproved = clinicianVerification.data?.status === 'admin_approved';
  const isRestrictedClinicianRoute = me?.user.role === 'clinician'
    && (path === '/clinical-review' || path === '/care-team');
  const verificationResolved = !clinicianVerification.loading
    && (!!clinicianVerification.data || !!clinicianVerification.error);
  const isPublic = PUBLIC.includes(path);
  const allowed = ROUTE_ROLES.get(path);
  const forbidden = !!me && !!allowed && !allowed.includes(me.user.role);
  const clinicianVerificationLoading = isRestrictedClinicianRoute && !verificationResolved;
  const clinicianReviewRequired = isRestrictedClinicianRoute && verificationResolved && !clinicianApproved;
  const role = me?.user.role;
  const scene = sceneForRoute(path, role);

  useEffect(() => {
    if (!loaded) return;
    if (!me && !isPublic) router.replace(`/auth?next=${encodeURIComponent(path)}`);
    else if (me?.consent_required && !isPublic) router.replace('/onboarding');
    else if (forbidden) router.replace(homeFor(me?.user.role)); // the API enforces RBAC; this only keeps people out of pages they cannot use
    else if (clinicianReviewRequired) router.replace('/doctor-portal');
  }, [loaded, me, isPublic, forbidden, clinicianReviewRequired, path, router]);

  useEffect(() => setOpen(false), [path]);

  if (!loaded || (!me && !isPublic) || forbidden || clinicianVerificationLoading || clinicianReviewRequired) return <div className="min-h-dvh grid place-items-center"><Spinner /></div>;

  const signOut = async () => {
    await post('/auth/logout').catch(() => undefined);
    setMe(null);
    router.replace('/');
  };

  const nav = (
    <nav className="flex flex-col gap-6" aria-label="Main">
      {role && NAV.map((g) => {
        const items = g.items.filter((i) => i.roles.includes(role)
          && (role !== 'clinician' || clinicianApproved || !['/care-team', '/clinical-review'].includes(i.href)));
        if (!items.length) return null;
        return (
          <div key={g.group}>
            <div className="eyebrow text-ink-400 px-3 mb-2">{t(g.group)}</div>
            <ul className="flex flex-col gap-0.5">
              {items.map((i) => {
                const active = path === i.href || path.startsWith(i.href + '/');
                return (
                  <li key={i.href}>
                    <Link href={i.href} aria-current={active ? 'page' : undefined}
                      className={cx('flex items-center gap-3 rounded-xl px-3 h-10 text-[14px] font-medium transition-colors', active ? 'bg-brand-700 text-white shadow-soft' : 'text-ink-600 hover:bg-brand-600/5 hover:text-ink-900')}>
                      <i.icon className="size-[17px] shrink-0" aria-hidden strokeWidth={1.7} />
                      {t(i.key)}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        );
      })}
      <ul className="flex flex-col gap-0.5">
        <li>
          <Link href="/emergency" className={cx('flex items-center gap-3 rounded-xl px-3 h-10 text-[14px] font-medium transition-colors', path === '/emergency' ? 'bg-emergency text-white' : 'text-emergency hover:bg-emergency-bg')}>
            <ShieldAlert className="size-[17px]" aria-hidden strokeWidth={1.8} /> {t('nav.emergency')}
          </Link>
        </li>
        {me && (
          <li>
            <Link href="/settings" className={cx('flex items-center gap-3 rounded-xl px-3 h-10 text-[14px] font-medium transition-colors', path === '/settings' ? 'bg-brand-700 text-white shadow-soft' : 'text-ink-600 hover:bg-brand-600/5 hover:text-ink-900')}>
              <Settings className="size-[17px]" aria-hidden strokeWidth={1.7} /> {t('nav.settings')}
            </Link>
          </li>
        )}
      </ul>
    </nav>
  );

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[272px_1fr]">
      <aside className="app-sidebar hidden lg:flex flex-col gap-8 border-e px-4 py-6 sticky top-0 h-dvh overflow-y-auto scroll-thin">
        <Link href={me ? homeFor(role) : '/'} className="px-2"><Logo /></Link>
        {nav}
        {me && (
          <button onClick={signOut} className="mt-auto flex items-center gap-3 rounded-xl px-3 h-10 text-[14px] text-ink-500 hover:bg-brand-600/5 hover:text-ink-900">
            <LogOut className="size-[17px]" aria-hidden strokeWidth={1.7} /> {t('nav.signout')}
          </button>
        )}
      </aside>

      {open && (
        <div className="lg:hidden fixed inset-0 z-50 bg-ink-900/25 backdrop-blur-sm" onClick={() => setOpen(false)}>
          <aside role="dialog" aria-modal="true" aria-label={t('nav.menu')} className="absolute inset-y-0 start-0 w-[280px] border-e hairline bg-white p-5 flex flex-col gap-6 overflow-y-auto shadow-lift" onClick={(e) => e.stopPropagation()}
            onKeyDown={(e) => { if (e.key === 'Escape') setOpen(false); }}>
            <div className="flex items-center justify-between"><Logo /><button autoFocus onClick={() => setOpen(false)} aria-label={t('c.close')} className="p-2 text-ink-500 hover:text-ink-900"><X className="size-5" /></button></div>
            {nav}
            {me && <button onClick={signOut} className="flex items-center gap-3 px-3 h-10 text-[14px] text-ink-500 hover:text-ink-900"><LogOut className="size-4" /> {t('nav.signout')}</button>}
          </aside>
        </div>
      )}

      <div className="min-w-0 flex flex-col">
        <div className="border-b border-brand-600/10 bg-brand-50 text-brand-700 text-[11.5px] text-center py-1.5 px-3 eyebrow !tracking-[0.08em]">{t('banner.synthetic')}</div>
        <header className="app-topbar sticky top-0 z-30 flex items-center gap-3 px-4 md:px-8 h-16 border-b backdrop-blur">
          <button className="lg:hidden p-2 -ms-2 rounded-full hover:bg-brand-600/5" onClick={() => setOpen(true)} aria-label={t('nav.menu')}><Menu className="size-5" /></button>
          <Link href="/" className="lg:hidden"><Logo compact /></Link>
          {me && role === 'patient' && me.profiles.length > 0 && (
            <label className="flex items-center gap-2 text-[13px] text-ink-500 ms-auto lg:ms-0">
              <span className="hidden sm:inline">{t('nav.profile')}</span>
              <select value={profileId ?? ''} onChange={(e) => setProfile(e.target.value)} className="h-9 rounded-full border hairline bg-bone-50 px-3 text-[13px] text-ink-900 font-medium" data-testid="profile-switcher">
                {me.profiles.map((p) => <option key={p.id} value={p.id}>{p.display_name}{p.relationship !== 'self' ? ` · ${p.relationship}` : ''}</option>)}
              </select>
            </label>
          )}
          <div className="ms-auto flex items-center gap-2">
            <select aria-label="Language" value={locale} onChange={(e) => setLocale(e.target.value as typeof locale)} className="h-9 rounded-full bg-transparent px-2 text-[13px] text-ink-600 hover:bg-ink-900/5">
              {LOCALES.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
            </select>
            {me && <Notifications />}
            {!me && <Link href="/auth" className="text-[14px] font-medium px-3">{t('l.signin')}</Link>}
          </div>
        </header>
        <main id="main" className="app-main relative isolate flex-1 px-4 py-8 max-w-[1280px] w-full mx-auto md:px-8">
          {scene && <WorkspaceBackdrop scene={scene} className="opacity-55" />}
          <div className="relative z-10 w-full">{children}</div>
        </main>
      </div>
    </div>
  );
}

function Notifications() {
  const t = useT();
  const locale = useSession((s) => s.locale);
  const unread = useSession((s) => s.me?.unread_notifications ?? 0);
  const [open, setOpen] = useState(false);
  const { data, loading, reload } = useApi<Notification[]>(open ? '/notifications' : null);
  const ref = useRef<HTMLDivElement>(null);
  const [cleared, setCleared] = useState(false);

  useEffect(() => {
    if (!open) return;
    const h = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener('mousedown', h);
    return () => document.removeEventListener('mousedown', h);
  }, [open]);

  const markAll = async () => {
    await post('/notifications/read-all');
    setCleared(true);
    reload();
  };
  const count = cleared ? 0 : unread;

  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen((o) => !o)} className="relative p-2 rounded-full hover:bg-brand-600/5" aria-label={t('nav.notifications')} aria-expanded={open} data-testid="notifications">
        <Bell className="size-5 text-ink-700" strokeWidth={1.7} />
        {count > 0 && <span className="absolute top-1 end-1 min-w-4 h-4 px-1 rounded-full bg-cyan-600 text-[10px] text-white grid place-items-center tabular">{count}</span>}
      </button>
      {open && (
        <div className="absolute end-0 mt-2 w-[340px] max-w-[calc(100vw-2rem)] rounded-2xl bg-bone-50 border hairline shadow-lift z-50 overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 border-b hairline">
            <span className="font-medium text-[14px]">{t('nav.notifications')}</span>
            <button onClick={markAll} className="text-[12px] text-clay-600 hover:underline">{t('nav.markread')}</button>
          </div>
          <div className="max-h-[360px] overflow-y-auto scroll-thin">
            {loading && <Spinner />}
            {data?.length === 0 && <Empty scene="notifications" className="py-6 px-4 text-[13px]">{t('nav.nonotif')}</Empty>}
            {data?.map((n) => (
              <Link key={n.id} href={n.link || '#'} onClick={() => setOpen(false)} className={cx('block px-4 py-3 border-b hairline hover:bg-bone-200/50', !n.read && 'bg-cyan-100/60')}>
                <div className="text-[13.5px] text-ink-900">{n.title}</div>
                <div className="text-[12px] text-ink-400 mt-0.5">{fmtRelative(n.at, locale)}</div>
              </Link>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
