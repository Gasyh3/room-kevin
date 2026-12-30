// Copie les modèles de assets-3d/export/ vers public/modeles/<nom>.<sha court>.glb et écrit
// src/genere/modeles.json (nom → URL). Lancé avant dev, build, typecheck et test.
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const NOMS = ["salon", "bureau", "personnage"];

/**
 * @param {string} racine dossier du dépôt
 * @returns {Record<string, string>} nom du modèle → URL
 */
export function preparerModeles(racine) {
  const source = (/** @type {string} */ nom) => join(racine, "assets-3d/export", `${nom}.glb`);
  // Tout vérifier avant de toucher à public/modeles/.
  const absents = NOMS.map(source).filter((chemin) => !existsSync(chemin));
  if (absents.length > 0) throw new Error(`Modèle introuvable : ${absents.join(", ")}`);

  const dossier = join(racine, "public/modeles");
  mkdirSync(dossier, { recursive: true });
  /** @type {Record<string, string>} */
  const urls = {};
  const gardes = new Set();
  for (const nom of NOMS) {
    const contenu = readFileSync(source(nom));
    const sha = createHash("sha256").update(contenu).digest("hex").slice(0, 8);
    const fichier = `${nom}.${sha}.glb`;
    writeFileSync(join(dossier, fichier), contenu);
    gardes.add(fichier);
    urls[nom] = `/modeles/${fichier}`;
  }
  for (const fichier of readdirSync(dossier)) {
    if (fichier.endsWith(".glb") && !gardes.has(fichier)) rmSync(join(dossier, fichier));
  }

  const genere = join(racine, "src/genere");
  mkdirSync(genere, { recursive: true });
  writeFileSync(join(genere, "modeles.json"), `${JSON.stringify(urls, null, 2)}\n`);
  return urls;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const urls = preparerModeles(resolve(fileURLToPath(new URL("..", import.meta.url))));
    for (const [nom, url] of Object.entries(urls)) console.log(`${nom} → ${url}`);
  } catch (erreur) {
    console.error(`Échec de « npm run modeles ». ${erreur instanceof Error ? erreur.message : erreur}`);
    process.exit(1);
  }
}
