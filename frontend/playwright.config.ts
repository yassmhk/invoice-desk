import { defineConfig, devices } from "@playwright/test";

const port = 8010;
const key = "e2e-key-e2e-key-e2e";

export default defineConfig({
  testDir: "e2e",
  // The tests share one database, so they run in order.
  workers: 1,
  forbidOnly: Boolean(process.env.CI),
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: `http://localhost:${port}`,
    trace: "retain-on-failure",
    launchOptions: { executablePath: process.env.CHROMIUM_PATH },
  },
  metadata: { key },
  projects: [
    { name: "desktop", use: devices["Desktop Chrome"] },
    { name: "phone", use: devices["Pixel 7"], grep: /@phone/ },
  ],
  webServer: {
    // The built web app served by the real API. The database is emptied first.
    command: [
      "uv run alembic downgrade base",
      "uv run alembic upgrade head",
      `uv run uvicorn --factory invoice_desk.api:create_app --port ${port}`,
    ].join(" && "),
    cwd: "../backend",
    url: `http://localhost:${port}/health`,
    env: {
      API_KEY: key,
      STATIC_DIR: "../frontend/dist",
      DATABASE_URL:
        process.env.E2E_DATABASE_URL ??
        "postgresql+psycopg://postgres@localhost:5433/invoice_desk_e2e",
    },
  },
});
