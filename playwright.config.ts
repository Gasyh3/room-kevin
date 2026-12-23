import { existsSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { defineConfig, devices } from "@playwright/test";

// Autre port que dev et start : les tests passent même si le site est ouvert à côté.
const PORT = 3011;

// Bibliothèques système de Chromium installées sans droits d'administrateur sur le poste de Kévin (voir labs/c09).
const libs = join(homedir(), ".cache/ms-playwright/libs-systeme/usr/lib/x86_64-linux-gnu");
const env: Record<string, string> = {};
for (const [cle, valeur] of Object.entries(process.env)) if (valeur !== undefined) env[cle] = valeur;
if (existsSync(libs)) env.LD_LIBRARY_PATH = [libs, env.LD_LIBRARY_PATH].filter(Boolean).join(":");

export default defineConfig({
  testDir: "tests/site",
  fullyParallel: true,
  workers: 4,
  timeout: 90_000,
  reporter: "list",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: `http://localhost:${PORT}`,
    launchOptions: {
      env,
      // Pas de carte graphique ici : WebGL calculé par le processeur (SwiftShader).
      args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
    },
  },
  projects: [
    // Petite fenêtre : poses, réseau et CSP n'en dépendent pas, et le rendu logiciel est bien plus rapide.
    { name: "site", testMatch: "*.spec.ts", use: { viewport: { width: 480, height: 270 } } },
    { name: "captures", testMatch: "captures.ts" },
  ],
  webServer: {
    command: `npm run build && npx next start -p ${PORT}`,
    url: `http://localhost:${PORT}`,
    timeout: 180_000,
    reuseExistingServer: false,
  },
});
