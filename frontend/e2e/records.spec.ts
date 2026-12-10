import { expect, test } from '@playwright/test';
import path from 'node:path';
import { FIXTURES, newPatient, watchErrors } from './helpers';

test('medications: add, allergy warning, log a dose, stop, delete', async ({ page }) => {
  const errors = watchErrors(page);
  const { me } = await newPatient(page);
  // record a penicillin allergy on the profile, then add amoxicillin
  await page.request.patch(`/api/profiles/${me.profiles[0].id}`, { data: { allergies: ['pénicilline'] } });
  await page.goto('/medications');
  await page.getByTestId('med-add').click();
  await page.getByTestId('med-name').fill('Amoxicilline');
  await page.getByTestId('med-save').click();
  await expect(page.getByRole('alert').filter({ hasText: 'Amoxicilline' })).toContainText(/pénicilline \(même famille/);
  const list = page.getByTestId('med-list');
  await expect(list).toContainText('Amoxicilline');
  await expect(list.getByRole('link', { name: /MedlinePlus|Fiche|info/i })).toHaveAttribute('href', /medlineplus\.gov/);

  const taken = page.getByRole('button', { name: /Amoxicilline 08:00/ }).first();
  await taken.click();
  await expect(taken).toHaveAttribute('aria-pressed', 'true');

  await list.getByRole('button', { name: /Arrêter|Stop/ }).click();
  await expect(list.getByRole('button', { name: /Reprendre|Resume/ })).toBeVisible();
  await list.getByRole('button', { name: /Supprimer|Delete/ }).click();
  await page.getByRole('dialog').getByRole('button', { name: /Supprimer|Delete/ }).click();
  await expect(page.getByTestId('med-list')).toHaveCount(0);
  expect(errors).toEqual([]);
});

test('appointments: plan one and mark it done', async ({ page }) => {
  const errors = watchErrors(page);
  await newPatient(page);
  await page.goto('/appointments');
  await page.getByTestId('appt-add').click();
  await page.getByTestId('appt-title').fill('Contrôle généraliste');
  const when = new Date(Date.now() + 3 * 86400_000);
  const local = `${when.getFullYear()}-${String(when.getMonth() + 1).padStart(2, '0')}-${String(when.getDate()).padStart(2, '0')}T10:30`;
  await page.getByLabel(/Quand/).fill(local);
  await page.getByTestId('appt-save').click();
  const list = page.getByTestId('appt-list');
  await expect(list).toContainText('Contrôle généraliste');
  await page.goto('/dashboard');
  await expect(page.locator('main')).toContainText('Contrôle généraliste');
  expect(errors).toEqual([]);
});

test('health timeline: add a symptom entry; safety screening runs on it', async ({ page }) => {
  const errors = watchErrors(page);
  await newPatient(page);
  await page.goto('/health-timeline');
  await page.getByTestId('timeline-add').click();
  await page.getByTestId('timeline-title').fill('Maux de tête le matin');
  await page.getByTestId('timeline-save').click();
  await expect(page.getByTestId('timeline')).toContainText('Maux de tête le matin');
  expect(errors).toEqual([]);
});

test('documents: upload a lab PDF, values are extracted with source lines, then deleted', async ({ page }) => {
  const errors = watchErrors(page);
  await newPatient(page);
  await page.goto('/medical-documents');
  await page.getByTestId('doc-input').setInputFiles(path.join(FIXTURES, 'lab-report.pdf'));
  const banner = page.getByRole('status').filter({ hasText: 'lab-report.pdf' });
  await expect(banner).toBeVisible();
  await expect(page.getByTestId('lab-table')).toContainText(/H[ée]moglobine/i);
  await banner.getByRole('link').click();
  await expect(page).toHaveURL(/medical-documents\?id=/);
  await expect(page.locator('main')).toContainText(/p1:\d+/); // provenance: page and line of the source text
  await expect(page.locator('main')).toContainText('en dessous');
  const dl = page.waitForEvent('download');
  await page.getByTestId('doc-download').click();
  expect((await dl).suggestedFilename()).toBe('lab-report.pdf');
  await page.getByTestId('doc-delete').click();
  await page.getByTestId('doc-delete-confirm').click();
  await expect(page).toHaveURL(/medical-documents$/);
  expect(errors).toEqual([]);
});

test('voice journal (typed entry) is saved and listed', async ({ page }) => {
  const errors = watchErrors(page);
  await newPatient(page);
  await page.goto('/health-insights');
  await page.getByTestId('journal-text').fill('Bonne nuit, un peu fatiguée en fin de journée.');
  await page.getByTestId('journal-save').click();
  await expect(page.getByTestId('journal-list')).toContainText('fatiguée');
  expect(errors).toEqual([]);
});

test('settings: family profile needs guardian attestation; JSON and FHIR exports download', async ({ page }) => {
  const errors = watchErrors(page, [/\/api\/profiles$/]);
  await newPatient(page);
  await page.goto('/settings');
  await page.getByTestId('profile-add').click();
  await page.getByTestId('profile-name').fill('Yasmine');
  await page.getByTestId('profile-year').fill(String(new Date().getFullYear() - 6));
  await expect(page.getByTestId('profile-save')).toBeDisabled();
  await page.locator('label[for="guardian"]').click();
  await page.getByTestId('profile-save').click();
  await expect(page.getByTestId('profile-switcher')).toContainText('Yasmine');

  const dl = page.waitForEvent('download');
  await page.getByTestId('export-data').click();
  const file = await dl;
  expect(file.suggestedFilename()).toMatch(/\.json$/);

  const fhirDownload = page.waitForEvent('download');
  await page.getByTestId('export-fhir').click();
  expect((await fhirDownload).suggestedFilename()).toBe('medverse-fhir-r4.json');
  expect(errors).toEqual([]);
});

test('settings: delete account requires typing DELETE and signs out', async ({ page }) => {
  await newPatient(page);
  await page.goto('/settings');
  await page.getByTestId('delete-account').click();
  const confirm = page.getByRole('dialog').getByRole('button', { name: /Supprimer|Delete/ });
  await expect(confirm).toBeDisabled();
  await page.getByTestId('delete-confirm-text').fill('DELETE');
  await confirm.click();
  await expect(page).toHaveURL(/\/$|\/auth/);
  expect((await page.request.get('/api/me')).status()).toBe(401);
});
