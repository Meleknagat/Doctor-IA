import { expect, test } from '@playwright/test';
import { avatarStates, loginAs, newPatient, watchErrors } from './helpers';

test('landing: the live avatar speaks with lip sync', async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto('/');
  await expect(page.getByTestId('clinic-canvas').or(page.getByTestId('voice-presence')).first()).toBeVisible();
  await page.getByTestId('hear-nour').click();
  await expect.poll(() => avatarStates(page), { timeout: 20_000 }).toContain('SPEAKING');
  // visemes are driven while speaking (performance channel carries non-zero mouth shapes)
  await expect.poll(() => page.evaluate(() => {
    const w = window as unknown as { __mvAvatar?: { channel: { visemes: Record<string, number> } } };
    return Object.values(w.__mvAvatar?.channel.visemes ?? {}).some((v) => v > 0.05);
  }), { timeout: 10_000 }).toBe(true);
  expect(errors).toEqual([]);
});

test('text consultation → assessment → report → share → clinician review → revoke', async ({ page, browser }) => {
  const errors = watchErrors(page);
  await newPatient(page, { consents: ['sharing'] });
  await page.goto('/consultation');
  await page.getByTestId('persona-nour').click();
  await page.getByTestId('consult-language').selectOption('fr');
  await page.getByTestId('begin-consultation').click();

  // cinematic transition, then the opener (not-a-doctor disclosure) is spoken
  await expect(page).toHaveURL(/consultation\?id=/);
  const transcript = page.getByTestId('transcript');
  await expect(transcript).toContainText(/pas médecin|pas un médecin/i);
  await expect.poll(() => avatarStates(page), { timeout: 30_000 }).toContain('SPEAKING');

  await page.getByTestId('consult-input').fill("J'ai de la toux depuis 4 jours");
  await page.getByTestId('consult-send').click();
  await expect(transcript.locator('[data-role="patient"]')).toHaveCount(1);
  await expect(transcript.locator('[data-role="assistant"]')).toHaveCount(2);
  expect(await avatarStates(page)).toContain('PROCESSING');

  // answer the next screening question negatively, then finish early
  await page.getByTestId('consult-input').fill('Non, rien de tout cela');
  await page.getByTestId('consult-send').click();
  await expect(transcript.locator('[data-role="patient"]')).toHaveCount(2);
  await expect(page.getByTestId('safety-takeover')).toHaveCount(0);
  await expect(page.getByTestId('consult-finish')).toBeEnabled({ timeout: 20_000 });
  await page.getByTestId('consult-finish').click();
  await expect(page.getByTestId('assessment')).toBeVisible();
  await expect(page.getByTestId('assessment')).toContainText(/MedlinePlus/i); // attributed education source

  await page.getByTestId('create-report').click();
  await expect(page).toHaveURL(/reports\?id=/);
  const reportId = new URL(page.url()).searchParams.get('id')!;

  const dl = page.waitForEvent('download');
  await page.getByTestId('report-pdf').click();
  expect((await dl).suggestedFilename()).toMatch(/\.pdf$/);

  // share with the demo clinician
  const clinicians = await (await page.request.get('/api/clinicians')).json();
  const sana = clinicians.find((c: { display_name: string }) => /Sana/.test(c.display_name));
  await page.getByTestId('report-share').click();
  await page.getByTestId('share-clinician').selectOption(sana.id);
  await page.getByTestId('share-confirm').click();
  await expect(page.getByTestId('revoke-share')).toBeVisible();

  // clinician reviews in a separate browser session
  const ctx = await browser.newContext();
  const doc = await ctx.newPage();
  const docErrors = watchErrors(doc);
  await loginAs(doc, 'clinician');
  await doc.goto('/doctor-portal');
  await expect(doc.getByTestId(`clinician-report-select-${reportId}`)).toBeVisible();
  await doc.getByTestId(`clinician-report-select-${reportId}`).click();
  for (const tool of ['clinician-tool-ai', 'clinician-tool-triage', 'clinician-tool-findings', 'clinician-tool-history', 'clinician-tool-medications', 'clinician-tool-gaps', 'clinician-tool-sources']) {
    await expect(doc.getByTestId(tool)).toBeVisible();
  }
  await doc.goto('/clinical-review');
  await expect(doc.getByTestId('review-queue')).toBeVisible();
  await doc.goto(`/clinical-review?report=${reportId}`);
  await doc.getByTestId('review-approve').click();
  await expect(doc.getByText(/commentaire|comment/i).first()).toBeVisible(); // comments are required
  await doc.getByTestId('review-comments').fill('Cohérent avec les éléments rapportés. Consultation de suivi si fièvre.');
  await doc.getByTestId('review-approve').click();
  await expect(doc.getByTestId('review-history')).toContainText(/review|approve/i);
  expect(docErrors.filter((e) => !/^422 POST \/api\/review/.test(e))).toEqual([]);

  // patient sees the decision, then revokes access
  await page.reload();
  await expect(page.locator('main')).toContainText(/approuv|approved/i);
  await page.getByTestId('revoke-share').click();
  await expect(page.getByTestId('revoke-share')).toHaveCount(0);
  expect((await doc.request.get(`/api/reports/${reportId}`)).status()).toBe(404);
  await ctx.close();
  expect(errors).toEqual([]);
});

