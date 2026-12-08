import { defineConfig } from "@playwright/test";

// The end-to-end tests run their own backend and dashboard, with a database of
// their own seeded fresh each run, so they never touch the dev database.
export default defineConfig({
  testDir: "e2e",
  outputDir: "e2e/test-results",
  reporter: "list",
  use: { baseURL: "http://localhost:5174" },
  webServer: [
    {
      command:
        "uv run -m backend.seed && uv run -m uvicorn backend.main:app --port 8001",
      url: "http://127.0.0.1:8001/api/health",
      env: { UNDERCOVER_DB: "e2e/undercover.db" },
      reuseExistingServer: false,
    },
    {
      command: "npx vite dashboard --port 5174 --strictPort",
      url: "http://localhost:5174",
      env: { UNDERCOVER_BACKEND: "http://127.0.0.1:8001" },
      reuseExistingServer: false,
    },
  ],
});
