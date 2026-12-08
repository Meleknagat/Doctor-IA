'use client';
import type { Quality } from './store';

export type Resolved = 'high' | 'low' | 'off';

let webglCache: boolean | null = null;
export function hasWebGL(): boolean {
  if (webglCache !== null) return webglCache;
  try {
    const c = document.createElement('canvas');
    webglCache = !!(c.getContext('webgl2') || c.getContext('webgl'));
  } catch { webglCache = false; }
  return webglCache;
}

/** Adaptive quality: user override > low-bandwidth/save-data > device heuristics. */
export function resolveQuality(pref: Quality, lowBandwidth: boolean): Resolved {
  if (typeof window === 'undefined') return 'off';
  if (!hasWebGL()) return 'off';
  if (pref === 'off' || lowBandwidth) return 'off';
  if (pref === 'high' || pref === 'low') return pref;
  const nav = navigator as Navigator & { deviceMemory?: number; connection?: { saveData?: boolean; effectiveType?: string } };
  if (nav.connection?.saveData || /(^|-)2g$/.test(nav.connection?.effectiveType || '')) return 'off';
  const mobile = /Mobi|Android|iPhone|iPad/i.test(navigator.userAgent) || window.matchMedia('(pointer: coarse)').matches;
  const cores = navigator.hardwareConcurrency || 4;
  const mem = nav.deviceMemory ?? 8;
  if (mobile || cores <= 4 || mem <= 4) return 'low';
  return 'high';
}
