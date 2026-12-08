'use client';
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { Locale, Me } from './types';

export type Quality = 'auto' | 'high' | 'low' | 'off';

interface SessionState {
  me: Me | null;
  loaded: boolean;
  locale: Locale;
  profileId: string | null;
  quality: Quality;
  muted: boolean;
  captions: boolean;
  setMe: (me: Me | null) => void;
  setLocale: (l: Locale) => void;
  setProfile: (id: string) => void;
  setQuality: (q: Quality) => void;
  setMuted: (m: boolean) => void;
  setCaptions: (c: boolean) => void;
}

/** UI-only preferences persist locally; nothing clinical is ever stored in localStorage. */
export const useSession = create<SessionState>()(
  persist(
    (set, get) => ({
      me: null,
      loaded: false,
      locale: 'fr',
      profileId: null,
      quality: 'auto',
      muted: false,
      captions: true,
      setMe: (me) => {
        const cur = get().profileId;
        const valid = me?.profiles.some((p) => p.id === cur);
        set({ me, loaded: true, profileId: valid ? cur : me?.profiles[0]?.id ?? null, ...(me ? { locale: me.user.locale } : {}) });
      },
      setLocale: (locale) => set({ locale }),
      setProfile: (profileId) => set({ profileId }),
      setQuality: (quality) => set({ quality }),
      setMuted: (muted) => set({ muted }),
      setCaptions: (captions) => set({ captions }),
    }),
    { name: 'mv-ui', partialize: (s) => ({ locale: s.locale, profileId: s.profileId, quality: s.quality, muted: s.muted, captions: s.captions }) },
  ),
);

export const useProfile = () => {
  const me = useSession((s) => s.me);
  const id = useSession((s) => s.profileId);
  return me?.profiles.find((p) => p.id === id) ?? me?.profiles[0] ?? null;
};
