import { expect, test } from '@playwright/test';
import { loginAs, newPatient, watchErrors } from './helpers';

const overflowX = (page: import('@playwright/test').Page) =>
  page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);

test('landing and emergency fit a phone screen', async ({ page }) => {
  const errors = watchErrors(page);
  for (const path of ['/', '/emergency', '/auth']) {
    await page.goto(path);
    await expect(page.locator('h1').first()).toBeVisible();
    expect(await overflowX(page), `${path} horizontal overflow`).toBeLessThanOrEqual(1);
    if (path === '/auth') {
      expect(await page.locator('[aria-hidden="true"]').evaluateAll((elements) =>
        elements.some((element) => getComputedStyle(element).backgroundImage.includes('auth-glass.webp')),
      )).toBe(true);
    }
  }
  expect(errors).toEqual([]);
});

test('patient pages fit a phone screen and navigate through the drawer', async ({ page }) => {
  const errors = watchErrors(page);
  await loginAs(page, 'patient');
  for (const path of ['/dashboard', '/consultation', '/reports', '/health-timeline', '/medical-documents', '/medications', '/appointments', '/health-insights', '/settings', '/body-map', '/symptom-checker', '/care-team', '/messages', '/organizations', '/gastroai']) {
    await page.goto(path);
    await expect(page.locator('h1').first()).toBeVisible();
    expect(await overflowX(page), `${path} horizontal overflow`).toBeLessThanOrEqual(1);
  }
  await page.goto('/dashboard');
  await page.getByRole('button', { name: 'Menu' }).click();
  await page.getByRole('dialog').getByRole('link', { name: 'Médicaments' }).click();
  await expect(page).toHaveURL(/\/medications$/);
  expect(errors).toEqual([]);
});

test('pharmacy workspace fits a phone screen', async ({ page }) => {
  const registered = await page.request.post('/api/auth/register', {
    data: {
      email: `mobile-pharmacy-${Date.now()}@e2e.local`,
      password: `Mobile-${Date.now()}-Pass`,
      display_name: 'Pharmacy owner',
      role: 'pharmacy',
      organization_name: 'Mobile test pharmacy',
    },
  });
  expect(registered.ok(), await registered.text()).toBeTruthy();
  await page.goto('/pharmacy-portal');
  await expect(page.getByTestId('pharmacy-workspace')).toContainText('Mobile test pharmacy');
  expect(await overflowX(page), '/pharmacy-portal horizontal overflow').toBeLessThanOrEqual(1);
});

test('consultation works on a phone: stage on top, conversation below', async ({ page }) => {
  await newPatient(page);
  await page.goto('/consultation');
  await page.getByTestId('begin-consultation').click();
  await expect(page.getByTestId('transcript')).toContainText(/médecin/i);
  await page.getByTestId('consult-input').fill('mal au ventre depuis hier');
  await page.getByTestId('consult-send').click();
  await expect(page.getByTestId('transcript').locator('[data-role="assistant"]')).toHaveCount(2);
  const stage = await page.getByTestId('avatar-state').boundingBox();
  const input = await page.getByTestId('consult-input').boundingBox();
  expect(stage && input && stage.y < input.y).toBeTruthy();
});
