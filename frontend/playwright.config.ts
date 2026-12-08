import { defineConfig, devices } from '@playwright/test';
import path from 'node:path';

/**
 * End-to-end tests run against an isolated stack, never the dev database:
 *  · API on :8100 with its own SQLite file, re-seeded with synthetic demo data on every run
 *  · Next dev on :3100 with its own build dir, proxying /api to :8100
 * Browser: the system's Microsoft Edge (channel "msedge"), so no browser download is needed.
 * Set E2E_CHANNEL=chromium after `npx playwright install chromium` to use the bundled build instead.
 */
const ROOT = path.resolve(__dirname, '..');
const BACKEND = path.join(ROOT, 'backend');
const PY = path.join(BACKEND, process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python');
const E2E_DATA = path.join(BACKEND, '.data', 'e2e');
const FIXTURE_WAV = path.join(BACKEND, 'tests', 'fixtures', 'fr_headache.wav');
// E2E_PROD=1 runs the suite against a production build (next build with NEXT_DIST_DIR=.next-prod), CSP included
const PROD = !!process.env.E2E_PROD;
const channel = process.env.E2E_CHANNEL === 'chromium' ? undefined : (process.env.E2E_CHANNEL || 'msedge');

export default defineConfig({
  testDir: './e2e',
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'e2e-report' }]],
  outputDir: 'e2e-results',
  use: {
    baseURL: 'http://localhost:3100',
    channel,
    locale: 'fr-FR',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    // WebGL in headless mode via SwiftShader, so the 3D clinic actually renders under test
    launchOptions: { args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--autoplay-policy=no-user-gesture-required'] },
  },
  projects: [
    { name: 'desktop', testIgnore: /(mobile|voice)\.spec\.ts/, use: { ...devices['Desktop Chrome'], channel, viewport: { width: 1440, height: 900 } } },
    { name: 'mobile', testMatch: /mobile\.spec\.ts/, use: { ...devices['Pixel 7'], channel } },
    {
      // Fake microphone fed with a French WAV: exercises getUserMedia → VAD → WAV → /api/voice/transcribe → turn
      name: 'voice', testMatch: /voice\.spec\.ts/,
      use: {
        ...devices['Desktop Chrome'], channel, viewport: { width: 1440, height: 900 }, permissions: ['microphone'],
        launchOptions: { args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${FIXTURE_WAV}`, '--autoplay-policy=no-user-gesture-required', '--enable-unsafe-swiftshader', '--use-angle=swiftshader'] },
      },
    },
  ],
  webServer: [
    {
      command: `"${PY}" -m app.seed --reset && "${PY}" -m uvicorn app.main:app --host 127.0.0.1 --port 8100`,
      cwd: BACKEND,
      url: 'http://127.0.0.1:8100/api/health',
      timeout: 180_000,
      reuseExistingServer: !process.env.CI,
      env: {
        DATABASE_URL: `sqlite:///${path.join(E2E_DATA, 'e2e.db').replace(/\\/g, '/')}`,
        STORAGE_DIR: path.join(E2E_DATA, 'storage'),
        DATA_MODE: 'synthetic',
        RATE_LIMIT_PER_MINUTE: '100000',
        AUTH_RATE_LIMIT_PER_MINUTE: '100000',
        STT_PROVIDER: process.env.E2E_STT ?? 'onnx_whisper',
        LLM_PROVIDER: 'none',
        HF_HUB_DISABLE_SYMLINKS_WARNING: '1',
      },
    },
    {
      command: PROD
        ? 'node scripts/prepare-standalone.mjs && node .next-prod/standalone/server.js'
        : 'node node_modules/next/dist/bin/next dev -p 3100',
      cwd: __dirname,
      url: 'http://localhost:3100',
      timeout: 180_000,
      reuseExistingServer: !process.env.CI,
      env: {
        NEXT_DIST_DIR: PROD ? '.next-prod' : '.next-e2e',
        BACKEND_URL: 'http://127.0.0.1:8100',
        NEXT_TELEMETRY_DISABLED: '1',
        ...(PROD ? { PORT: '3100', HOSTNAME: '127.0.0.1' } : {}),
      },
    },
  ],
});
