// Lancé par `npm run captures` : images de docs/captures/p01/ (non versionné).
import { expect, test } from "@playwright/test";
import { CLIPS, extrasPersonnage, lireGlb } from "../outils/reference";
import { ouvrir } from "../outils/page";

const DOSSIER = "docs/captures/p01";

for (const [width, height] of [
  [1920, 1080],
  [1024, 768],
  [390, 844],
] as const) {
  test(`accueil ${width} × ${height}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const { problemes } = await ouvrir(page, "/");
    await page.evaluate(() => window.__room!.figer(0));
    await page.waitForTimeout(500);
    await page.screenshot({ path: `${DOSSIER}/accueil_${width}x${height}.png` });
    expect(problemes).toEqual([]);
  });
}

for (const clip of CLIPS) {
  test(`milieu du clip ${clip}`, async ({ page }) => {
    const { duree_s } = extrasPersonnage(await lireGlb("personnage")).animations[clip]!;
    await page.setViewportSize({ width: 1920, height: 1080 });
    const { problemes } = await ouvrir(page, `/?clip=${clip}`);
    await page.evaluate((t) => window.__room!.figer(t), duree_s / 2);
    await page.waitForTimeout(500);
    await page.screenshot({ path: `${DOSSIER}/clip_${clip}.png` });
    expect(problemes).toEqual([]);
  });
}
