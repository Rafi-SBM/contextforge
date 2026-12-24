import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  use: { baseURL: "http://localhost:3000", ...devices["Desktop Chrome"] },
  webServer: [
    { command: "cd ../.. && .venv/bin/python -m uvicorn apps.api.main:app --port 8000", url: "http://localhost:8000/health", reuseExistingServer: true },
    { command: "npm run dev", url: "http://localhost:3000", reuseExistingServer: true },
  ],
});
