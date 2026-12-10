import { expect, test } from '@playwright/test';
import { demo, loginAs, newPatient, watchErrors } from './helpers';

test('patient grants and revokes summary-only access; clinician sees only the active summary', async ({ browser, page }) => {
  const clinicianLogin = await page.request.post('/api/auth/login', { data: demo('clinician') });
  expect(clinicianLogin.ok(), await clinicianLogin.text()).toBeTruthy();
  const clinicianMe = await (await page.request.get('/api/me')).json();
  const clinicianId = clinicianMe.user.id as string;
  let verification = await (await page.request.get('/api/me/clinician-verification')).json();
  if (verification.status !== 'admin_approved') {
    if (verification.status !== 'pending_review') {
      const request = await page.request.post('/api/clinician-verification/request', { data: {} });
      expect(request.ok(), await request.text()).toBeTruthy();
    }
    const adminContext = await browser.newContext({ baseURL: 'http://localhost:3100' });
    try {
      const login = await adminContext.request.post('/api/auth/login', { data: demo('admin') });
      expect(login.ok(), await login.text()).toBeTruthy();
      const review = await adminContext.request.post(`/api/admin/clinician-verifications/${clinicianId}/review`, { data: { decision: 'approve' } });
      expect(review.ok(), await review.text()).toBeTruthy();
      verification = await (await page.request.get('/api/me/clinician-verification')).json();
      expect(verification.status).toBe('admin_approved');
    } finally {
      await adminContext.close();
    }
  }

  const patient = await newPatient(page, { name: 'Care Team Patient' });
  const self = patient.me.profiles.find((profile: { relationship: string }) => profile.relationship === 'self');
  expect(self).toBeTruthy();
  const appointmentHandoff = await page.request.post('/api/appointments', {
    data: {
      profile_id: self.id,
      title: 'Patient-requested consultation',
      starts_at: new Date(Date.now() + 2 * 86400_000).toISOString(),
      notes: 'appointment private note',
      handoff_clinician_id: clinicianId,
    },
  });
  expect(appointmentHandoff.ok(), await appointmentHandoff.text()).toBeTruthy();
  const dependentResponse = await page.request.post('/api/profiles', {
    data: { display_name: 'Dependent Profile', relationship: 'child', birth_year: 2018, guardian_attestation: true },
  });
  expect(dependentResponse.ok(), await dependentResponse.text()).toBeTruthy();
  const dependent = await dependentResponse.json();

  const errors = watchErrors(page);
  await page.goto('/care-team');
  const candidates = page.getByTestId('care-candidates');
  await expect(candidates).toBeVisible();
  await expect(candidates).toContainText(clinicianMe.user.display_name);
  const candidateResponse = await page.request.get('/api/care-relationships/clinicians');
  const candidateRows = await candidateResponse.json();
  expect(candidateRows.some((candidate: { id: string }) => candidate.id === clinicianId)).toBe(true);

  await page.getByTestId(`grant-${clinicianId}`).click();
  await expect(page.getByTestId('care-relationships')).toContainText(/Pending clinician response|En attente de réponse du clinicien/);
  await expect(page.getByTestId('care-relationships')).toContainText(/profile summary only|résumé du profil uniquement/);
  const relationshipRows = await (await page.request.get('/api/care-relationships')).json();
  const relationship = relationshipRows.find((row: { id: string; profile_id: string; clinician_id: string; status: string; revoked_at: string | null }) =>
    row.profile_id === self.id && row.clinician_id === clinicianId && row.status === 'pending' && !row.revoked_at,
  );
  expect(relationship).toBeTruthy();

  const requestContext = await browser.newContext({ baseURL: 'http://localhost:3100' });
  try {
    const requestPage = await requestContext.newPage();
    const requestErrors = watchErrors(requestPage);
    await loginAs(requestPage, 'clinician');
    await requestPage.goto('/care-team');
    await requestPage.getByLabel('Language').selectOption('en');
    const requests = requestPage.getByTestId('clinician-care-requests');
    await expect(requests).toContainText('Care Team Patient');
    await requests.getByTestId(`accept-care-request-${relationship.id}`).click();
    await expect(requests).toContainText('No patient connection requests are waiting.');
    await expect(requestPage.getByTestId('active-care-grants')).toContainText('Care Team Patient');
    expect(requestErrors).toEqual([]);
  } finally {
    await requestContext.close();
  }
  await page.reload();
  await page.getByLabel('Language').selectOption('en');
  await expect(page.getByTestId('care-relationships')).toContainText(/Active consent|Autorisation active/);

  await page.getByTestId('profile-switcher').selectOption(dependent.id);
  await expect(page.getByRole('note')).toBeVisible();
  await expect(page.getByRole('note')).toContainText(/guardian authorization|autorisation d’un tuteur/i);
  await expect(page.getByTestId(`grant-${clinicianId}`)).toBeDisabled();
  await expect(page.getByTestId(`grant-${clinicianId}`)).toContainText(/Request connection|Demander une connexion/);
  await expect(page.getByTestId('care-relationships')).toHaveCount(0);
  await page.getByTestId('profile-switcher').selectOption(self.id);
  await expect(page.getByTestId('care-relationships')).toContainText(/Active consent|Autorisation active/);

  const clinicianContext = await browser.newContext({ baseURL: 'http://localhost:3100' });
  try {
    const clinicianPage = await clinicianContext.newPage();
    const clinicianErrors = watchErrors(clinicianPage);
    await loginAs(clinicianPage, 'clinician');
    await clinicianPage.goto('/doctor-portal');
    const appointmentHandoffs = clinicianPage.getByTestId('clinician-appointment-handoffs');
    await expect(appointmentHandoffs).toContainText('Patient-requested consultation');
    await expect(appointmentHandoffs).toContainText('Care Team Patient');
    await expect(appointmentHandoffs).not.toContainText('appointment private note');
    const authorizedPatients = clinicianPage.getByTestId('clinician-authorized-patient-list');
    const patientSearch = clinicianPage.getByTestId('clinician-patient-search');
    await patientSearch.fill('No matching patient');
    await expect(authorizedPatients).toContainText('Aucun patient autorisé ne correspond');
    await patientSearch.fill('Care Team Patient');
    await expect(authorizedPatients).toContainText('Care Team Patient');
    const authorizedPatientLink = authorizedPatients.getByRole('link', { name: 'Care Team Patient' });
    await expect(authorizedPatientLink).toHaveAttribute('href', `/care-team#grant-${relationship.id}`);
    const requestedPaths: string[] = [];
    clinicianPage.on('request', (request) => {
      if (request.method() === 'GET') requestedPaths.push(new URL(request.url()).pathname);
    });
    await authorizedPatientLink.click();
    await expect(clinicianPage).toHaveURL(`/care-team#grant-${relationship.id}`);
    await expect(clinicianPage.locator(`#grant-${relationship.id}`)).toBeInViewport();
    const active = clinicianPage.getByTestId('active-care-grants');
    await expect(active).toBeVisible();
    await expect(active).toContainText(/Active consent|Autorisation active/);
    await expect(active).not.toContainText('No patient'); // an active grant is rendered without requiring report access
    await clinicianPage.getByRole('button', { name: /View profile summary|Voir le résumé du profil/ }).click();
    const summary = clinicianPage.getByRole('region', { name: /Profile summary|Résumé du profil/ });
    await expect(summary.getByText('Care Team Patient')).toBeVisible();
    await expect(summary.getByText(/Birth year|Année de naissance/)).toBeVisible();
    expect(requestedPaths.filter((path) => path.endsWith('/profile-summary'))).toHaveLength(1);
    expect(requestedPaths.some((path) => /\/(reports|consultations|documents|medications|appointments|journal)(\/|$)/.test(path))).toBe(false);

    await page.getByRole('button', { name: /Retirer l’accès|Revoke access/ }).click();
    await expect(page.getByTestId('care-relationships')).toContainText(/Revoked|Révoqué/);
    await clinicianPage.reload();
    await expect(clinicianPage.getByText(/No active patient grants|aucune autorisation active de patient/i)).toBeVisible();

    const invitedPatient = await newPatient(page, { name: 'Email invited patient' });
    await clinicianPage.goto('/doctor-portal');
    await clinicianPage.getByTestId('clinician-patient-email').fill(invitedPatient.email);
    await clinicianPage.getByTestId('clinician-invite-submit').click();
    await expect(clinicianPage.getByTestId('clinician-invite-patient')).toContainText(/If an eligible account exists|Si un compte admissible existe/);

    await page.goto('/care-team');
    const invitations = page.getByTestId('patient-clinician-invitations');
    await expect(invitations).toContainText(clinicianMe.user.display_name);
    const incoming = (await (await page.request.get('/api/care-relationships')).json()).find(
      (row: { initiated_by: string; status: string }) => row.initiated_by === 'clinician' && row.status === 'pending',
    );
    expect(incoming).toBeTruthy();
    await invitations.getByTestId(`accept-clinician-invitation-${incoming.id}`).click();
    await expect(invitations).toContainText(/No clinician invitations are waiting|Aucune invitation de clinicien en attente/);
    await clinicianPage.reload();
    await expect(clinicianPage.getByTestId('clinician-authorized-patient-list')).toContainText('Email invited patient');
    await expect(clinicianPage.getByTestId('clinician-toolkit')).toBeVisible();
    await expect(clinicianPage.getByTestId('clinician-tool-ai')).toBeVisible();
    expect(clinicianErrors).toEqual([]);
  } finally {
    await clinicianContext.close();
  }
  expect(errors).toEqual([]);
});
