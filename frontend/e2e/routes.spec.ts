import { expect, test } from '@playwright/test';
import { loginAs, newPatient, unnamedControls, watchErrors } from './helpers';

/** Every route renders for the role it is meant for, without runtime errors or unnamed controls. */

const PATIENT_ROUTES = ['/dashboard', '/consultation', '/symptom-checker', '/body-map', '/reports', '/health-timeline', '/medical-documents', '/medications', '/appointments', '/health-insights', '/care-team', '/messages', '/organizations', '/pharmacy-portal', '/emergency', '/settings'];

test('public pages render signed out', async ({ page }) => {
  const errors = watchErrors(page);
  for (const path of ['/', '/auth', '/emergency']) {
    await page.goto(path);
    await expect(page.locator('h1').first()).toBeVisible();
    expect(await unnamedControls(page), `${path} unnamed controls`).toEqual([]);
  }
  // public emergency page shows verified numbers with sources
  await expect(page.getByTestId('emergency-numbers')).toContainText('190');
  expect(errors).toEqual([]);
});

test('signed-out visit to a private route redirects to sign-in', async ({ page }) => {
  await page.goto('/dashboard');
  await expect(page).toHaveURL(/\/auth\?next=%2Fdashboard|\/auth\?next=\/dashboard/);
});

test('patient: every patient route renders', async ({ page }) => {
  await loginAs(page, 'patient');
  const errors = watchErrors(page);
  for (const path of PATIENT_ROUTES) {
    await page.goto(path);
    await expect(page.locator('h1').first(), path).toBeVisible();
    await expect(page.getByText(/error|erreur/i).filter({ has: page.locator('[role="alert"]') })).toHaveCount(0);
    expect(await unnamedControls(page), `${path} unnamed controls`).toEqual([]);
  }
  await page.goto('/care-team');
  await expect(page.getByRole('link', { name: /Care team|Équipe de soins/ })).toBeVisible();
  expect(errors).toEqual([]);
});

test('patient is refused clinician and admin areas', async ({ page }) => {
  await newPatient(page);
  for (const path of ['/doctor-portal', '/clinical-review', '/admin']) {
    await page.goto(path);
    await expect(page).not.toHaveURL(new RegExp(`${path}$`));
  }
  expect((await page.request.get('/api/review/queue')).status()).toBe(403);
  expect((await page.request.get('/api/admin/users')).status()).toBe(403);
});

test('clinician routes render', async ({ page }) => {
  await loginAs(page, 'clinician');
  const errors = watchErrors(page);
  for (const path of ['/organizations', '/doctor-portal', '/care-team', '/messages', '/clinical-review']) {
    await page.goto(path);
    await expect(page.locator('h1').first()).toBeVisible();
    expect(await unnamedControls(page), `${path} unnamed controls`).toEqual([]);
    if (path === '/doctor-portal') {
      await expect(page.getByTestId('clinician-cockpit')).toBeVisible();
      await expect(page.getByTestId('clinic-canvas').or(page.getByTestId('voice-presence')).first()).toBeVisible();
      await expect(page.getByTestId('clinician-authorized-patients')).toBeVisible();
    }
  }
  await expect(page.getByTestId('review-queue')).toBeVisible();
  await expect(page.getByRole('link', { name: /Care team|Équipe de soins/ })).toBeVisible();
  expect(errors).toEqual([]);
});

test('admin console tabs render', async ({ page }) => {
  await loginAs(page, 'admin');
  const errors = watchErrors(page);
  await page.goto('/admin');
  await expect(page.getByTestId('admin-metrics')).toBeVisible();
  const ids = ['admin-users', 'admin-audit', 'admin-rules', 'admin-sources', 'admin-organizations'];
  const tabs = await page.getByRole('tab').all();
  expect(tabs.length).toBe(ids.length);
  for (const [i, tab] of tabs.entries()) {
    await tab.click();
    await expect(tab).toHaveAttribute('aria-selected', 'true');
    await expect(page.getByTestId(ids[i])).toBeVisible();
  }
  await expect(page.getByTestId('admin-users')).toBeHidden();
  expect(await unnamedControls(page)).toEqual([]);
  expect(errors).toEqual([]);
});

test('register through the UI, give consent in onboarding, land on the dashboard', async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto('/auth');
  await page.getByRole('tab', { name: 'Créer un compte' }).click();
  await page.getByLabel('Votre nom').fill('Salma T.');
  await page.getByLabel('E-mail').fill(`ui-${Date.now()}@e2e.local`);
  // weak password is refused with an explanation
  await page.getByLabel('Mot de passe').fill('short');
  await page.locator('form').getByRole('button', { name: 'Créer un compte' }).click();
  await expect(page.locator('form')).toContainText(/10|caractères|mot de passe/i);
  await page.getByLabel('Mot de passe').fill(`Ui-${Date.now()}-Strong`);
  await page.locator('form').getByRole('button', { name: 'Créer un compte' }).click();

  await expect(page).toHaveURL(/\/onboarding/);
  const next = page.getByRole('button', { name: 'Continuer' });
  await expect(next).toBeDisabled(); // core consent is required
  await page.locator('label[for="consent-core"]').click();
  await next.click();
  await next.click();
  await page.locator('label[for="consent-voice"]').click();
  await page.getByTestId('onboarding-finish').click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.locator('h1')).toContainText('Salma');
  const me = await (await page.request.get('/api/me')).json();
  expect(me.consents.core.granted && me.consents.voice.granted).toBe(true);
  expect(me.consents.browser_stt.granted).toBe(false); // optional consents are not pre-ticked
  expect(me.consents.sharing.granted).toBe(false);
  expect(errors.filter((e) => !/^422 POST \/api\/auth\/register/.test(e))).toEqual([]);
});
