import { defineConfig } from '@playwright/test'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const currentDir = path.dirname(fileURLToPath(import.meta.url))
const backendDir = path.resolve(currentDir, '../backend')
const python = path.join(backendDir, '.venv', 'Scripts', 'python.exe')

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.spec.js',
  fullyParallel: false,
  workers: 1,
  timeout: 45_000,
  expect: { timeout: 10_000 },
  reporter: 'list',
  globalSetup: './e2e/global-setup.js',
  globalTeardown: './e2e/global-teardown.js',
  use: {
    baseURL: 'http://127.0.0.1:5174',
    channel: 'msedge',
    headless: true,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  webServer: [
    {
      command: `"${python}" -m uvicorn app.main:app --host 127.0.0.1 --port 8010`,
      cwd: backendDir,
      env: {
        ...process.env,
        DB_NAME: 'campus_venue_test',
        AI_MOCK_MODE: 'true',
      },
      url: 'http://127.0.0.1:8010/api/v1/health',
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 5174 --strictPort',
      cwd: currentDir,
      env: {
        ...process.env,
        VITE_PROXY_TARGET: 'http://127.0.0.1:8010',
      },
      url: 'http://127.0.0.1:5174/login',
      reuseExistingServer: false,
      timeout: 30_000,
    },
  ],
})

