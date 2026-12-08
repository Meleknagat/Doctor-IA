import { expect, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

export const FIXTURES = path.join(__dirname, 'fixtures');

/** Demo accounts are synthetic and defined once, in backend/app/seed.py; read them from there. */
export function demo(role: 'patient' | 'clinician' | 'admin') {
  const src = fs.readFileSync(path.join(__dirname, '..', '..', 'backend', 'app', 'seed.py'), 'utf8');
  const m = src.match(new RegExp(`"${role}":\\s*\\("([^"]+)",\\s*"([^"]+)"`));
  if (!m) throw new Error(`demo ${role} not found in seed.py`);
  return { email: m[1], password: m[2] };
}

let n = 0;
/** Registers a fresh synthetic patient through the API (shares cookies with the page) and records consents. */
export async function newPatient(page: Page, opts: { locale?: 'fr' | 'en' | 'ar'; consents?: ('voice' | 'browser_stt' | 'sharing')[]; name?: string } = {}) {
  const email = `e2e-${Date.now()}-${++n}@e2e.local`;
  const r = await page.request.post('/api/auth/register', {
    data: { email, password: `E2e-${Date.now()}-Pass`, display_name: opts.name ?? 'Test Patient', locale: opts.locale ?? 'fr' },
  });
  expect(r.ok(), await r.text()).toBeTruthy();
  for (const scope of ['core', ...(opts.consents ?? [])]) {
    const c = await page.request.post('/api/me/consents', { data: { scope, granted: true } });
    expect(c.ok()).toBeTruthy();
  }
  const me = await (await page.request.get('/api/me')).json();
  return { email, me };
}

export async function loginAs(page: Page, role: 'patient' | 'clinician' | 'admin') {
  const r = await page.request.post('/api/auth/login', { data: demo(role) });
  expect(r.ok(), await r.text()).toBeTruthy();
  return (await page.request.get('/api/me')).json();
}

/** Collects uncaught errors and console errors; 401s before sign-in and GPU driver chatter are expected noise. */
export function watchErrors(page: Page, allow: RegExp[] = []) {
  const errors: string[] = [];
  const benign = [/Failed to load resource/, /GPU stall/, /WebGL/i, /THREE\.WebGLRenderer/, /speechSynthesis/i, /Download the React DevTools/];
  page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));
  page.on('console', (m) => {
    if (m.type() !== 'error') return;
    const t = m.text();
    if (!benign.some((b) => b.test(t))) errors.push(t);
  });
  // failed requests are reported with their URL (console messages omit it); 401 = signed out, expected
  page.on('response', (r) => {
    if (r.status() >= 400 && r.status() !== 401 && !allow.some((a) => a.test(r.url()))) errors.push(`${r.status()} ${r.request().method()} ${new URL(r.url()).pathname}`);
  });
  return errors;
}

export async function avatarStates(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const w = window as unknown as { __mvAvatar?: { get: () => { history: { to: string }[] } } };
    return w.__mvAvatar?.get().history.map((h) => h.to) ?? [];
  });
}

/** Every visible button/link must have an accessible name (no anonymous or icon-only controls). */
export async function unnamedControls(page: Page) {
  return page.evaluate(() => {
    const out: string[] = [];
    for (const el of Array.from(document.querySelectorAll<HTMLElement>('button, a[href], [role="button"], [role="switch"], [role="radio"], select, input:not([type="hidden"]), textarea'))) {
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height || el.closest('[aria-hidden="true"]')) continue;
      const input = el as HTMLInputElement;
      const name = (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.getAttribute('title') || el.textContent || input.labels?.[0]?.textContent || el.getAttribute('placeholder') || '').trim();
      if (!name) out.push(el.outerHTML.slice(0, 140));
    }
    return out;
  });
}
