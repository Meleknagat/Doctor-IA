import { expect, test } from '@playwright/test';
import { demo, loginAs, newPatient, watchErrors } from './helpers';

test('patient initiates a secure thread, clinician replies, and revocation blocks clinician access', async ({ browser, page }) => {
  const clinicianContext = await browser.newContext({ baseURL: 'http://localhost:3100' });
  const clinicianPage = await clinicianContext.newPage();
  const clinicianLogin = await loginAs(clinicianPage, 'clinician');
  const clinicianId = clinicianLogin.user.id as string;
  const verification = await (await clinicianPage.request.get('/api/me/clinician-verification')).json();
  if (verification.status !== 'admin_approved') {
    if (verification.status !== 'pending_review') {
      const request = await clinicianPage.request.post('/api/clinician-verification/request', { data: {} });
      expect(request.ok(), await request.text()).toBeTruthy();
    }
    const adminContext = await browser.newContext({ baseURL: 'http://localhost:3100' });
    try {
      const adminPage = await adminContext.newPage();
      await loginAs(adminPage, 'admin');
      const reviewed = await adminPage.request.post(
        `/api/admin/clinician-verifications/${clinicianId}/review`,
        { data: { decision: 'approve' } },
      );
      expect(reviewed.ok(), await reviewed.text()).toBeTruthy();
    } finally {
      await adminContext.close();
    }
  }

  try {
    const patient = await newPatient(page, { name: 'Messaging Patient' });
    const profile = patient.me.profiles.find((item: { relationship: string }) => item.relationship === 'self');
    expect(profile).toBeTruthy();
    const errors = watchErrors(page);
    const clinicianErrors = watchErrors(clinicianPage);

    await page.goto('/care-team');
    await page.getByLabel('Language').selectOption('en');
    await page.getByTestId(`grant-${clinicianId}`).click();
    await expect(page.getByTestId('care-relationships')).toContainText('Pending clinician response');
    const relationshipRows = await page.request.get('/api/care-relationships');
    const relationship = (await relationshipRows.json()).find((item: { id: string; profile_id: string; clinician_id: string; status: string; revoked_at: string | null }) =>
      item.profile_id === profile.id && item.clinician_id === clinicianId && item.status === 'pending' && !item.revoked_at,
    );
    expect(relationship).toBeTruthy();

    await clinicianPage.goto('/care-team');
    await clinicianPage.getByLabel('Language').selectOption('en');
    const careRequests = clinicianPage.getByTestId('clinician-care-requests');
    await expect(careRequests).toContainText('Messaging Patient');
    await careRequests.getByTestId(`accept-care-request-${relationship.id}`).click();
    await expect(clinicianPage.getByTestId('active-care-grants')).toContainText('Messaging Patient');

    await page.goto('/messages');
    await page.getByLabel('Language').selectOption('en');
    await page.getByRole('textbox', { name: 'Message' }).fill('Question for my clinician');
    await expect(page.getByRole('button', { name: 'Send message' })).toBeDisabled();
    await page.getByText(/I agree to start a secure message thread/).click();
    await page.getByRole('button', { name: 'Send message' }).click();
    await expect(page.getByTestId('message-thread')).toContainText('Question for my clinician');

    await clinicianPage.goto('/messages');
    await clinicianPage.getByLabel('Language').selectOption('en');
    const conversation = clinicianPage.getByTestId('conversation-list').getByRole('button').first();
    await expect(conversation).toContainText('Messaging Patient');
    await conversation.click();
    await expect(clinicianPage.getByTestId('message-thread')).toContainText('Question for my clinician');
    await clinicianPage.getByRole('textbox', { name: 'Message' }).fill('I received your message');
    await clinicianPage.getByRole('button', { name: 'Send message' }).click();
    await expect(clinicianPage.getByTestId('message-thread')).toContainText('I received your message');

    await page.reload();
    await page.getByLabel('Language').selectOption('en');
    await expect(page.getByTestId('message-thread')).toContainText('I received your message');
    await expect(page.getByTestId('message-thread').getByText('Question for my clinician').locator('..')).toContainText('Read');

    const revoked = await page.request.post(`/api/care-relationships/${relationship.id}/revoke`);
    expect(revoked.ok(), await revoked.text()).toBeTruthy();
    await page.reload();
    await page.getByLabel('Language').selectOption('en');
    await page.getByTestId('conversation-list').getByRole('button').first().click();
    await expect(page.getByTestId('message-thread')).toContainText('read-only');
    await clinicianPage.reload();
    await clinicianPage.getByLabel('Language').selectOption('en');
    await expect(clinicianPage.getByTestId('conversation-empty')).toContainText('No conversations yet.');
    expect(errors).toEqual([]);
    expect(clinicianErrors).toEqual([]);
  } finally {
    await clinicianContext.close();
  }
});
