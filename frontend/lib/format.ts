import type { Locale } from './types';

const LOC: Record<Locale, string> = { en: 'en-GB', fr: 'fr-FR', ar: 'ar-TN' };

export function fmtDate(iso: string | null | undefined, locale: Locale, opts: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short', year: 'numeric' }) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat(LOC[locale], opts).format(d);
}

export function fmtDateTime(iso: string | null | undefined, locale: Locale) {
  return fmtDate(iso, locale, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
}

export function fmtRelative(iso: string, locale: Locale) {
  const diff = (new Date(iso).getTime() - Date.now()) / 1000;
  const rtf = new Intl.RelativeTimeFormat(LOC[locale], { numeric: 'auto' });
  const abs = Math.abs(diff);
  if (abs < 60) return rtf.format(Math.round(diff), 'second');
  if (abs < 3600) return rtf.format(Math.round(diff / 60), 'minute');
  if (abs < 86400) return rtf.format(Math.round(diff / 3600), 'hour');
  if (abs < 86400 * 30) return rtf.format(Math.round(diff / 86400), 'day');
  return fmtDate(iso, locale);
}

export function fmtBytes(n: number) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export const splitList = (s: string) => s.split(/[,،;\n]/).map((x) => x.trim()).filter(Boolean);

/** Lab reference range as printed: "3.5–5.1", "≤ 5", "≥ 60" or "—". */
export function fmtRange(low: number | null | undefined, high: number | null | undefined) {
  if (low != null && high != null) return `${low}–${high}`;
  if (high != null) return `≤ ${high}`;
  if (low != null) return `≥ ${low}`;
  return '—';
}
export const isOut = (flag: string | null | undefined) => flag === 'high' || flag === 'low';
