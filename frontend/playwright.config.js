import { defineConfig } from '@playwright/test';

// Runs a separate API (8010), web server (5180) and database, so it never
// touches the development data. Uses the installed Google Chrome.
const API = 'http://127.0.0.1:8010';
const WEB = 'http://localhost:5180';
const env = {
  MONGODB_DB: 'patient_tracker_e2e',
  DEMO_MODE: 'true',
  DEMO_PASSWORD: 'e2e-password',
  PUBLIC_URL_FILE: '/nonexistent', // ignore a real public address while sharing is on
};

export default defineConfig({
  testDir: './e2e',
  timeout: 60000,
  expect: { timeout: 15000 },
  // Scenarios use different patients, so they can share the database in parallel.
  // Three at once overload a computer that is short of memory.
  fullyParallel: true,
  workers: Number(process.env.E2E_WORKERS || 2),
  use: { baseURL: WEB, channel: 'chrome', actionTimeout: 10000, screenshot: 'only-on-failure' },
  webServer: [
    {
      command: '.venv/bin/python -m scripts.seed --without-positions && .venv/bin/uvicorn app.main:create_app --factory --port 8010',
      cwd: '../backend',
      url: `${API}/api/health`,
      env,
    },
    {
      // A built copy: Vite allows only one development server per project.
      command: 'npx vite build --logLevel warn --outDir node_modules/.e2e-dist && npx vite preview --port 5180 --outDir node_modules/.e2e-dist',
      url: WEB,
      env: { VITE_API_TARGET: API },
    },
  ],
});
