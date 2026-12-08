import { expect, test } from '@playwright/test';
import { loginAs, newPatient, unnamedControls, watchErrors } from './helpers';

/** Every route renders for the role it is meant for, without runtime errors or unnamed controls. */

const PATIENT_ROUTES = ['/dashboard', '/consultation', '/symptom-checker', '/body-map', '/reports', '/health-timeline', '/medical-documents', '/medications', '/appointments', '/health-insights', '/care-team', '/messages', '/organizations', '/emergency', '/settings'];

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
  for (const path of ['/doctor-portal', '/clinical-review', '/pharmacy-portal', '/admin']) {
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
  const ids = ['admin-users', 'admin-clinician-verifications', 'admin-audit', 'admin-rules', 'admin-sources', 'admin-organizations'];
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

test('admin reviews a clinician request and approval enables the clinician workspace', async ({ page }) => {
  const email = `clinician-review-${Date.now()}@e2e.local`;
  const password = `Review-${Date.now()}-Pass`;
  const registration = await page.request.post('/api/auth/register', {
    data: { email, password, display_name: 'Clinician review applicant', role: 'clinician', locale: 'fr' },
  });
  expect(registration.ok(), await registration.text()).toBeTruthy();
  const applicant = await (await page.request.get('/api/me')).json();
  const clinicianId = applicant.user.id as string;

  await loginAs(page, 'admin');
  await page.goto('/admin');
  await page.getByRole('tab', { name: 'Revue des cliniciens' }).click();
  const request = page.getByTestId(`clinician-verification-${clinicianId}`);
  await expect(request).toContainText(email);
  await expect(request).toContainText('En attente de revue interne');
  await expect(request).toContainText('Approbation administrative interne');
  await request.getByRole('button', { name: 'Approuver' }).click();
  await expect(request).toContainText('Approuvé en interne');
  await expect(request.getByRole('button', { name: 'Suspendre' })).toBeVisible();
  await request.getByRole('button', { name: 'Suspendre' }).click();
  await expect(request).toContainText('Suspendu');

  const rows = await (await page.request.get('/api/admin/clinician-verifications')).json();
  expect(rows.find((row: { clinician_user_id: string }) => row.clinician_user_id === clinicianId).status).toBe('suspended');
  const clinicianLogin = await page.request.post('/api/auth/login', { data: { email, password } });
  expect(clinicianLogin.ok(), await clinicianLogin.text()).toBeTruthy();
  expect((await page.request.get('/api/review/queue')).status()).toBe(403);
  await page.goto('/doctor-portal');
  const resubmit = page.getByRole('button', { name: 'Demander une nouvelle revue interne' });
  await expect(resubmit).toBeVisible();
  await resubmit.click();
  await expect(page.getByTestId('clinician-authorized-patients')).toContainText('En attente de revue interne');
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

test('pharmacy self-registration creates an independent pending-review workspace', async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto('/auth?mode=register');
  await page.getByRole('tab', { name: 'Pharmacie' }).click();
  await page.getByLabel('Votre nom').fill('Pharmacy owner');
  await page.getByLabel('Nom de la pharmacie').fill(`E2E Pharmacy ${Date.now()}`);
  await page.getByLabel('E-mail').fill(`pharmacy-${Date.now()}@e2e.local`);
  await page.getByLabel('Mot de passe').fill(`Pharmacy-${Date.now()}-Pass`);
  await page.locator('form').getByRole('button', { name: 'Créer un compte' }).click();

  await expect(page).toHaveURL(/\/pharmacy-portal$/);
  await expect(page.getByTestId('pharmacy-workspace')).toContainText('En attente de revue interne');
  await expect(page.getByTestId('pharmacy-scope-notice')).toContainText('ni aux données des patients, ni aux ordonnances, ni au stock');
  expect((await page.request.get('/api/me')).status()).toBe(200);
  expect((await page.request.get('/api/profiles')).status()).toBe(403);
  expect((await page.request.get('/api/review/queue')).status()).toBe(403);
  expect(errors).toEqual([]);
});

test('clinician self-registration stays locked until internal review', async ({ page }) => {
  const errors = watchErrors(page);
  const email = `clinician-${Date.now()}@e2e.local`;
  await page.goto('/auth?mode=register');
  await page.getByRole('tab', { name: 'Clinicien' }).click();
  await expect(page.getByRole('note')).toContainText('ne vérifie pas vos qualifications');
  await page.getByLabel('Votre nom').fill('Clinician applicant');
  await page.getByLabel('E-mail').fill(email);
  await page.getByLabel('Mot de passe').fill(`Clinician-${Date.now()}-Pass`);
  await page.locator('form').getByRole('button', { name: 'Créer un compte' }).click();

  await expect(page).toHaveURL(/\/doctor-portal$/);
  await expect(page.getByTestId('clinician-authorized-patients')).toContainText('pas encore reçu l’approbation administrative interne');
  const me = await (await page.request.get('/api/me')).json();
  const verification = await (await page.request.get('/api/me/clinician-verification')).json();
  expect(me.user.role).toBe('clinician');
  expect(me.profiles).toEqual([]);
  expect(verification).toMatchObject({
    status: 'pending_review',
    review_basis: 'administrative_only',
  });
  expect((await page.request.get('/api/review/queue')).status()).toBe(403);
  expect((await page.request.get('/api/review/stats')).status()).toBe(403);
  await page.goto('/clinical-review');
  await expect(page).toHaveURL(/\/doctor-portal$/);
  await page.goto('/care-team');
  await expect(page).toHaveURL(/\/doctor-portal$/);
  expect(errors).toEqual([]);
});
