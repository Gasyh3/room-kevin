import { createHash } from "node:crypto";
import {
  existsSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { preparerModeles } from "../../scripts/modeles.mjs";

let racine: string;
const source = (nom: string) => join(racine, "assets-3d/export", `${nom}.glb`);
const sha = (contenu: string) => createHash("sha256").update(contenu).digest("hex").slice(0, 8);
const copies = () => readdirSync(join(racine, "public/modeles")).sort();

beforeEach(() => {
  racine = mkdtempSync(join(tmpdir(), "modeles-"));
  mkdirSync(join(racine, "assets-3d/export"), { recursive: true });
  writeFileSync(source("salon"), "salon v1");
  writeFileSync(source("bureau"), "bureau v1");
  writeFileSync(source("personnage"), "personnage v1");
});
afterEach(() => rmSync(racine, { recursive: true }));

describe("script des modèles", () => {
  it("copie les trois GLB sous un nom qui porte leur SHA et écrit modeles.json", () => {
    const urls = preparerModeles(racine);
    const salon = `salon.${sha("salon v1")}.glb`;
    const bureau = `bureau.${sha("bureau v1")}.glb`;
    const personnage = `personnage.${sha("personnage v1")}.glb`;
    expect(urls).toEqual({
      salon: `/modeles/${salon}`,
      bureau: `/modeles/${bureau}`,
      personnage: `/modeles/${personnage}`,
    });
    expect(JSON.parse(readFileSync(join(racine, "src/genere/modeles.json"), "utf8"))).toEqual(urls);
    expect(copies()).toEqual([bureau, personnage, salon]);
    expect(readFileSync(join(racine, "public/modeles", salon), "utf8")).toBe("salon v1");
  });

  it("efface l'ancienne copie quand un modèle change", () => {
    preparerModeles(racine);
    writeFileSync(source("salon"), "salon v2");
    preparerModeles(racine);
    expect(copies()).toEqual([
      `bureau.${sha("bureau v1")}.glb`,
      `personnage.${sha("personnage v1")}.glb`,
      `salon.${sha("salon v2")}.glb`,
    ]);
  });

  it("échoue en nommant la source absente, sans toucher aux copies", () => {
    preparerModeles(racine);
    const avant = copies();
    rmSync(source("personnage"));
    expect(() => preparerModeles(racine)).toThrow(/Modèle introuvable : .*personnage\.glb/);
    expect(copies()).toEqual(avant);
    expect(existsSync(source("salon"))).toBe(true);
  });
});
