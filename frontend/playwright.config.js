import { defineConfig, devices } from '@playwright/test'
import { resolve } from 'node:path'
import process from 'node:process'

const python = process.env.E2E_PYTHON || resolve('../backend/.venv/Scripts/python.exe')
const launcher = resolve('e2e/backend/jalankan_backend.py')

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.e2e.js',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'e2e/laporan' }], ['json', { outputFile: 'e2e/hasil.json' }]],
  use: {
    baseURL: 'http://localhost:5174',
    locale: 'id-ID',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'desktop', testIgnore: '**/mobile.e2e.js', use: { ...devices['Desktop Chrome'] } },
    { name: 'mobile', testMatch: '**/mobile.e2e.js', use: { ...devices['Pixel 5'], viewport: { width: 390, height: 844 } } },
  ],
  webServer: [
    {
      command: `"${python}" "${launcher}"`,
      url: 'http://localhost:8765/health',
      timeout: 120_000,
      reuseExistingServer: false,
    },
    {
      command: 'npx vite --port 5174 --strictPort',
      url: 'http://localhost:5174',
      timeout: 120_000,
      reuseExistingServer: false,
      env: { VITE_API_URL: 'http://localhost:8765' },
    },
  ],
})
