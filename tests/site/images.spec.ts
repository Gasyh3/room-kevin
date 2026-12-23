import { expect as attendre, type Page, test } from "@playwright/test";
import { comparer, FACES, imagesPosees, JEUX, POCHETTES } from "../outils/faces";
import { ouvrir } from "../outils/page";

// Rendu logiciel : une seule image peut bloquer la page plus de 5 s, le délai par défaut.
const expect = attendre.configure({ timeout: 20_000 });

const images = (page: Page) => page.evaluate(() => window.__room!.images);
const textures = (page: Page) => page.evaluate(() => window.__room!.memoire.textures);
/** Textures du salon et du personnage, ombres comprises, sans aucune image de `hobbys.ts`. */
const SANS_IMAGES = 32;

for (const vue of ["musique", "jeux_video"])
  test(`${vue} : bonnes images, à l'endroit, couleurs proches du fichier`, async ({ page }) => {
    await page.setViewportSize({ width: 960, height: 540 });
    const { problemes } = await ouvrir(page, `/?vue=${vue}`);
    await page.evaluate(() => window.__room!.figer(0));
    await imagesPosees(page);
    expect(await images(page)).toEqual({ pretes: true, pochettes: POCHETTES, jeu: JEUX[0] });
    const attendues = [...Object.values(POCHETTES), JEUX[0]!];
    for (const [i, nom] of FACES.entries()) {
      if (nom.includes("pochette") !== (vue === "musique")) continue;
      const r = await comparer(page, nom, attendues[i]!);
      console.log(`${nom} : ${JSON.stringify(r)}`);
      expect(r.droit, nom).toBeLessThan(nom.includes("pochette") ? 40 : 12);
      expect(r.miroir, nom).toBeGreaterThan(1.3 * r.droit);
      expect(r.renverse, nom).toBeGreaterThan(1.3 * r.droit);
    }
    expect(problemes).toEqual([]);
  });

test("télé : les quatre jeux défilent toutes les 5 s, dans une seule texture", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/");
  await imagesPosees(page);
  // Trois pochettes et une télé.
  expect(await textures(page)).toBe(SANS_IMAGES + 4);
  const releves = await page.evaluate(async () => {
    const liste: { jeu: string | null; t: number }[] = [];
    const debut = performance.now();
    // Quatre changements : un tour complet.
    while (liste.length < 5 && performance.now() - debut < 40_000) {
      const { jeu } = window.__room!.images;
      if (jeu !== liste.at(-1)?.jeu) liste.push({ jeu, t: performance.now() / 1000 });
      await new Promise((ok) => requestAnimationFrame(ok));
    }
    return liste;
  });
  const premier = JEUX.indexOf(releves[0]!.jeu!);
  expect(releves.map((r) => r.jeu)).toEqual([0, 1, 2, 3, 4].map((i) => JEUX[(premier + i) % 4]));
  // Le premier relevé tombe au milieu d'un jeu : seules les durées suivantes sont entières.
  const durees = releves.slice(2).map((r, i) => r.t - releves[i + 1]!.t);
  console.log("durées :", durees.map((d) => d.toFixed(2)).join(" "));
  for (const d of durees) expect(Math.abs(d - 5)).toBeLessThan(1);
  expect(await textures(page)).toBe(SANS_IMAGES + 4);
  expect(problemes).toEqual([]);
});

test.describe("mouvement réduit", () => {
  test.use({ contextOptions: { reducedMotion: "reduce" } });
  test("la télé garde la première image", async ({ page }) => {
    const { problemes } = await ouvrir(page, "/");
    await imagesPosees(page);
    const vus = await page.evaluate(async () => {
      const vus = new Set<string | null>();
      const debut = performance.now();
      while (performance.now() - debut < 7000) {
        vus.add(window.__room!.images.jeu);
        await new Promise((ok) => requestAnimationFrame(ok));
      }
      return [...vus];
    });
    expect(vus).toEqual([JEUX[0]]);
    expect(problemes).toEqual([]);
  });
});

test("images lentes : le salon s'affiche sans elles, puis elles se posent", async ({ page }) => {
  let liberer = () => {};
  const attente = new Promise<void>((ok) => (liberer = ok));
  await page.route("**/images/hobbys/*", async (route) => {
    await attente;
    await route.continue();
  });
  const { problemes } = await ouvrir(page, "/");
  await expect(page.getByText("Chargement…")).toHaveCount(0);
  expect(await images(page)).toEqual({ pretes: false, pochettes: {}, jeu: null });
  expect(await textures(page)).toBe(SANS_IMAGES);
  liberer();
  await imagesPosees(page);
  expect(await images(page)).toMatchObject({ pochettes: POCHETTES });
  expect(await textures(page)).toBe(SANS_IMAGES + 4);
  expect(problemes).toEqual([]);
});

test("images en échec : leur face reste comme avant, la télé saute le jeu, rien ne bloque", async ({
  page,
}) => {
  for (const src of [POCHETTES[2], JEUX[0]!]) await page.route(`**${src}`, (route) => route.abort());
  const { problemes } = await ouvrir(page, "/");
  await imagesPosees(page);
  const { pochettes, jeu } = await images(page);
  expect(pochettes).toEqual({ 1: POCHETTES[1], 3: POCHETTES[3] });
  expect(JEUX.slice(1)).toContain(jeu);
  expect(await textures(page)).toBe(SANS_IMAGES + 3);
  await page.getByRole("button", { name: "Zone suivante" }).click();
  await expect.poll(() => page.evaluate(() => window.__room!.vue)).not.toBe("ensemble");
  // Seul le navigateur signale les deux fichiers absents ; l'application ne lève aucune erreur.
  expect(problemes.filter((p) => !p.includes("Failed to load resource"))).toEqual([]);
  expect(problemes).toHaveLength(2);
});
