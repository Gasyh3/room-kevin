import { expect as attendre, type Page, test } from "@playwright/test";
import { OMBRES } from "../../src/lib/ambiance";
import type { Point } from "../../src/lib/extras";
import { commandes } from "../outils/controles";
import { imagesPosees } from "../outils/faces";
import { ouvrir } from "../outils/page";
import { coinsDesZones, coinsDuSalon } from "../outils/reference";

const expect = attendre.configure({ timeout: 20_000 });

/** Rectangle qui entoure ces points de la scène, en pixels. */
const cadre = (page: Page, points: readonly Point[]) =>
  page.evaluate((points) => {
    const places = points.map((p) => window.__room!.projeter(p));
    const [xs, ys] = [
      places.map(([x]) => ((x + 1) / 2) * innerWidth),
      places.map(([, y]) => ((1 - y) / 2) * innerHeight),
    ];
    return { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) };
  }, points);
const hautBarre = (page: Page) =>
  page.evaluate(() => document.querySelector("nav > div")!.getBoundingClientRect().top);
const deuxImages = (page: Page) =>
  page.evaluate(() => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok))));

for (const [width, height, ombres] of [
  [390, 844, OMBRES.tailleTelephone],
  [844, 390, OMBRES.tailleTelephone],
  [768, 1024, OMBRES.taille],
] as const)
  test.describe(`${width} × ${height}, au doigt`, () => {
    test.use({ viewport: { width, height }, screen: { width, height }, isMobile: true, hasTouch: true });

    test("salon entier et serré, bonnet jamais derrière la barre, commandes entières de 44 px", async ({
      page,
    }) => {
      const { problemes } = await ouvrir(page, "/");
      await page.evaluate(() => window.__room!.figer(0));
      expect(await page.evaluate(() => window.__room!.tailleOmbres)).toBe(ombres);

      const barre = await hautBarre(page);
      const salon = await cadre(page, await coinsDuSalon());
      console.log(`${width}x${height} salon :`, JSON.stringify(salon), "barre", barre);
      expect(salon.left).toBeGreaterThan(0);
      expect(salon.right).toBeLessThan(width);
      expect(salon.top).toBeGreaterThan(0);
      expect(salon.bottom).toBeLessThan(barre);
      if (width < height) expect(salon.right - salon.left).toBeGreaterThan(0.93 * width);
      else expect(salon.bottom - salon.top).toBeGreaterThan(0.9 * barre);

      const verifierCommandes = async () => {
        const liste = await commandes(page);
        for (const [i, a] of liste.entries()) {
          expect(Math.min(a.right - a.left, a.bottom - a.top), a.nom).toBeGreaterThanOrEqual(44);
          expect(Math.min(a.left, a.top, width - a.right, height - a.bottom), a.nom).toBeGreaterThanOrEqual(
            0,
          );
          for (const b of liste.slice(i + 1))
            expect(
              a.right <= b.left || b.right <= a.left || a.bottom <= b.top || b.bottom <= a.top,
              `${a.nom} et ${b.nom}`,
            ).toBe(true);
        }
        return liste.map((c) => c.nom);
      };
      expect(await verifierCommandes()).toEqual([
        "Zone précédente",
        "Zone suivante",
        "Vue d'ensemble",
        "Ambiance",
        "Mettre la télé en pause",
        "Version texte",
      ]);

      // Vue Manga, panneau fermé : tout le corps, du départ à la lecture.
      for (let i = 0; i < 3; i++) await page.keyboard.press("ArrowRight");
      await page.waitForFunction(() => !window.__room!.enTransition);
      for (const t of [0, 0.5, 1, 2, 4, 6, 7.5, 13, 25]) {
        await page.evaluate((t) => window.__room!.figer(t), t);
        await deuxImages(page);
        const { position, haut } = await page.evaluate(() => {
          const { racine, boite } = window.__room!.mesurer();
          return { position: racine.position, haut: boite.max[1] };
        });
        const [x, y, z] = position;
        const corps = await cadre(page, [
          [x, y, z],
          [x, y + haut, z],
        ]);
        expect(corps.top, `bonnet à ${t} s`).toBeGreaterThan(0);
        expect(corps.bottom, `pieds à ${t} s`).toBeLessThan(barre);
      }

      // Panneau ouvert : la zone reste visible à côté ou au-dessus.
      const zones = await coinsDesZones();
      await page.keyboard.press("ArrowLeft");
      await page.getByRole("button", { name: "Découvrir", exact: true }).tap();
      await page.waitForFunction(() => !window.__room!.enTransition);
      await page
        .locator("[role=dialog]")
        .evaluate((p) => Promise.all(p.getAnimations().map((a) => a.finished)));
      const zone = await cadre(page, zones.jeux_video!);
      const panneau = (await page.getByRole("dialog").boundingBox())!;
      if (width === 390) expect(zone.bottom).toBeLessThan(panneau.y);
      else expect(zone.right).toBeLessThan(panneau.x);
      expect(await verifierCommandes()).toContain("Fermer");
      expect(problemes).toEqual([]);
    });
  });

test.describe("téléphone tourné pendant la visite", () => {
  test.use({
    viewport: { width: 375, height: 667 },
    screen: { width: 375, height: 667 },
    isMobile: true,
    hasTouch: true,
  });
  test("le panneau passe sur le côté, le salon se recadre, la carte d'ombres reste", async ({ page }) => {
    const { problemes } = await ouvrir(page, "/?vue=manga");
    await imagesPosees(page);
    await page.evaluate(() => window.__room!.figer(0));
    await page.getByRole("button", { name: "Découvrir", exact: true }).tap();
    const enBas = await page.evaluate(() => window.__room!.panneau.reserve);
    expect(enBas.droite).toBe(0);

    await page.setViewportSize({ width: 667, height: 375 });
    await expect
      .poll(() => page.evaluate(() => window.__room!.panneau.reserve))
      .toMatchObject({ bas: 0, droite: expect.any(Number) });
    const liste = page.locator("[role=dialog] > div");
    expect((await liste.boundingBox())!.height).toBeGreaterThan(200);
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => window.__room!.vue === "ensemble" && !window.__room!.enTransition);
    const salon = await cadre(page, await coinsDuSalon());
    expect(salon.top).toBeGreaterThan(0);
    expect(salon.bottom).toBeLessThan(await hautBarre(page));
    expect(await page.evaluate(() => window.__room!.memoire.textures)).toBe(36);
    expect(await page.evaluate(() => window.__room!.tailleOmbres)).toBe(OMBRES.tailleTelephone);
    expect(problemes).toEqual([]);
  });
});
