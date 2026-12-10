import { expect, test } from '@playwright/test';
import { loginAs, newPatient, watchErrors } from './helpers';

test('patient-authorized prescription moves from clinician to pharmacy and medication record', async ({ browser, page }) => {
  const patientErrors = watchErrors(page);
  const patient = await newPatient(page, { name: 'Prescription workflow patient', locale: 'en' });
  const profile = patient.me.profiles.find((item: { relationship: string }) => item.relationship === 'self');
  expect(profile).toBeTruthy();

  const clinicianContext = await browser.newContext({ baseURL: 'http://localhost:3100' });
  const pharmacyContext = await browser.newContext({ baseURL: 'http://localhost:3100' });
  const adminContext = await browser.newContext({ baseURL: 'http://localhost:3100' });
  try {
    const clinicianPage = await clinicianContext.newPage();
    const pharmacyPage = await pharmacyContext.newPage();
    const adminPage = await adminContext.newPage();
    const clinicianErrors = watchErrors(clinicianPage);
    const pharmacyErrors = watchErrors(pharmacyPage);

    const clinicianMe = await loginAs(clinicianPage, 'clinician');
    let verification = await (await clinicianPage.request.get('/api/me/clinician-verification')).json();
    if (verification.status !== 'admin_approved') {
      if (verification.status !== 'pending_review') {
        const request = await clinicianPage.request.post('/api/clinician-verification/request', { data: {} });
        expect(request.ok(), await request.text()).toBeTruthy();
      }
      await loginAs(adminPage, 'admin');
      const approval = await adminPage.request.post(
        `/api/admin/clinician-verifications/${clinicianMe.user.id}/review`,
        { data: { decision: 'approve' } },
      );
      expect(approval.ok(), await approval.text()).toBeTruthy();
      verification = await (await clinicianPage.request.get('/api/me/clinician-verification')).json();
      expect(verification.status).toBe('admin_approved');
    }

    const connection = await page.request.post('/api/care-relationships', {
      data: { profile_id: profile.id, clinician_id: clinicianMe.user.id },
    });
    expect(connection.ok(), await connection.text()).toBeTruthy();
    const accepted = await clinicianPage.request.post(
      `/api/clinician/care-relationships/${(await connection.json()).id}/respond`,
      { data: { decision: 'accept' } },
    );
    expect(accepted.ok(), await accepted.text()).toBeTruthy();

    const email = `rx-pharmacy-${Date.now()}@e2e.local`;
    const password = `Pharmacy-${Date.now()}-Pass`;
    const pharmacyRegistration = await pharmacyPage.request.post('/api/auth/register', {
      data: {
        email,
        password,
        display_name: 'Prescription pharmacy',
        role: 'pharmacy',
        organization_name: `E2E Prescription Pharmacy ${Date.now()}`,
      },
    });
    expect(pharmacyRegistration.ok(), await pharmacyRegistration.text()).toBeTruthy();
    const organizations = await (await pharmacyPage.request.get('/api/me/organizations')).json();
    const organization = organizations[0];
    expect(organization.review_state).toBe('active');
    const stock = await pharmacyPage.request.post('/api/pharmacy/inventory', {
      data: {
        organization_id: organization.id,
        name: 'E2E test tablets',
        strength: '5 mg',
        quantity_on_hand: 8,
      },
    });
    expect(stock.ok(), await stock.text()).toBeTruthy();

    await clinicianPage.goto('/doctor-portal');
    await clinicianPage.getByLabel('Language').selectOption('en');
    await clinicianPage.getByTestId(`clinician-patient-file-${profile.id}`).click();
    const form = clinicianPage.getByTestId('clinician-prescription-create-form');
    await form.locator('select').selectOption(organization.id);
    await form.getByTestId('clinician-prescription-name').fill('E2E test tablets');
    await form.getByTestId('clinician-prescription-strength').fill('5 mg');
    await form.getByTestId('clinician-prescription-form').fill('tablet');
    await form.getByTestId('clinician-prescription-dosage').fill('1 tablet');
    await form.getByTestId('clinician-prescription-route').fill('oral');
    await form.getByTestId('clinician-prescription-frequency').fill('once daily');
    await form.getByTestId('clinician-prescription-duration').fill('5 days');
    await form.locator('input[type="number"]').fill('5');
    await form.getByRole('button', { name: 'Send for patient authorization' }).click();
    await expect(clinicianPage.getByTestId('clinician-prescriptions')).toContainText('awaiting patient authorization');

    await page.goto('/dashboard');
    const patientOrders = page.getByTestId('patient-prescriptions');
    await expect(patientOrders).toContainText('E2E test tablets');
    await expect(patientOrders.getByRole('button', { name: 'Authorize and send to pharmacy' })).toBeVisible();
    await patientOrders.getByRole('button', { name: 'Authorize and send to pharmacy' }).click();
    await expect(patientOrders).toContainText('sent');

    await pharmacyPage.goto('/pharmacy-portal');
    await pharmacyPage.getByLabel('Language').selectOption('en');
    const orders = pharmacyPage.getByTestId('pharmacy-prescriptions');
    await expect(orders).toContainText('E2E test tablets');
    await orders.getByRole('button', { name: /E2E test tablets/ }).click();
    await orders.getByRole('button', { name: 'Accept order' }).click();
    await orders.getByRole('button', { name: 'Record dispensing' }).click();
    await expect(orders).toContainText('dispensed');
    await expect(pharmacyPage.getByTestId(/^pharmacy-item-/)).toContainText('3');

    await orders.getByLabel('Secure order message').fill('Your order has been dispensed.');
    await orders.getByRole('button', { name: 'Send message' }).click();
    await page.reload();
    await expect(page.getByTestId('patient-prescriptions')).toContainText('Your order has been dispensed.');
    await expect(page.getByTestId('patient-prescriptions')).toContainText('dispensed');
    await page.goto('/medications');
    await expect(page.getByTestId('med-list')).toContainText('Recorded as dispensed');

    expect(patientErrors).toEqual([]);
    expect(clinicianErrors).toEqual([]);
    expect(pharmacyErrors).toEqual([]);
  } finally {
    await clinicianContext.close();
    await pharmacyContext.close();
    await adminContext.close();
  }
});
