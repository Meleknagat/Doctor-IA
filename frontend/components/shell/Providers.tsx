'use client';
import { useEffect } from 'react';
import { get } from '@/lib/api';
import { useSession } from '@/lib/store';
import type { Me } from '@/lib/types';

/** Keeps <html lang/dir> and motion preference in sync, and boots the session once. */
export function Providers({ children }: { children: React.ReactNode }) {
  const locale = useSession((s) => s.locale);
  const me = useSession((s) => s.me);
  const setMe = useSession((s) => s.setMe);

  useEffect(() => {
    const html = document.documentElement;
    html.lang = locale;
    html.dir = locale === 'ar' ? 'rtl' : 'ltr';
  }, [locale]);

  useEffect(() => {
    document.documentElement.classList.toggle('reduce-motion', !!me?.user.reduced_motion);
  }, [me?.user.reduced_motion]);

  useEffect(() => {
    get<Me>('/me').then(setMe).catch(() => setMe(null));
    const onUnauth = () => setMe(null);
    window.addEventListener('mv:unauthorized', onUnauth);
    return () => window.removeEventListener('mv:unauthorized', onUnauth);
  }, [setMe]);

  return <>{children}</>;
}

export async function refreshMe() {
  const me = await get<Me>('/me');
  useSession.getState().setMe(me);
  return me;
}
