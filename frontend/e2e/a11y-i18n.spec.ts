import { expect, test } from '@playwright/test';
import { newPatient, watchErrors } from './helpers';

test('Arabic: right-to-left layout and Arabic consultation', async ({ page }) => {
  const errors = watchErrors(page);
  await newPatient(page, { locale: 'ar' });
  await page.goto('/dashboard');
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await expect(page.locator('html')).toHaveAttribute('lang', 'ar');
  await expect(page.getByRole('navigation', { name: 'Main' })).toContainText('الأدوية');
  // sidebar sits on the right in RTL
  const nav = await page.getByRole('navigation', { name: 'Main' }).boundingBox();
  expect(nav!.x).toBeGreaterThan(600);

  await page.goto('/consultation');
  await page.getByTestId('consult-language').selectOption('ar');
  await page.getByTestId('begin-consultation').click();
  await expect(page.getByTestId('transcript')).toContainText(/لست طبيب|ليست طبيب|لستُ طبيب/);
  await page.getByTestId('consult-input').fill('عندي صداع منذ يومين');
  await page.getByTestId('consult-send').click();
  await expect(page.getByTestId('transcript').locator('[data-role="assistant"]')).toHaveCount(2);
  expect(errors).toEqual([]);
});

test('language switch in the shell applies immediately (English)', async ({ page }) => {
  await newPatient(page);
  await page.goto('/dashboard');
  await page.getByLabel('Language').selectOption('en');
  await expect(page.locator('html')).toHaveAttribute('lang', 'en');
  await expect(page.getByRole('navigation', { name: 'Main' })).toContainText('Medications');
});

test('low-bandwidth mode replaces the 3D clinic with the 2D voice presence', async ({ page }) => {
  const errors = watchErrors(page);
  await newPatient(page);
  await page.goto('/settings');
  await page.getByRole('switch', { name: /bas débit/i }).click();
  await expect(page.getByRole('switch', { name: /bas débit/i })).toHaveAttribute('aria-checked', 'true');
  await page.goto('/consultation');
  await expect(page.getByTestId('voice-presence')).toBeVisible();
  await expect(page.getByTestId('clinic-canvas')).toHaveCount(0);
  await page.getByTestId('begin-consultation').click();
  await expect(page.getByTestId('transcript')).toContainText(/médecin/i); // no 3D transition needed to start
  expect(errors).toEqual([]);
});

test('reduced-motion preference is applied app-wide', async ({ page }) => {
  await newPatient(page);
  await page.goto('/settings');
  await page.getByRole('switch', { name: /animations/i }).click();
  await expect(page.locator('html')).toHaveClass(/reduce-motion/);
});

test('keyboard: the 2D body map is operable without a mouse', async ({ page }) => {
  await newPatient(page);
  await page.goto('/body-map');
  await page.getByRole('tab').nth(1).click();
  const chest = page.locator('[data-region="chest"]').first();
  await chest.focus();
  await page.keyboard.press('Enter');
  await expect(chest).toHaveAttribute('aria-pressed', 'true');
  await page.keyboard.press('Space');
  await expect(chest).toHaveAttribute('aria-pressed', 'false');
});
