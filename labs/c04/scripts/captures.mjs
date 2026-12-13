// captures.mjs — C04 : 12 captures de la page de test (A/B × JOUR/CRÉPUSCULE/NUIT × coque/post-traitement),
// 1280 × 800, puis planche récapitulative. Sortie : assets-3d/apercus/c04/ (PNG ≤ 600 Ko chacun).
//
// Usage (depuis labs/c04, après `npm run glb && npm run build`) : npm run captures
// Lance lui-même `vite preview` sur le port 4173 et l'arrête à la fin.
//
// Chromium sans écran n'a pas de GPU : WebGL logiciel (SwiftShader). Les images/s relevées ici ne disent rien
// des performances réelles (mesure à faire par Kévin sur son PC). Bibliothèques système manquantes : même
// procédure que les projets frères (dossier ~/.cache/ms-playwright/libs-systeme).

import { spawn } from "node:child_process";
import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import sharp from "sharp";

const ici = resolve(fileURLToPath(new URL("..", import.meta.url)));
const DOSSIER = resolve(ici, "../../assets-3d/apercus/c04");
const MESURES = resolve(ici, "../../assets-3d/controle/captures_c04.json");
const TAILLE = { width: 1280, height: 800 };
const TAILLE_MAX = 600 * 1000;
const PORT = 4173;
const BASE = `http://localhost:${PORT}`;

const VARIANTES = ["A", "B"];
const AMBIANCES = [
  ["jour", "JOUR"],
  ["crepuscule", "CRÉPUSCULE"],
  ["nuit", "NUIT"],
];
const CONTOURS = [
  ["coque", "coque inversée"],
  ["post", "post-traitement"],
];

async function pngLeger(tampon) {
  // RGB sans alpha, compression maximale sans perte ; palette (avec perte) seulement si le plafond est dépassé.
  let png = await sharp(tampon).removeAlpha().png({ compressionLevel: 9, adaptiveFiltering: true }).toBuffer();
  let mode = "sans perte";
  if (png.length > TAILLE_MAX) {
    png = await sharp(tampon).removeAlpha().png({ compressionLevel: 9, palette: true, quality: 90, colours: 256 }).toBuffer();
    mode = "palette 256 couleurs";
  }
  return { png, mode };
}

function attendreServeur(proc) {
  return new Promise((ok, ko) => {
    const delai = setTimeout(() => ko(new Error("vite preview ne répond pas")), 30_000);
    const lire = (d) => {
      if (String(d).includes(`${PORT}`)) {
        clearTimeout(delai);
        ok();
      }
    };
    proc.stdout.on("data", lire);
    proc.stderr.on("data", lire);
    proc.on("exit", (c) => ko(new Error(`vite preview arrêté (code ${c})`)));
  });
}

mkdirSync(DOSSIER, { recursive: true });
// vite lancé directement (pas par npx) : serveur.kill() arrête bien le serveur et le script peut se terminer.
const serveur = spawn(process.execPath, [join(ici, "node_modules/vite/bin/vite.js"), "preview", "--port", String(PORT), "--strictPort"], { cwd: ici });
await attendreServeur(serveur);

const libsLocales = join(homedir(), ".cache/ms-playwright/libs-systeme/usr/lib/x86_64-linux-gnu");
const envNavigateur = { ...process.env };
if (existsSync(libsLocales)) {
  envNavigateur.LD_LIBRARY_PATH = [libsLocales, process.env.LD_LIBRARY_PATH].filter(Boolean).join(":");
}
const navigateur = await chromium.launch({
  env: envNavigateur,
  args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
});
const mesures = { navigateur: navigateur.version(), rendu: null, captures: [] };
const erreurs = [];

