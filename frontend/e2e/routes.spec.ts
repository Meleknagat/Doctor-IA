import { expect, test, type Locator } from '@playwright/test';
import { loginAs, newPatient, unnamedControls, watchErrors } from './helpers';

/** Every route renders for the role it is meant for, without runtime errors or unnamed controls. */

const PATIENT_ROUTES = ['/dashboard', '/consultation', '/symptom-checker', '/body-map', '/reports', '/health-timeline', '/medical-documents', '/medications', '/appointments', '/health-insights', '/care-team', '/messages', '/organizations', '/emergency', '/settings', '/gastroai'];

function contrastRatio(element: Locator, textSelector: string) {
  return element.evaluate((surface, selector) => {
    const text = surface.querySelector(selector);
    if (!text) throw new Error(`Missing contrast text element: ${selector}`);
    const luminance = (color: string) => {
      const canvas = document.createElement('canvas');
      const context = canvas.getContext('2d');
      if (!context) throw new Error('Canvas 2D context is unavailable.');
      context.fillStyle = color;
      context.fillRect(0, 0, 1, 1);
      const channels = [...context.getImageData(0, 0, 1, 1).data].slice(0, 3).map((channel) => {
        const value = channel / 255;
        return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
    };
    const foreground = luminance(getComputedStyle(text).color);
    const background = luminance(getComputedStyle(surface).backgroundColor);
    const values = [foreground, background].sort((a, b) => b - a);
    return (values[0] + 0.05) / (values[1] + 0.05);
  }, textSelector);
}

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

test('GastroAI assistant text and selected conversation meet contrast requirements', async ({ page }) => {
  await loginAs(page, 'patient');
  const me = await (await page.request.get('/api/me')).json();
  const profile = me.profiles.find((item: { relationship: string }) => item.relationship === 'self');
  const now = new Date().toISOString();
  const conversation = {
    id: 'gastroai-contrast-check',
    profile_id: profile.id,
    title: 'Synthetic contrast check',
    status: 'active',
    created_at: now,
    updated_at: now,
  };
  const messages = [
    { id: 'message-user', seq: 1, role: 'user', content: 'Synthetic test message.', created_at: now },
    { id: 'message-assistant', seq: 2, role: 'assistant', content: 'Synthetic assistant response.', created_at: now },
  ];

  await page.route('**/api/gastroai/**', async (route) => {
    const pathname = new URL(route.request().url()).pathname;
    if (pathname.endsWith('/status')) {
      await route.fulfill({ json: { available: true, model: 'GastroAI' } });
    } else if (pathname === '/api/gastroai/conversations') {
      await route.fulfill({ json: [conversation] });
    } else if (pathname.endsWith('/shares')) {
      await route.fulfill({ json: [] });
    } else if (pathname === `/api/gastroai/conversations/${conversation.id}`) {
      await route.fulfill({ json: { ...conversation, messages } });
    } else {
      await route.continue();
    }
  });

  await page.goto('/gastroai');
  const assistantBubble = page.getByTestId('gastroai-message-assistant').locator('article');
  await expect(assistantBubble).toContainText('Synthetic assistant response.');
  expect(await contrastRatio(assistantBubble, 'p')).toBeGreaterThanOrEqual(4.5);

  const selectedConversation = page.getByTestId(`gastroai-conversation-${conversation.id}`);
  expect(await contrastRatio(selectedConversation, 'span')).toBeGreaterThanOrEqual(4.5);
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
      const reportQueue = page.getByTestId('clinician-report-queue');
      const reportSearch = page.getByTestId('clinician-report-search');
      await expect(reportQueue.locator('li').first()).toBeVisible();
      await reportSearch.fill('not-in-this-queue');
      await expect(reportQueue).toContainText('Aucun rapport partagé ne correspond');
      await reportSearch.fill('');
      await expect(reportQueue.locator('li').first()).toBeVisible();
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

test('admin can request organization information and then approve it', async ({ page }) => {
  await loginAs(page, 'patient');
  const request = await page.request.post('/api/organizations/request', {
    data: { name: `E2E Clinic ${Date.now()}`, kind: 'clinic' },
  });
  expect(request.ok(), await request.text()).toBeTruthy();
  const organization = await request.json();

  await loginAs(page, 'admin');
  await page.goto('/admin');
  await page.getByRole('tab', { name: 'Organisations' }).click();
  const review = page.getByTestId(`organization-${organization.id}`);
  await expect(review).toContainText('En attente de revue interne');
  await review.getByRole('button', { name: 'Demander des informations' }).click();
  await review.getByTestId('organization-information-request').fill('Veuillez préciser les informations de la clinique.');
  await review.locator('form').getByRole('button', { name: 'Demander des informations' }).click();
  await expect(review).toContainText('Informations demandées');
  await expect(review.getByTestId('organization-review-messages')).toContainText('Veuillez préciser les informations de la clinique.');
  await review.getByRole('button', { name: 'Approuver' }).click();
  await expect(review).toContainText('Approuvée en interne');
  await review.getByRole('button', { name: 'Suspendre' }).click();
  await expect(review).toContainText('Suspendue');
  const rows = await (await page.request.get('/api/admin/organizations')).json();
  expect(rows.find((row: { id: string }) => row.id === organization.id).review_state).toBe('suspended');
});

test('register through the UI, give consent in onboarding, land on the dashboard', async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto('/auth');
  const authBackgroundRequest = await page.request.get('/medverse/backgrounds/auth-glass.webp');
  expect(authBackgroundRequest.ok()).toBeTruthy();
  await expect.poll(() => page.locator('[aria-hidden="true"]').evaluateAll((elements) =>
    elements.some((element) => getComputedStyle(element).backgroundImage.includes('auth-glass.webp')),
  )).toBe(true);
  await page.getByRole('tab', { name: 'Créer un compte' }).click();
  await page.getByLabel('Votre nom').fill('Salma T.');
  await page.getByLabel('E-mail').fill(`ui-${Date.now()}@e2e.local`);
  const password = page.getByRole('textbox', { name: 'Mot de passe' });
  // weak password is refused with an explanation
  await password.fill('short');
  await page.getByRole('button', { name: 'Afficher le mot de passe' }).click();
  await expect(password).toHaveAttribute('type', 'text');
  await page.getByRole('button', { name: 'Masquer le mot de passe' }).click();
  await expect(password).toHaveAttribute('type', 'password');
  await page.locator('form').getByRole('button', { name: 'Créer un compte' }).click();
  await expect(page.locator('form')).toContainText(/10|caractères|mot de passe/i);
  await password.fill(`Ui-${Date.now()}-Strong`);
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

test('pharmacy self-registration creates a workspace without patient-data access', async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto('/auth?mode=register');
  await page.getByRole('tab', { name: 'Pharmacie' }).click();
  await page.getByLabel('Votre nom').fill('Pharmacy owner');
  await page.getByLabel('Nom de la pharmacie').fill(`E2E Pharmacy ${Date.now()}`);
  await page.getByLabel('E-mail').fill(`pharmacy-${Date.now()}@e2e.local`);
  await page.getByLabel('Mot de passe').fill(`Pharmacy-${Date.now()}-Pass`);
  await page.locator('form').getByRole('button', { name: 'Créer un compte' }).click();

  await expect(page).toHaveURL(/\/pharmacy-portal$/);
  await expect(page.getByTestId('pharmacy-inventory')).toBeVisible();
  await expect(page.getByTestId('pharmacy-scope-notice')).toContainText('données patient, ordonnances');
  expect((await page.request.get('/api/me')).status()).toBe(200);
  expect((await page.request.get('/api/profiles')).status()).toBe(403);
  expect((await page.request.get('/api/review/queue')).status()).toBe(403);
  expect(errors).toEqual([]);
});

test('pharmacy can maintain explicitly entered stock records without admin approval', async ({ page }) => {
  const errors = watchErrors(page);
  const email = `pharmacy-inventory-${Date.now()}@e2e.local`;
  const password = `Inventory-${Date.now()}-Pass`;
  await page.goto('/auth?mode=register');
  await page.getByRole('tab', { name: 'Pharmacie' }).click();
  await page.getByLabel('Votre nom').fill('Inventory operator');
  await page.getByLabel('Nom de la pharmacie').fill(`E2E Stock ${Date.now()}`);
  await page.getByLabel('E-mail').fill(email);
  await page.getByLabel('Mot de passe').fill(password);
  await page.locator('form').getByRole('button', { name: 'Créer un compte' }).click();
  await expect(page).toHaveURL(/\/pharmacy-portal$/);

  const organizations = await (await page.request.get('/api/me/organizations')).json();
  expect(organizations).toHaveLength(1);
  expect(organizations[0].review_state).toBe('active');

  await page.goto('/pharmacy-portal');
  await expect(page.getByTestId('pharmacy-inventory')).toBeVisible();
  await expect(page.getByTestId('pharmacy-inventory-empty')).toBeVisible();
  expect(await unnamedControls(page)).toEqual([]);
  await page.getByLabel('Nom de l’article').fill('Stock test item');
  await page.getByLabel('Quantité actuelle').fill('6');
  await page.getByLabel('Seuil de stock bas').fill('2');
  await page.getByRole('button', { name: 'Enregistrer le stock' }).click();
  const item = page.getByTestId(/^pharmacy-item-/);
  await expect(item).toContainText('Stock test item');
  await expect(item).toContainText('6');
  expect(await unnamedControls(page)).toEqual([]);
  await item.getByRole('button', { name: 'Ajuster la quantité' }).click();
  await item.getByLabel('Quantité actuelle').fill('4');
  await item.getByLabel('Correction du stock').selectOption('delivery');
  await item.getByRole('button', { name: 'Enregistrer l’ajustement' }).click();
  await expect(item).toContainText('10');
  await item.getByRole('button', { name: 'Historique des mouvements' }).click();
  await expect(page.getByTestId(/^pharmacy-history-/)).toContainText('Réception enregistrée');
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
