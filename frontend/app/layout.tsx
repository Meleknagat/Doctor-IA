import type { Metadata, Viewport } from 'next';
import { IBM_Plex_Mono, IBM_Plex_Sans_Arabic, Instrument_Sans, Newsreader } from 'next/font/google';
import { Providers } from '@/components/shell/Providers';
import './globals.css';

const newsreader = Newsreader({ subsets: ['latin'], variable: '--font-newsreader', display: 'swap', style: ['normal', 'italic'], weight: ['400', '500', '600'] });
const instrument = Instrument_Sans({ subsets: ['latin'], variable: '--font-instrument', display: 'swap' });
const plexArabic = IBM_Plex_Sans_Arabic({ subsets: ['arabic'], variable: '--font-plex-arabic', display: 'swap', weight: ['400', '500', '600'] });
const plexMono = IBM_Plex_Mono({ subsets: ['latin'], variable: '--font-plex-mono', display: 'swap', weight: ['400', '500'] });

export const metadata: Metadata = {
  title: { default: 'MEDVERSE — AI health companion', template: '%s · MEDVERSE' },
  description: 'An immersive AI health assistant with structured interviews, deterministic safety rules and clinician review. Not a doctor.',
  robots: { index: false, follow: false },
};

export const viewport: Viewport = { themeColor: '#f5f9fc', width: 'device-width', initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr" dir="ltr" suppressHydrationWarning className={`${newsreader.variable} ${instrument.variable} ${plexArabic.variable} ${plexMono.variable}`}>
      <body className="app-theme">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
