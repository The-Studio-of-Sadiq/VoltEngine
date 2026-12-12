import { existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "@playwright/test";

const webDir = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(webDir, "../..");

// Prefer the repo .venv interpreter when present (local dev on Windows);
// on CI the package is installed into the runner's Python, so fall back to
// plain `python`/`python3` on PATH.
const venvPython = resolve(
  repoRoot,
  process.platform === "win32" ? ".venv/Scripts/python.exe" : ".venv/bin/python",
);
const apiPython = process.env.VOLTENGINE_PYTHON
  ?? (existsSync(venvPython) ? `"${venvPython}"` : process.platform === "win32" ? "python" : "python3");

/**
 * E2E release gate (remaining_task.md H4): drives the real built web app
 * against the real solver API. Run with `npm run test:e2e` in apps/web.
 * The API and a production preview are started automatically.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://localhost:4173",
    viewport: { width: 1600, height: 950 },
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: `${apiPython} -m voltengine.api.app`,
      cwd: repoRoot,
      url: "http://127.0.0.1:8765/health",
      timeout: 120_000,
      reuseExistingServer: false,
      env: {
        VOLTENGINE_PORT: "8765",
        VOLTENGINE_STANDARDS: "standards",
      },
    },
    {
      command: "npm run build && npm run preview -- --port 4173 --strictPort",
      cwd: webDir,
      url: "http://localhost:4173",
      timeout: 180_000,
      reuseExistingServer: false,
    },
  ],
});
