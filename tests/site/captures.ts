// Lancé par `npm run captures` : images de docs/captures/p02/ (non versionné).
import { expect, test } from "@playwright/test";
import { ouvrir } from "../outils/page";

const DOSSIER = "docs/captures/p02";

for (const vue of ["ensemble", "guitare", "jeux_video", "manga", "musique"]) {
  for (const [width, height] of [
    [1920, 1080],
    [390, 844],
  ] as const) {
    test(`${vue} ${width} × ${height}`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      const { problemes } = await ouvrir(page, `/?vue=${vue}`);
      expect(await page.evaluate(() => window.__room!.vue)).toBe(vue);
      await page.evaluate(() => window.__room!.figer(0));
      await page.waitForTimeout(500);
      await page.screenshot({ path: `${DOSSIER}/${vue}_${width}x${height}.png` });
      expect(problemes).toEqual([]);
    });
  }
}