try {
  const page = await navigateur.newPage({ viewport: TAILLE, deviceScaleFactor: 1 });
  page.on("pageerror", (e) => erreurs.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") erreurs.push(m.text());
  });
  for (const v of VARIANTES) {
    for (const [a, libA] of AMBIANCES) {
      for (const [c, libC] of CONTOURS) {
        const nom = `c04_${v}_${a}_${c}.png`;
        await page.goto(`${BASE}/?variante=${v}&ambiance=${a}&contour=${c}`);
        await page.waitForFunction(() => window.__c04?.pret && window.__c04.images >= 6, null, {
          timeout: 120_000,
        });
        await page.waitForTimeout(1200);
        if (!mesures.rendu) {
          mesures.rendu = await page.evaluate(() => {
            const gl = document.querySelector("canvas").getContext("webgl2");
            const ext = gl.getExtension("WEBGL_debug_renderer_info");
            return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
          });
        }
        const ips = await page.evaluate(() => window.__c04.ips);
        const { png, mode } = await pngLeger(await page.screenshot({ type: "png" }));
        writeFileSync(join(DOSSIER, nom), png);
        mesures.captures.push({ fichier: nom, variante: v, ambiance: libA, contour: libC, ips, octets: png.length, mode });
        console.log(`${nom.padEnd(30)} ${String(png.length).padStart(7)} octets (${mode}) · ${ips.toFixed(1)} images/s`);
        if (png.length > TAILLE_MAX) erreurs.push(`${nom} : ${png.length} octets > ${TAILLE_MAX}`);
      }
    }
  }
} finally {
  await navigateur.close();
  serveur.kill();
}

// ------------------------------------------------------------- planche
const L = 480;
const H = 300;
const MARGE = 12;
const TITRE = 56;
const LEGENDE = 26;
const ENTETE_LIGNE = 130;
const colonnes = VARIANTES.flatMap((v) => CONTOURS.map(([c, lib]) => ({ v, c, lib })));
const largeur = ENTETE_LIGNE + colonnes.length * (L + MARGE) + MARGE;
const hauteur = TITRE + LEGENDE + AMBIANCES.length * (H + MARGE) + MARGE;
const echapper = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
const textes = [
  `<text x="${MARGE}" y="36" font-size="26" font-weight="700">C04 — Kevin's Room : variantes A (texture BlendKit cuite) / B (aplats) × ambiances × contours</text>`,
  ...colonnes.map(
    (col, i) =>
      `<text x="${ENTETE_LIGNE + i * (L + MARGE) + L / 2}" y="${TITRE + 18}" font-size="18" font-weight="700" text-anchor="middle">${echapper(`Variante ${col.v} · ${col.lib}`)}</text>`,
  ),
  ...AMBIANCES.map(
    ([, lib], j) =>
      `<text x="${MARGE}" y="${TITRE + LEGENDE + j * (H + MARGE) + H / 2}" font-size="20" font-weight="700">${echapper(lib)}</text>`,
  ),
];
const svg = Buffer.from(
  `<svg xmlns="http://www.w3.org/2000/svg" width="${largeur}" height="${hauteur}"><g font-family="DejaVu Sans, sans-serif" fill="#141414">${textes.join("")}</g></svg>`,
);
const vignettes = [];
for (const [j, [a]] of AMBIANCES.entries()) {
  for (const [i, col] of colonnes.entries()) {
    const fichier = join(DOSSIER, `c04_${col.v}_${a}_${col.c}.png`);
    vignettes.push({
      input: await sharp(fichier).resize(L, H).toBuffer(),
      left: ENTETE_LIGNE + i * (L + MARGE),
      top: TITRE + LEGENDE + j * (H + MARGE),
    });
  }
}
const brute = await sharp({ create: { width: largeur, height: hauteur, channels: 3, background: "#ffffff" } })
  .composite([...vignettes, { input: svg, left: 0, top: 0 }])
  .png()
  .toBuffer();
const { png: planche, mode } = await pngLeger(brute);
writeFileSync(join(DOSSIER, "planche.png"), planche);
console.log(`planche.png ${largeur} × ${hauteur} · ${planche.length} octets (${mode})`);
if (planche.length > TAILLE_MAX) erreurs.push(`planche.png : ${planche.length} octets > ${TAILLE_MAX}`);

mesures.planche = { octets: planche.length, mode };
mesures.erreurs = erreurs;
mkdirSync(resolve(MESURES, ".."), { recursive: true });
writeFileSync(MESURES, JSON.stringify(mesures, null, 2));
console.log(`navigateur ${mesures.navigateur} · rendu WebGL : ${mesures.rendu}`);
if (erreurs.length) {
  console.error(`ERREURS :\n- ${erreurs.join("\n- ")}`);
  process.exit(1);
}
