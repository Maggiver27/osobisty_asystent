import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

import { defineConfig, devices } from "@playwright/test";

// Testy uruchamiają prawdziwy backend (python -m asystent) z czystą bazą i zbudowanym panelem (npm run build).
const port = 8798;
const ollamaPort = 8799;
const dataDir = mkdtempSync(join(tmpdir(), "asystent-e2e-"));
const python = process.env.ASYSTENT_PYTHON ?? (process.platform === "win32" ? "python" : resolve("../.venv/bin/python"));

export default defineConfig({
  testDir: "e2e",
  timeout: 30_000,
  workers: 1,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    locale: "pl-PL",
    timezoneId: "Europe/London",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "komputer", use: { ...devices["Desktop Chrome"], viewport: { width: 1672, height: 941 } } },
    { name: "telefon", use: { ...devices["Pixel 7"] } },
  ],
  webServer: [
    // Udawana Ollama: asystent AI w testach ma przewidywalne odpowiedzi.
    {
      command: `"${python}" e2e/fake_ollama.py ${ollamaPort}`,
      url: `http://127.0.0.1:${ollamaPort}/api/tags`,
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      command: `"${python}" -m asystent serve`,
      cwd: "..",
      url: `http://127.0.0.1:${port}/api/health/live`,
      reuseExistingServer: false,
      timeout: 60_000,
      env: { ASYSTENT_DATA_DIR: dataDir, ASYSTENT_PORT: String(port), ASYSTENT_FRONTEND_DIST: resolve("dist"), ASYSTENT_OLLAMA_URL: `http://127.0.0.1:${ollamaPort}` },
    },
  ],
});