test('GastroAI guided interview creates a MEDVERSE report automatically', async ({ page }) => {
  const errors = watchErrors(page);
  await newPatient(page);
  await page.goto('/gastroai');
  await page.getByTestId('gastroai-guided-consultation').click();
  await expect(page).toHaveURL(/consultation\?flow=gastroai/);
  await page.getByTestId('consult-language').selectOption('fr');
  await page.getByTestId('begin-consultation').click();
  await expect(page).toHaveURL(/consultation\?id=.*flow=gastroai/);

  const transcript = page.getByTestId('transcript');
  await expect(transcript).toContainText(/pas un médecin/i);
  await page.getByTestId('consult-input').fill("J'ai mal au ventre depuis hier");
  await page.getByTestId('consult-send').click();
  await expect(transcript.locator('[data-role="assistant"]')).toHaveCount(2);
  await page.getByTestId('consult-input').fill("c'est tout");
  await page.getByTestId('consult-send').click();
  await expect(page).toHaveURL(/reports\?id=/, { timeout: 30_000 });

  const reportId = new URL(page.url()).searchParams.get('id')!;
  const reportResponse = await page.request.get(`/api/reports/${reportId}`);
  expect(reportResponse.status()).toBe(200);
  const report = await reportResponse.json();
  expect(report.content.assessment.hypotheses_status).toBe('not_validated');
  const consultationResponse = await page.request.get(`/api/consultations/${report.consultation_id}`);
  expect(consultationResponse.status()).toBe(200);
  const consultation = await consultationResponse.json();
  expect(consultation.frame.question_limit).toBe(10);
  expect(consultation.frame.guided_report).toBe(true);
  expect(errors).toEqual([]);
});

test('red-flag input triggers the full-screen safety takeover with verified numbers', async ({ page }) => {
  await newPatient(page);
  await page.goto('/consultation');
  await page.getByTestId('consult-language').selectOption('fr');
  await page.getByTestId('begin-consultation').click();
  await expect(page.getByTestId('transcript')).toContainText(/médecin/i);
  await page.getByTestId('consult-input').fill("je n'arrive pas à respirer et j'ai les lèvres bleues");
  await page.getByTestId('consult-send').click();
  const takeover = page.getByTestId('safety-takeover');
  await expect(takeover).toBeVisible();
  await expect(takeover.locator('a[href^="tel:"]').first()).toHaveAttribute('href', 'tel:190');
  await page.keyboard.press('Escape'); // cannot be dismissed without acknowledging
  await expect(takeover).toBeVisible();
  await page.getByTestId('safety-ack').click();
  await expect(takeover).toBeHidden();
  await expect(page.getByTestId('consult-input')).toHaveCount(0); // consultation halted
  await expect(page.getByTestId('create-report')).toBeVisible();
});

