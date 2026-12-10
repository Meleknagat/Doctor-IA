import { expect, test } from '@playwright/test';
import { loginAs, newPatient, watchErrors } from './helpers';

test('patient requests an organization and admin performs internal review', async ({ browser, page }) => {
  const organizationName = `E2E Clinic ${Date.now()}`;
  await newPatient(page, { name: 'Organization requester' });
  const patientErrors = watchErrors(page);

  await page.goto('/organizations');
  await page.getByLabel('Language').selectOption('en');
  await page.getByLabel('Organization name').fill(organizationName);
  await page.getByLabel('Organization type').selectOption('clinic');
  await page.getByRole('button', { name: 'Submit request' }).click();
  await expect(page.getByText('Organization request submitted')).toBeVisible();
  const patientOrganizations = page.getByTestId('my-organizations');
  await expect(patientOrganizations).toContainText(organizationName);
  await expect(patientOrganizations).toContainText('Pending internal review');

  const adminContext = await browser.newContext({ baseURL: 'http://localhost:3100' });
  try {
    const adminPage = await adminContext.newPage();
    const adminErrors = watchErrors(adminPage);
    await loginAs(adminPage, 'admin');
    await adminPage.goto('/admin');
    await adminPage.getByLabel('Language').selectOption('en');
    await adminPage.getByRole('tab', { name: 'Organizations' }).click();
    const request = adminPage.locator('[data-testid^="organization-"]').filter({ hasText: organizationName });
    await expect(request).toBeVisible();
    await request.getByRole('button', { name: 'Request information' }).click();
    await request.getByTestId('organization-information-request').fill('Please provide the clinic registration details.');
    await request.locator('form').getByRole('button', { name: 'Request information' }).click();
    await expect(request).toContainText('Information requested');
    await expect(request.getByTestId('organization-review-messages')).toContainText('Please provide the clinic registration details.');
    await expect(adminPage.getByText('Please provide the clinic registration details.')).toHaveCount(1);

    await page.reload();
    await page.getByLabel('Language').selectOption('en');
    const patientOrganization = page.locator('[data-testid^="my-organization-"]').filter({ hasText: organizationName });
    await expect(patientOrganization).toContainText('Information requested');
    await expect(patientOrganization.getByTestId('organization-review-messages')).toContainText('Please provide the clinic registration details.');
    await patientOrganization.getByTestId('organization-information-response').fill('The clinic is registered in the test registry.');
    await patientOrganization.getByRole('button', { name: 'Send response' }).click();
    await expect(patientOrganization).toContainText('Pending internal review');
    await expect(patientOrganization.getByRole('button', { name: 'Hide conversation' })).toBeVisible();
    await expect(patientOrganization.getByTestId('organization-review-messages')).toContainText('The clinic is registered in the test registry.');

    await adminPage.reload();
    await adminPage.getByLabel('Language').selectOption('en');
    await adminPage.getByRole('tab', { name: 'Organizations' }).click();
    await expect(request).toContainText('Pending internal review');
    await request.getByRole('button', { name: 'Review conversation' }).click();
    await expect(request.getByTestId('organization-review-messages')).toContainText('The clinic is registered in the test registry.');
    await request.getByRole('button', { name: 'Approve' }).click();
    await expect(request).toContainText('Internally approved');
    expect(adminErrors).toEqual([]);
  } finally {
    await adminContext.close();
  }

  await page.reload();
  await page.getByLabel('Language').selectOption('en');
  await expect(page.getByTestId('my-organizations')).toContainText('Internally approved');
  expect(patientErrors).toEqual([]);
});

test('patient cannot enter the pharmacy workspace for a pharmacy request', async ({ page }) => {
  await newPatient(page, { name: 'Pharmacy requester' });
  const errors = watchErrors(page);
  const organizationName = `E2E Pharmacy ${Date.now()}`;

  await page.goto('/organizations');
  await page.getByLabel('Language').selectOption('en');
  await page.getByLabel('Organization name').fill(organizationName);
  await page.getByLabel('Organization type').selectOption('pharmacy');
  await page.getByRole('button', { name: 'Submit request' }).click();
  await expect(page.getByTestId('my-organizations')).toContainText(organizationName);
  await expect(page.getByRole('link', { name: 'Open pharmacy workspace' })).toHaveCount(0);
  await page.goto('/pharmacy-portal');
  await expect(page).not.toHaveURL(/\/pharmacy-portal$/);
  expect(errors).toEqual([]);
});
