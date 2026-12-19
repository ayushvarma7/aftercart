import { defineConfig, devices } from '@playwright/test'

const PY = process.env.TME_PY ?? '../.venv/bin/python'
const API_PORT = process.env.TME_API_PORT ?? '8000'

export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['github'], ['html', { open: 'never' }]] : 'list',
  use: { baseURL: 'http://127.0.0.1:4173', trace: 'retain-on-failure' },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'mobile', use: { ...devices['Pixel 7'] } },
  ],
  webServer: [
    {
      command: `${PY} -m uvicorn tme_server.main:build_app --factory --port ${API_PORT} --app-dir ../backend/src`,
      url: `http://127.0.0.1:${API_PORT}/v1/health`,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
      env: { TME_DB: process.env.TME_E2E_DB ?? '/tmp/tme-e2e.db' },
    },
    {
      command: 'python3 -m http.server 8090 --bind 127.0.0.1 --directory ../examples/static-store',
      url: 'http://127.0.0.1:8090/index.html',
      reuseExistingServer: !process.env.CI,
    },
    {
      command: 'npm run build && npm run preview',
      env: { TME_API: `http://127.0.0.1:${API_PORT}` },
      url: 'http://127.0.0.1:4173',
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
  ],
})
