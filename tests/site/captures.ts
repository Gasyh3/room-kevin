// Lancé par `npm run captures` : images de docs/captures/p10/ (non versionné).
import { expect, type Page, test } from "@playwright/test";
import { imagesPosees, JEUX } from "../outils/faces";
import { mesurerSurfaces } from "../outils/lisibilite";
import type { SceneDisponible } from "../../src/lib/scenes";
import { ciblesDe } from "../../src/lib/vues";
import { ouvrir } from "../outils/page";
import { relever } from "../outils/visibles";

const DOSSIER = "docs/captures/p10";
const HEURES = { jour: "12:00", crepuscule: "19:00", nuit: "23:00" };
const AMBIANCES = Object.keys(HEURES) as (keyof typeof HEURES)[];
const GRAND = [1920, 1080] as const;
const TELEPHONE = [390, 844] as const;

async function preparer(
  page: Page,
  [width, height]: readonly [number, number],
  ambiance: keyof typeof HEURES,
  vue = "ensemble",
  avant = async () => {},
  piece: SceneDisponible = "salon",
) {
  // Chargée en petit, agrandie une fois figée : le rendu logiciel d'un salon animé en grand prend tout le processeur.
  await page.setViewportSize({ width: 480, height: 270 });
  const { problemes } = await ouvrir(page, `/?piece=${piece}&vue=${vue}`, HEURES[ambiance]);
  await page.evaluate(() => window.__room!.figer(0));
  await imagesPosees(page);
  await avant();
  await page.setViewportSize({ width, height });
  await page.waitForFunction((l) => document.querySelector("canvas")!.width === l, width);
  await page.waitForTimeout(500);
  return problemes;
}

for (const ambiance of AMBIANCES)
  for (const [format, vues] of [
    [GRAND, ["ensemble", "jeux_video", "manga", "musique"]],
    [TELEPHONE, ["ensemble", "musique"]],
  ] as const)
    for (const vue of vues) {
      const nom = `${ambiance}_${vue}_${format.join("x")}`;
      test(nom, async ({ page }) => {
        const problemes = await preparer(page, format, ambiance, vue);
        await page.screenshot({ path: `${DOSSIER}/${nom}.png` });
        if (vue === "ensemble" && format === GRAND)
          for (const [surface, { luminance, rvb }] of Object.entries(await mesurerSurfaces(page)))
            console.log(`${ambiance} · ${surface} : ${(100 * luminance).toFixed(1)} % (${rvb.join(", ")})`);
        expect(problemes).toEqual([]);
      });
    }

/** Le bureau : chaque vue, le personnage arrivé, panneau fermé puis ouvert. */
for (const [width, height] of [GRAND, TELEPHONE, [844, 390]] as const)
  test.describe(`bureau ${width}x${height}`, () => {
    if (width !== GRAND[0]) test.use({ screen: { width, height }, isMobile: true, hasTouch: true });
    for (const ambiance of AMBIANCES)
      for (const vue of ["ensemble", ...ciblesDe("bureau")])
        test(`bureau, ${ambiance}_${vue}_${width}x${height}`, async ({ page }) => {
          const zone = vue !== "ensemble";
          const arriver = () => page.evaluate((t) => window.__room!.figer(t), zone ? 25 : 0);
          const problemes = await preparer(page, [width, height], ambiance, vue, arriver, "bureau");
          const nom = `${DOSSIER}/bureau_${ambiance}_${vue}_${width}x${height}`;
          await page.screenshot({ path: `${nom}.png` });
          if (zone) {
            await page.getByRole("button", { name: "Découvrir", exact: true }).click();
            await page.waitForFunction(() => !window.__room!.enTransition);
            await page.waitForTimeout(500);
            await page.screenshot({ path: `${nom}_panneau.png` });
          }
          expect(problemes).toEqual([]);
        });
  });

test("bureau en échec : le message", async ({ page }) => {
  await preparer(page, TELEPHONE, "jour");
  await page.route("**/modeles/bureau.*", (r) => r.fulfill({ status: 404 }));
  await page.getByRole("button", { name: "Bureau", exact: true }).click();
  await page.getByText("Le bureau n'a pas pu être chargé.").waitFor();
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${DOSSIER}/echec_bureau_390x844.png` });
});

/** Instants de la visite, en secondes depuis l'apparition : [zone, instant, panneau ouvert]. */
const VISITE: Record<string, [string, number, boolean]> = {
  marche_musique: ["musique", 2.5, false],
  bibliotheque: ["manga", 7.5, false],
  retour_manga: ["manga", 13, false],
  arrivee_fauteuil: ["manga", 16.3, false],
  demi_tour: ["manga", 17, false],
  saut: ["manga", 18.35, false],
  assise: ["manga", 19.9, false],
  lecture: ["manga", 25, false],
  zone_jeux_video: ["jeux_video", 10, true],
  zone_musique: ["musique", 10, true],
  zone_manga_prise: ["manga", 7.5, true],
  zone_manga_retour: ["manga", 13, true],
  zone_manga_lecture: ["manga", 25, true],
};
for (const ambiance of ["jour", "nuit"] as const)
  for (const [nom, [zone, instant, panneau]] of Object.entries(VISITE))
    test(`visite, ${ambiance}_${nom}`, async ({ page }) => {
      const problemes = await preparer(page, GRAND, ambiance, zone, async () => {
        await page.evaluate((t) => window.__room!.figer(t), instant);
        if (panneau) await page.getByRole("button", { name: "Découvrir", exact: true }).click();
        else await page.keyboard.press("Escape");
        await page.waitForFunction(() => !window.__room!.enTransition);
      });
      await page.screenshot({ path: `${DOSSIER}/visite_${ambiance}_${nom}.png` });
      if (!panneau) {
        // Le personnage de près, au double de la taille de l'écran.
        const [x, y] = await page.evaluate(() => {
          const { ecran } = window.__room!.mesurer();
          return [((ecran[0] + 1) / 2) * innerWidth, ((1 - ecran[1]) / 2) * innerHeight] as const;
        });
        const clip = { x: x - 210, y: y - 250, width: 420, height: 330 };
        await page.screenshot({ path: `${DOSSIER}/detail_${ambiance}_${nom}.png`, clip });
      }
      expect(problemes).toEqual([]);
    });

for (const ambiance of ["jour", "nuit"] as const)
  test(`choix ouverts, ${ambiance}`, async ({ page }) => {
    const problemes = await preparer(page, TELEPHONE, ambiance);
    await page.getByRole("button", { name: "Ambiance", exact: true }).click();
    await page.waitForTimeout(300);
    await page.screenshot({ path: `${DOSSIER}/${ambiance}_choix_390x844.png` });
    expect(problemes).toEqual([]);
  });

test("animations en pause", async ({ page }) => {
  const problemes = await preparer(page, TELEPHONE, "jour");
  await page.getByRole("button", { name: "Mettre les animations en pause" }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${DOSSIER}/jour_pause_390x844.png` });
  expect(problemes).toEqual([]);
});

