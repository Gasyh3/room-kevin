import { getBounds } from "@gltf-transform/core";
import { expect, type Page, test } from "@playwright/test";
import type { Point } from "../../src/lib/extras";
import { lireGlb } from "../outils/reference";
import { ouvrir } from "../outils/page";

const NOMS: Record<string, string> = {
  guitare: "Guitare",
  jeux_video: "Jeux vidéo",
  manga: "Manga",
  musique: "Musique",
};
const ZONES = Object.keys(NOMS);

const etat = (page: Page) =>
  page.evaluate(() => ({ vue: window.__room!.vue, enTransition: window.__room!.enTransition }));

/** Attend la fin du mouvement, puis vérifie la vue et le nom affiché. */
async function arrivee(page: Page, vue: string) {
  await page.waitForFunction((v) => window.__room!.vue === v && !window.__room!.enTransition, vue);
  const nom = page.getByRole("navigation", { name: "Vues" }).locator("[aria-live=polite]");
  await expect(nom).toHaveText(vue === "ensemble" ? "Salon, vue d'ensemble" : NOMS[vue]!);
}

/** Huit coins de chaque zone de clic, lus dans le GLB sans three. */
async function coinsDesZones(): Promise<Record<string, Point[]>> {
  const noeuds = (await lireGlb("salon")).getRoot().listNodes();
  const zones = noeuds.filter((n) => n.getExtras().cliquable);
  return Object.fromEntries(
    zones.map((n) => {
      const { min, max } = getBounds(n);
      const coins = [0, 1, 2, 3, 4, 5, 6, 7].map(
        (k) => [0, 1, 2].map((i) => ((k >> i) & 1 ? max : min)[i]!) as unknown as Point,
      );
      return [n.getExtras().cible as string, coins];
    }),
  );
}

test("boutons : suivante, précédente, vue d'ensemble", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/");
  await arrivee(page, "ensemble");
  const bouton = (name: string) => page.getByRole("button", { name, exact: true });
  for (const vue of [...ZONES, "guitare"]) {
    await bouton("Zone suivante").click();
    await arrivee(page, vue);
  }
  await bouton("Zone précédente").click();
  await arrivee(page, "musique");
  await bouton("Vue d'ensemble").click();
  await arrivee(page, "ensemble");
  await bouton("Zone précédente").click();
  await arrivee(page, "musique");
  expect(problemes).toEqual([]);
});

test("clavier : flèches en boucle, Échap, focus visible", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/");
  await page.keyboard.press("ArrowLeft");
  await arrivee(page, "musique");
  await page.keyboard.press("ArrowRight");
  await arrivee(page, "guitare");
  await page.keyboard.press("Escape");
  await arrivee(page, "ensemble");
  await page.keyboard.press("ArrowRight");
  await arrivee(page, "guitare");
  // Alt + flèche est laissé au navigateur.
  await page.keyboard.press("Alt+ArrowUp");
  expect((await etat(page)).vue).toBe("guitare");

  await page.keyboard.press("Tab");
  const premier = page.getByRole("button", { name: "Zone précédente" });
  await expect(premier).toBeFocused();
  expect(await premier.evaluate((b) => getComputedStyle(b).outlineStyle)).toBe("solid");
  await page.keyboard.press("Enter");
  await arrivee(page, "musique");
  expect(problemes).toEqual([]);
});

test("changer de vue pendant le mouvement : finit sur la dernière demande", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/");
  await page.keyboard.press("ArrowRight");
  expect(await etat(page)).toEqual({ vue: "guitare", enTransition: true });
  await page.waitForTimeout(150);
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowRight");
  expect(await etat(page)).toEqual({ vue: "manga", enTransition: true });
  await arrivee(page, "manga");
  const coins = (await coinsDesZones()).manga!;
  const xs = await page.evaluate((c) => c.map((p) => window.__room!.projeter(p)[0]), coins);
  expect(Math.max(...xs) + Math.min(...xs)).toBeCloseTo(0, 4);
  expect(problemes).toEqual([]);
});

test("?vue= : ouverture directe, valeur inconnue, et ?clip= en même temps", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/?vue=manga&clip=lire");
  expect(await etat(page)).toEqual({ vue: "manga", enTransition: false });
  expect(await page.evaluate(() => window.__room!.clip)).toBe("lire");
  await arrivee(page, "manga");
  expect(await page.evaluate(() => window.__room!.cibles)).toEqual(ZONES);

  await page.goto("/?vue=grenier");
  await page.waitForFunction(() => window.__room?.pret);
  await arrivee(page, "ensemble");
  expect(problemes).toEqual([]);
});

test.describe("mouvement réduit", () => {
  test.use({ contextOptions: { reducedMotion: "reduce" } });
  test("la caméra arrive en une image", async ({ page }) => {
    const { problemes } = await ouvrir(page, "/");
    const coin = (await coinsDesZones()).guitare![0]!;
    // Place d'un point à l'écran à chaque image, de la demande à la fin annoncée.
    const places = await page.evaluate(async (point) => {
      const room = window.__room!;
      const liste = [room.projeter(point)[0]];
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight" }));
      do {
        await new Promise((ok) => requestAnimationFrame(ok));
        liste.push(room.projeter(point)[0]);
      } while (room.enTransition);
      return liste;
    }, coin);
    // Deux places seulement : celle de départ et celle d'arrivée.
    expect(new Set(places.map((x) => x.toFixed(6))).size).toBe(2);
    await arrivee(page, "guitare");
    expect(problemes).toEqual([]);
  });
});

for (const [width, height] of [
  [1920, 1080],
  [1024, 768],
  [390, 844],
] as const) {
  test(`${width} × ${height} : zones entières, hors de la barre`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const { problemes } = await ouvrir(page, "/");
    // Image figée : le rendu logiciel en grand format est lent.
    await page.evaluate(() => window.__room!.figer(0));
    const zones = await coinsDesZones();
    expect(Object.keys(zones).sort()).toEqual([...ZONES].sort());
    const nav = page.getByRole("navigation", { name: "Vues" });
    for (const vue of ZONES) {
      await page.keyboard.press("ArrowRight");
      await arrivee(page, vue);
      const barre = (await nav.locator("> div").boundingBox())!;
      const points = await page.evaluate((c) => c.map((p) => window.__room!.projeter(p)), zones[vue]!);
      const xs = points.map(([x]) => ((x + 1) / 2) * width);
      const ys = points.map(([, y]) => ((1 - y) / 2) * height);
      const [gauche, droite, haut, bas] = [
        Math.min(...xs),
        Math.max(...xs),
        Math.min(...ys),
        Math.max(...ys),
      ];
      console.log(
        `${width}x${height} ${vue} : x ${gauche.toFixed(0)}–${droite.toFixed(0)}, y ${haut.toFixed(0)}–${bas.toFixed(0)}, haut de la barre ${barre.y.toFixed(0)}`,
      );
      expect(gauche).toBeGreaterThan(0);
      expect(droite).toBeLessThan(width);
      expect(haut).toBeGreaterThan(0);
      expect(bas).toBeLessThan(barre.y);
      expect(barre.x).toBeGreaterThanOrEqual(0);
      expect(barre.x + barre.width).toBeLessThanOrEqual(width);
      // Les profondeurs restent entre les plans de coupe de la caméra.
      for (const [, , z] of points) expect(Math.abs(z)).toBeLessThan(1);
    }
    expect(problemes).toEqual([]);
  });
}