test('symptom checker runs a short interview', async ({ page }) => {
  const errors = watchErrors(page);
  await newPatient(page);
  await page.goto('/symptom-checker');
  await page.getByTestId('sc-complaint').fill('mal de gorge');
  await page.getByTestId('sc-start').click();
  await expect(page.getByTestId('compact-transcript')).toContainText(/\?/);
  await expect(page.getByTestId('compact-transcript').locator('[data-role="patient"]').first()).toContainText('mal de gorge');
  await page.getByTestId('compact-input').fill('depuis 2 jours, pas de fièvre');
  await page.getByTestId('compact-input').press('Enter');
  await expect(page.getByTestId('compact-transcript').locator('[data-role="patient"]')).toHaveCount(2);
  expect(errors).toEqual([]);
});

test('body map: 2D region selection starts a consultation about it', async ({ page }) => {
  const errors = watchErrors(page);
  await newPatient(page);
  await page.goto('/body-map');
  await page.getByRole('tab').nth(1).click(); // 2D map (accessible)
  await page.locator('[data-region="chest"]').first().click();
  await expect(page.getByTestId('selected-regions')).not.toBeEmpty();
  await page.getByTestId('bodymap-go').click();
  await expect(page).toHaveURL(/consultation\?id=/);
  await expect(page.getByTestId('transcript').locator('[data-role="patient"]')).toHaveCount(1);
  expect(errors).toEqual([]);
});

test('patient dashboard starts a focused consultation from its body map', async ({ page }) => {
  const errors = watchErrors(page);
  await newPatient(page);
  await page.goto('/dashboard');
  await expect(page.getByTestId('patient-dashboard')).toBeVisible();
  const start = page.getByTestId('dashboard-map-start');
  await expect(start).toBeDisabled();
  await page.locator('[data-region="chest"]').first().click();
  await expect(page.getByTestId('dashboard-selected-regions')).not.toBeEmpty();
  await expect(start).toBeEnabled();
  await start.click();
  await expect(page).toHaveURL(/consultation\?id=/);
  await expect(page.getByTestId('transcript').locator('[data-role="patient"]')).toHaveCount(1);
  expect(errors).toEqual([]);
});

test('3D anatomy viewer renders', async ({ page }) => {
  await newPatient(page);
  const atlasResponse = page.waitForResponse((response) => response.url().endsWith('/bodyparts3d-atlas.glb'));
  await page.goto('/body-map');
  await expect(page.getByTestId('anatomy-canvas').locator('canvas')).toBeVisible();
  expect((await atlasResponse).ok()).toBeTruthy();
  await expect(page.getByTestId('anatomy-map')).toHaveAttribute('data-atlas-loaded', 'true');
  const canvas = await page.getByTestId('anatomy-canvas').locator('canvas').boundingBox();
  if (!canvas) throw new Error('The 3D anatomy canvas has no visible bounds.');
  await page.mouse.click(canvas.x + canvas.width / 2, canvas.y + canvas.height * 0.44);
  await expect(page.getByTestId('selected-regions')).not.toBeEmpty();
  const chest = page.locator('[data-testid="anatomy-map-region-list"] [data-region="chest"]');
  await expect(chest).toBeVisible();
  const organs = page.locator('[data-testid="anatomy-layer-list"] [data-layer="organs"]');
  await organs.click();
  await expect(page.getByTestId('anatomy-map')).toHaveAttribute('data-atlas-layer', 'organs');
  await expect(organs).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('[data-testid="anatomy-layer-list"] [data-layer="all"]')).toHaveAttribute('aria-pressed', 'false');
  await chest.click();
  await expect(chest).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('a[href="https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html"]')).toBeVisible();
});