test("musique survolée la nuit", async ({ page }) => {
  const problemes = await preparer(page, GRAND, "nuit", "musique");
  const { zones, pixelsDe } = await relever(page);
  const pixels = pixelsDe(zones.find((z) => z.cible === "musique")!.noeuds);
  const { x, y } = pixels[Math.floor(pixels.length / 2)]!;
  await page.mouse.move(x, y);
  await page.waitForFunction(() => window.__room!.survol === "musique");
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${DOSSIER}/nuit_musique_survol_1920x1080.png` });
  expect(problemes).toEqual([]);
});

/** Appareils tactiles : chaque vue, panneau fermé puis ouvert, le personnage arrivé ; et la visite Manga. */
for (const [width, height] of [TELEPHONE, [844, 390], [768, 1024]] as const)
  test.describe(`appareil ${width}x${height}`, () => {
    test.use({ screen: { width, height }, isMobile: true, hasTouch: true });
    for (const vue of ["ensemble", "jeux_video", "manga", "musique"])
      test(`${vue}, ${width}x${height}`, async ({ page }) => {
        const problemes = await preparer(page, [width, height], "jour", vue);
        const prendre = async (nom: string, instant: number) => {
          // L'image figée se redessine : la caméra suit la place du personnage.
          await page.evaluate(async (t) => {
            window.__room!.figer(t);
            await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
          }, instant);
          await page.screenshot({ path: `${DOSSIER}/apres_${width}x${height}_${vue}${nom}.png` });
        };
        if (vue === "manga")
          for (const [nom, instant] of [
            ["_depart", 0.5],
            ["_prise", 7.5],
            ["_retour", 13],
          ] as const)
            await prendre(nom, instant);
        await prendre("", vue === "ensemble" ? 0 : 25);
        if (vue !== "ensemble") {
          await page.getByRole("button", { name: "Découvrir", exact: true }).click();
          await page.waitForFunction(() => !window.__room!.enTransition);
          await page.waitForTimeout(300);
          await prendre("_panneau", 25);
        }
        expect(problemes).toEqual([]);
      });
    test(`version texte, ${width}x${height}`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      await page.goto("/?texte");
      await page.getByRole("heading", { name: "Compétences" }).waitFor();
      await page.screenshot({ path: `${DOSSIER}/apres_${width}x${height}_texte.png`, fullPage: true });
    });
  });

/** Chaque jeu à la télé : les autres images échouent, la télé les saute. */
for (const jeu of JEUX)
  test(`télé, ${jeu.split("/").at(-1)}`, async ({ page }) => {
    for (const autre of JEUX.filter((j) => j !== jeu)) await page.route(`**${autre}`, (r) => r.abort());
    await preparer(page, [1280, 720], "jour", "jeux_video");
    expect(await page.evaluate(() => window.__room!.images.jeu)).toBe(jeu);
    await page.screenshot({ path: `${DOSSIER}/tele_${jeu.split("/").at(-1)!.replace(".webp", "")}.png` });
  });

for (const [width, height] of [GRAND, TELEPHONE] as const)
  test(`mentions, ${width}x${height}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/mentions");
    await page.screenshot({ path: `${DOSSIER}/mentions_${width}x${height}.png`, fullPage: true });
  });

/** Source de `src/app/opengraph-image.jpg` : le salon seul, le personnage en train de lire. */
test("image de partage", async ({ page }) => {
  const problemes = await preparer(page, [1200, 630], "jour", "manga", async () => {
    await page.evaluate(() => window.__room!.figer(25));
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => window.__room!.vue === "ensemble" && !window.__room!.enTransition);
  });
  await page.evaluate(() => {
    for (const e of document.querySelectorAll<HTMLElement>("main > *"))
      if (!e.querySelector("canvas")) e.style.visibility = "hidden";
  });
  await page.screenshot({ path: `${DOSSIER}/partage_1200x630.jpg`, type: "jpeg", quality: 88 });
  expect(problemes).toEqual([]);
});
