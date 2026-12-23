// Lancé par `npm run captures` : images de docs/captures/p04b/ (non versionné).
import { expect, type Page, test } from "@playwright/test";
import { imagesPosees } from "../outils/faces";
import { ouvrir } from "../outils/page";
import { relever } from "../outils/visibles";

const DOSSIER = "docs/captures/p04b";
const ZONES = ["guitare", "jeux_video", "manga", "musique"];
const GRAND = [1920, 1080] as const;

async function preparer(page: Page, [width, height]: readonly [number, number], adresse = "/") {
  await page.setViewportSize({ width, height });
  const { problemes } = await ouvrir(page, adresse);
  await page.evaluate(() => window.__room!.figer(0));
  await imagesPosees(page);
  return problemes;
}

for (const format of [GRAND, [1024, 768], [390, 844]] as const) {
  const taille = format.join("x");
  test(`ensemble ${taille}`, async ({ page }) => {
    const problemes = await preparer(page, format);
    await page.waitForTimeout(500);
    await page.screenshot({ path: `${DOSSIER}/ensemble_${taille}.png` });
    expect(problemes).toEqual([]);
  });
  for (const vue of ["musique", "jeux_video"]) {
    test(`${vue}, panneau fermé ${taille}`, async ({ page }) => {
      const problemes = await preparer(page, format, `/?vue=${vue}`);
      await page.waitForTimeout(500);
      await page.screenshot({ path: `${DOSSIER}/${vue}_${taille}.png` });
      expect(problemes).toEqual([]);
    });
  }
  for (const vue of ZONES) {
    test(`${vue}, panneau ouvert ${taille}`, async ({ page }) => {
      const problemes = await preparer(page, format, `/?vue=${vue}`);
      await page.getByRole("button", { name: "Découvrir" }).click();
      await page.waitForFunction(() => !window.__room!.enTransition);
      await page.waitForFunction(() =>
        [...document.querySelectorAll("img")].every((i) => i.complete && i.naturalWidth > 0),
      );
      await page.waitForTimeout(500);
      await page.screenshot({ path: `${DOSSIER}/${vue}_panneau_${taille}.png` });
      expect(problemes).toEqual([]);
    });
  }
}

for (const [cible, vue, nom] of [
  ...ZONES.map((z) => [z, "ensemble", `${z}_survol`] as const),
  ["musique", "musique", "musique_survol_de_pres"] as const,
]) {
  test(`${cible} survolée, vue ${vue}`, async ({ page }) => {
    const problemes = await preparer(page, GRAND, `/?vue=${vue}`);
    const { zones, pixelsDe } = await relever(page);
    const pixels = pixelsDe(zones.find((z) => z.cible === cible)!.noeuds);
    const { x, y } = pixels[Math.floor(pixels.length / 2)]!;
    await page.mouse.move(x, y);
    await page.waitForFunction((c) => window.__room!.survol === c, cible);
    await page.waitForTimeout(800);
    await page.screenshot({ path: `${DOSSIER}/${nom}_1920x1080.png` });
    expect(problemes).toEqual([]);
  });
}
