import { defineConfig } from "@playwright/test"
import { tmpdir } from "node:os"
import { join, resolve } from "node:path"
import { randomUUID } from "node:crypto"

const root = resolve(import.meta.dirname, "..")
const backendDirectory = join(root, "backend")
const frontendDirectory = import.meta.dirname

const testOwnerToken =
  "cole-ai-e2e-owner-token-2026-isolated-test-only"

const testDatabase = join(
  tmpdir(),
  `cole-ai-e2e-${randomUUID()}.db`,
)

export default defineConfig({
  testDir: "./e2e",

  fullyParallel: false,

  forbidOnly: Boolean(process.env.CI),

  retries: 0,

  workers: 1,

  reporter: "list",

  timeout: 30000,

  expect: {
    timeout: 10000,
  },

 use: {
  baseURL: "http://127.0.0.1:5173",
  browserName: "chromium",
  channel: "chrome",
  headless: true,
  trace: "retain-on-failure",
  screenshot: "only-on-failure",
},

  webServer: [
    {
      command:
        "python -m uvicorn app.main:app --host 127.0.0.1 --port 8000",
      cwd: backendDirectory,
      url: "http://127.0.0.1:8000/health",
      reuseExistingServer: false,
      timeout: 120000,
      env: {
        ...process.env,
        COLE_OWNER_API_TOKEN: testOwnerToken,
        COLE_DATABASE_PATH: testDatabase,
        COLE_ENVIRONMENT: "test",
        COLE_CORS_ORIGINS: "http://127.0.0.1:5173",
      },
    },
    {
      command:
        "npm run dev -- --host 127.0.0.1 --port 5173 --strictPort",
      cwd: frontendDirectory,
      url: "http://127.0.0.1:5173",
      reuseExistingServer: false,
      timeout: 120000,
      env: {
        ...process.env,
        VITE_API_BASE_URL: "http://127.0.0.1:8000",
      },
    },
  ],
})
