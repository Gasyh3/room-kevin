// captures.mjs — C09 : 12 captures de la page de test, 1280 × 800, puis planche récapitulative.
// Textures WebP seulement (KTX2 non produit : KTX-Software absent du poste) : 3 ambiances × 2 vues
// (isométrique, coin mur-toit) × AO cuite oui / non. Si public/c09_ktx2.glb existe, la variante KTX2 est capturée
// aussi (AO oui seulement), en plus des 12. Sortie : assets-3d/apercus/c09/ (PNG ≤ 600 Ko chacun).
//
// Usage (depuis labs/c09, après `npm run glb && npm run build`) : npm run captures
// Lance lui-même `vite preview` sur le port 4174 et l'arrête à la fin.
//
// Chromium sans écran n'a pas de GPU : WebGL logiciel (SwiftShader). Les images/s relevées ici ne disent rien
// des performances réelles. SwiftShader transcode le KTX2 vers un format non compressé : pas de mesure de mémoire
// graphique possible ici non plus. Bibliothèques système : ~/.cache/ms-playwright/libs-systeme (comme C04).

import { spawn } from "node:child_process";
import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import sharp from "sharp";

const ici = resolve(fileURLToPath(new URL("..", import.meta.url)));
const DOSSIER = resolve(ici, "../../assets-3d/apercus/c09");
const MESURES = resolve(ici, "../../assets-3d/controle/captures_c09.json");
const TAILLE = { width: 1280, height: 800 };
const TAILLE_MAX = 600 * 1000;
const PORT = 4174;
const BASE = `http://localhost:${PORT}`;

const AMBIANCES = [
  ["jour", "JOUR"],
  ["crepuscule", "CRÉPUSCULE"],
  ["nuit", "NUIT"],
];
const VUES = [
  ["iso", "isométrique"],
  ["proche", "coin mur-toit"],
];
const AO = [
  ["oui", "AO cuite"],
  ["non", "sans AO"],
];
const versions = ["webp"];
if (existsSync(join(ici, "public/c09_ktx2.glb"))) versions.push("ktx2");

async function pngLeger(tampon) {
  // RGB sans alpha, compression maximale sans perte ; palette (avec perte) seulement si le plafond est dépassé.
  let png = await sharp(tampon).removeAlpha().png({ compressionLevel: 9, adaptiveFiltering: true }).toBuffer();
  let mode = "sans perte";
  if (png.length > TAILLE_MAX) {
    png = await sharp(tampon).removeAlpha().png({ compressionLevel: 9, palette: true, quality: 95, colours: 256 }).toBuffer();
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
// vite lancé directement (pas par npx) : serveur.kill() arrête bien le serveur (leçon C04).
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
const mesures = { navigateur: navigateur.version(), rendu: null, materiaux: null, captures: [] };
const erreurs = [];

const plan = [];
for (const version of versions) {
  for (const [a, libA] of AMBIANCES) {
    for (const [v, libV] of VUES) {
      for (const [ao, libAo] of AO) {
        if (version !== "webp" && ao === "non") continue;
        plan.push({ version, a, libA, v, libV, ao, libAo, nom: `c09_${version}_${a}_${v}_ao-${ao}.png` });
      }
    }
  }
}

try {
  const page = await navigateur.newPage({ viewport: TAILLE, deviceScaleFactor: 1 });
  page.on("pageerror", (e) => erreurs.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") erreurs.push(m.text());
  });
  for (const c of plan) {
    await page.goto(`${BASE}/?version=${c.version}&ambiance=${c.a}&vue=${c.v}&ao=${c.ao}`);
    await page.waitForFunction(() => window.__c09?.pret && window.__c09.images >= 6, null, { timeout: 180_000 });
    await page.mouse.move(TAILLE.width / 2, TAILLE.height / 2); // pointeur au centre : pas de rotation
    await page.waitForTimeout(1500);
    if (!mesures.rendu) {
      mesures.rendu = await page.evaluate(() => {
        const gl = document.querySelector("canvas").getContext("webgl2");
        const ext = gl.getExtension("WEBGL_debug_renderer_info");
        return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
      });
      mesures.materiaux = await page.evaluate(() => window.__c09.materiaux);
      mesures.ktx2 = await page.evaluate(() => window.__c09.ktx2);
    }
    const ips = await page.evaluate(() => window.__c09.ips);
    const { png, mode } = await pngLeger(await page.screenshot({ type: "png" }));
    writeFileSync(join(DOSSIER, c.nom), png);
    mesures.captures.push({ fichier: c.nom, version: c.version, ambiance: c.libA, vue: c.libV, ao: c.libAo, ips, octets: png.length, mode });
    console.log(`${c.nom.padEnd(40)} ${String(png.length).padStart(7)} octets (${mode}) · ${ips.toFixed(1)} images/s`);
    if (png.length > TAILLE_MAX) erreurs.push(`${c.nom} : ${png.length} octets > ${TAILLE_MAX}`);
  }
} finally {
  await navigateur.close();
  serveur.kill();
}

// ------------------------------------------------------------- planche (WebP : 3 ambiances × 4 colonnes)
const L = 480;
const H = 300;
const MARGE = 12;
const TITRE = 56;
const LEGENDE = 26;
const ENTETE_LIGNE = 150;
const colonnes = VUES.flatMap(([v, libV]) => AO.map(([ao, libAo]) => ({ v, ao, lib: `${libV} · ${libAo}` })));
const largeur = ENTETE_LIGNE + colonnes.length * (L + MARGE) + MARGE;
const hauteur = TITRE + LEGENDE + AMBIANCES.length * (H + MARGE) + MARGE + 34;
const echapper = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
const textes = [
  `<text x="${MARGE}" y="36" font-size="26" font-weight="700">C09 — Kevin's Room : matériaux PBR cuits (briques peintes, tuiles teintées violet), textures WebP 1K</text>`,
  ...colonnes.map(
    (col, i) =>
      `<text x="${ENTETE_LIGNE + i * (L + MARGE) + L / 2}" y="${TITRE + 18}" font-size="18" font-weight="700" text-anchor="middle">${echapper(col.lib)}</text>`,
  ),
  ...AMBIANCES.map(
    ([, lib], j) =>
      `<text x="${MARGE}" y="${TITRE + LEGENDE + j * (H + MARGE) + H / 2}" font-size="20" font-weight="700">${echapper(lib)}</text>`,
  ),
  `<text x="${MARGE}" y="${hauteur - 14}" font-size="15">Three.js r187, MeshStandardMaterial tels qu'exportés, tone mapping AgX, ombres temps réel de la directionnelle ; KTX2 non produit (KTX-Software absent). Rendu logiciel SwiftShader.</text>`,
];
const svg = Buffer.from(
  `<svg xmlns="http://www.w3.org/2000/svg" width="${largeur}" height="${hauteur}"><g font-family="DejaVu Sans, sans-serif" fill="#141414">${textes.join("")}</g></svg>`,
);
const vignettes = [];
for (const [j, [a]] of AMBIANCES.entries()) {
  for (const [i, col] of colonnes.entries()) {
    const fichier = join(DOSSIER, `c09_webp_${a}_${col.v}_ao-${col.ao}.png`);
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
console.log(`matériaux : ${JSON.stringify(mesures.materiaux)} · KTX2 disponible : ${mesures.ktx2}`);
if (erreurs.length) {
  console.error(`ERREURS :\n- ${erreurs.join("\n- ")}`);
  process.exit(1);
}
