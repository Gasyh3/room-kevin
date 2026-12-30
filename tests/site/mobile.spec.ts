import { expect as attendre, test } from "@playwright/test";
import { OMBRES } from "../../src/lib/ambiance";
import { commandes } from "../outils/controles";
import { imagesPosees } from "../outils/faces";
import { ouvrir } from "../outils/page";
import { cadre, corpsEntier, deuxImages, hautBarre } from "../outils/places";
import { ciblesDe } from "../../src/lib/vues";
import { coinsDeLaPiece, coinsDesZones, coinsDuSalon } from "../outils/reference";

const expect = attendre.configure({ timeout: 20_000 });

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
        "Salon",
        "Bureau",
        "Ambiance",
        "Mettre les animations en pause",
        "Version texte",
        "Mentions",
      ]);

      // Vue Manga, panneau fermé : tout le corps, du départ à la lecture.
      for (let i = 0; i < 2; i++) await page.keyboard.press("ArrowRight");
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

for (const [width, height, vue, piece] of [
  [390, 844, "musique", "salon"],
  [844, 390, "musique", "salon"],
  [768, 1024, "musique", "salon"],
  ...ciblesDe("bureau").flatMap((vue) => [
    [390, 844, vue, "bureau"] as const,
    [844, 390, vue, "bureau"] as const,
  ]),
] as const)
  test.describe(`vue ${vue}, ${width} × ${height}`, () => {
    test.use({ viewport: { width, height }, screen: { width, height }, isMobile: true, hasTouch: true });
    test("personnage arrivé et zone entiers, hors des boutons et au-dessus de la barre ou du panneau", async ({
      page,
    }) => {
      const { problemes } = await ouvrir(page, `/?piece=${piece}&vue=${vue}`);
      const zone = (await coinsDesZones(piece))[vue]!;
      await page.evaluate(() => window.__room!.figer(25));
      await deuxImages(page);
      expect(await page.evaluate(() => window.__room!.personnage)).toMatchObject({
        zone: vue,
        arrive: true,
      });
      const barre = await hautBarre(page);
      const boutons = (await commandes(page)).filter((c) => c.bottom < barre);
      expect(boutons).toHaveLength(5);
      for (const [qui, place] of [
        ["personnage", await corpsEntier(page)],
        [vue, await cadre(page, zone)],
      ] as const) {
        console.log(`${width}x${height} ${qui} :`, JSON.stringify(place), "barre", barre);
        // Debout, les boutons sont au-dessus ; couché, ils sont à gauche.
        const debout = width < height;
        expect(place.left, qui).toBeGreaterThan(debout ? 0 : Math.max(...boutons.map((c) => c.right)));
        expect(place.right, qui).toBeLessThan(width);
        expect(place.top, qui).toBeGreaterThan(debout ? Math.max(...boutons.map((c) => c.bottom)) : 0);
        expect(place.bottom, qui).toBeLessThan(barre);
      }

      await page.getByRole("button", { name: "Découvrir", exact: true }).tap();
      await page.waitForFunction(() => !window.__room!.enTransition);
      await page
        .locator("[role=dialog]")
        .evaluate((p) => Promise.all(p.getAnimations().map((a) => a.finished)));
      await deuxImages(page);
      const panneau = (await page.getByRole("dialog").boundingBox())!;
      for (const place of [await corpsEntier(page), await cadre(page, zone)]) {
        expect(place.left).toBeGreaterThan(0);
        expect(place.top).toBeGreaterThan(0);
        expect(place.bottom).toBeLessThan(width === 390 ? panneau.y : barre);
        expect(place.right).toBeLessThan(width === 390 ? width : panneau.x);
      }
      expect(problemes).toEqual([]);
    });
  });

test.describe("bureau entier au doigt", () => {
  test.use({ screen: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  test("vue d'ensemble : toute la pièce, au-dessus de la barre, debout et couché", async ({ page }) => {
    const { problemes } = await ouvrir(page, "/?piece=bureau");
    await page.evaluate(() => window.__room!.figer(0));
    for (const [width, height] of [
      [390, 844],
      [844, 390],
    ] as const) {
      await page.setViewportSize({ width, height });
      await page.waitForFunction((l) => document.querySelector("canvas")!.clientWidth === l, width);
      await deuxImages(page);
      const [barre, bureau] = [await hautBarre(page), await cadre(page, await coinsDeLaPiece("bureau"))];
      console.log(`${width}x${height} bureau :`, JSON.stringify(bureau), "barre", barre);
      expect(bureau.left).toBeGreaterThan(0);
      expect(bureau.right).toBeLessThan(width);
      expect(bureau.top).toBeGreaterThan(0);
      expect(bureau.bottom).toBeLessThan(barre);
    }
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
