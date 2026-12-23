// Lancé par `npm run captures` : images de docs/captures/p05/ (non versionné).
import { expect, type Page, test } from "@playwright/test";
import { imagesPosees } from "../outils/faces";
import { mesurerSurfaces } from "../outils/lisibilite";
import { ouvrir } from "../outils/page";
import { relever } from "../outils/visibles";

const DOSSIER = "docs/captures/p05";
const HEURES = { jour: "12:00", crepuscule: "19:00", nuit: "23:00" };
const AMBIANCES = Object.keys(HEURES) as (keyof typeof HEURES)[];
const GRAND = [1920, 1080] as const;
const TELEPHONE = [390, 844] as const;

async function preparer(
  page: Page,
  [width, height]: readonly [number, number],
  ambiance: keyof typeof HEURES,
  vue = "ensemble",
) {
  await page.setViewportSize({ width, height });
  const { problemes } = await ouvrir(page, `/?vue=${vue}`, HEURES[ambiance]);
  await page.evaluate(() => window.__room!.figer(0));
  await imagesPosees(page);
  await page.waitForTimeout(500);
  return problemes;
}

for (const ambiance of AMBIANCES)
  for (const [format, vues] of [
    [GRAND, ["ensemble", "guitare", "jeux_video", "manga", "musique"]],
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

for (const ambiance of ["jour", "nuit"] as const)
  test(`choix ouverts, ${ambiance}`, async ({ page }) => {
    const problemes = await preparer(page, TELEPHONE, ambiance);
    await page.getByRole("button", { name: "Ambiance", exact: true }).click();
    await page.waitForTimeout(300);
    await page.screenshot({ path: `${DOSSIER}/${ambiance}_choix_390x844.png` });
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
