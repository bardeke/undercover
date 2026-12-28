import { defineConfig } from "@playwright/test";

// The tests start their own backend, on a freshly seeded database, and their own
// dashboard, so they never touch the queue that `npm run dev` serves.
export default defineConfig({
  testDir: "e2e",
  outputDir: "e2e/test-results",
  reporter: "list",
  use: { baseURL: "http://localhost:5174" },
  // Starting a run sends every claim in progress back to the queue, so the
  // test that starts runs goes first, before the tests that start claims.
  projects: [
    { name: "runs", testMatch: "run.spec.ts" },
    { name: "claims", testIgnore: "run.spec.ts", dependencies: ["runs"] },
  ],
  webServer: [
    {
      command:
        "uv run -m backend.seed && uv run -m uvicorn backend.main:app --port 8001",
      url: "http://127.0.0.1:8001/api/health",
      env: { UNDERCOVER_DB: "e2e/.data/undercover.db" },
    },
    {
      command: "npx vite dashboard --port 5174 --strictPort",
      url: "http://localhost:5174",
      env: { BACKEND_URL: "http://127.0.0.1:8001" },
    },
  ],
});
