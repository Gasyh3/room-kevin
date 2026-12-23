import { type Document } from "@gltf-transform/core";
import { expect, test } from "@playwright/test";
import { mangaVisible } from "../../src/lib/clips";
import { CLIPS, extrasPersonnage, lireGlb, noeudGlb, poser } from "../outils/reference";
import { ouvrir } from "../outils/page";

const TOLERANCE = 1e-4; // 0,1 mm

let personnage: Document;
let salon: Document;
test.beforeAll(async () => {
  [personnage, salon] = await Promise.all([lireGlb("personnage"), lireGlb("salon")]);
});

function ecart(a: readonly number[], b: readonly number[]) {
  return Math.hypot(...a.map((x, i) => x - b[i]!));
}

/** Place attendue, lue dans les GLB : [position, rotation y en degrés]. */
function placeAttendue(clip: string, t: number): [readonly number[], number] {
  const { animations, approche_fauteuil } = extrasPersonnage(personnage);
  const { vitesse_m_s } = animations[clip]!;
  const wp = (nom: string) => noeudGlb(salon, `salon__wp_${nom}`);
  const [depart, livres] = [wp("apparition").getTranslation(), wp("bibliotheque").getTranslation()];
  if (vitesse_m_s !== undefined) {
    const d = [livres[0] - depart[0], livres[2] - depart[2]] as const;
    const part = (vitesse_m_s * t) / Math.hypot(...d);
    return [[depart[0] + d[0] * part, 0, depart[2] + d[1] * part], (Math.atan2(...d) * 180) / Math.PI];
  }
  // Aucun regard dans les extras d'apparition : tourné vers la caméra.
  if (clip === "attente")
    return [depart, noeudGlb(salon, "salon__camera_cible").getExtras().azimut_deg as number];
  if (clip === "prendre_manga") return [livres, wp("bibliotheque").getExtras().rotation_y_deg as number];
  return [approche_fauteuil.position, approche_fauteuil.rotation_y_deg];
}

for (const clip of CLIPS) {
  test(`${clip} : pose, place et mangas fidèles au GLB`, async ({ page }) => {
    const { problemes } = await ouvrir(page, `/?clip=${clip}`);
    const { duree_s, manga } = extrasPersonnage(personnage).animations[clip]!;
    expect(await page.evaluate(() => window.__room!.clip)).toBe(clip);

    const milieu = Math.round((duree_s * 30) / 2) / 30;
    const bornes = Object.values(manga ?? {}).flat();
    for (const t of new Set([0, milieu, duree_s, ...bornes])) {
      const mesures = await page.evaluate((instant) => {
        window.__room!.figer(instant);
        return window.__room!.mesurer();
      }, t);
      const visibles = Object.keys(manga ?? {}).filter((n) => mangaVisible(manga![n], t, duree_s));
      const vus = Object.keys(mesures.mangas).filter((n) => mesures.mangas[n]);
      expect(vus, `mangas à ${t} s`).toEqual(visibles);

      const attendu = poser(personnage, clip, t, visibles);
      const ecarts = {
        main: ecart(mesures.os.os_main_R!, attendu.os.os_main_R!),
        tete: ecart(mesures.os.os_tete!, attendu.os.os_tete!),
        bas: ecart(mesures.boite.min, attendu.boite.min),
        haut: ecart(mesures.boite.max, attendu.boite.max),
      };
      const mm = Object.entries(ecarts).map(([nom, e]) => `${nom} ${(e * 1000).toFixed(4)}`);
      console.log(
        `${clip} ${t.toFixed(3)} s · écarts en mm : ${mm.join(" · ")} · mangas : ${vus.join() || "aucun"}`,
      );
      for (const [nom, e] of Object.entries(ecarts)) expect(e, `${nom} à ${t} s`).toBeLessThan(TOLERANCE);

      const [position, rotation] = placeAttendue(clip, t);
      expect(ecart(mesures.racine.position, position), `place à ${t} s`).toBeLessThan(TOLERANCE);
      const tour = (((mesures.racine.rotationYDeg - rotation) % 360) + 360) % 360;
      expect(Math.min(tour, 360 - tour), `rotation à ${t} s`).toBeLessThan(0.01);

      if (clip === "attente") {
        const hauteur = mesures.boite.max[1] - mesures.boite.min[1];
        console.log(`attente ${t.toFixed(3)} s · hauteur ${hauteur.toFixed(4)} m`);
        expect(Math.abs(hauteur - 1.25)).toBeLessThan(0.01);
      }
    }
    expect(problemes).toEqual([]);
  });
}
