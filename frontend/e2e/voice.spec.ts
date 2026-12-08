import { expect, test } from '@playwright/test';
import { avatarStates, newPatient, watchErrors } from './helpers';

/**
 * Real voice input path with a fake microphone that plays backend/tests/fixtures/fr_headache.wav
 * ("J'ai mal à la tête depuis trois jours, surtout le matin."):
 * getUserMedia → AudioWorklet PCM tap → energy VAD → 16 kHz WAV → /api/voice/transcribe (Whisper, local) → consultation turn.
 */
test('spoken French is transcribed locally and answered', async ({ page }) => {
  test.skip(process.env.E2E_STT === 'none', 'server STT disabled for this run');
  const errors = watchErrors(page);
  await newPatient(page, { consents: ['voice'] });
  const status = await (await page.request.get('/api/system/status')).json();
  test.skip(!status.stt.available, 'onnx-asr / Whisper weights not available on this machine');

  await page.goto('/consultation');
  await page.getByTestId('consult-language').selectOption('fr');
  await page.getByRole('tab', { name: 'Voix' }).click();
  await expect(page.getByText('Whisper · onnxruntime (self-hosted)', { exact: false })).toBeVisible();
  await page.getByTestId('begin-consultation').click();

  // after the opener, the microphone opens on its own in voice mode
  await expect(page.getByTestId('mic')).toHaveAttribute('aria-pressed', 'true', { timeout: 45_000 });
  // the fake microphone loops the clip and may open mid-sentence, so wait for a complete utterance
  const patient = page.getByTestId('transcript').locator('[data-role="patient"]').filter({ hasText: /mal à la tête/i }).first();
  await expect(patient).toBeVisible({ timeout: 60_000 });
  await expect(patient.getByLabel('voice')).toBeVisible();
  await expect.poll(() => page.getByTestId('transcript').locator('[data-role="assistant"]').count(), { timeout: 30_000 }).toBeGreaterThanOrEqual(2);
  const states = await avatarStates(page);
  expect(states).toEqual(expect.arrayContaining(['SPEAKING', 'LISTENING', 'PROCESSING']));

  await page.getByTestId('mic').click();
  await expect(page.getByTestId('mic')).toHaveAttribute('aria-pressed', 'false');
  expect(errors).toEqual([]);
});
