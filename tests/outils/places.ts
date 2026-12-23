// Places à l'écran, en pixels : points de la scène, personnage, barre.
import type { Page } from "@playwright/test";
import type { Point } from "../../src/lib/extras";

/** Rectangle qui entoure ces points de la scène, en pixels. */
export const cadre = (page: Page, points: readonly Point[]) =>
  page.evaluate((points) => {
    const places = points.map((p) => window.__room!.projeter(p));
    const [xs, ys] = [
      places.map(([x]) => ((x + 1) / 2) * innerWidth),
      places.map(([, y]) => ((1 - y) / 2) * innerHeight),
    ];
    return { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) };
  }, points);
export const hautBarre = (page: Page) =>
  page.evaluate(() => document.querySelector("nav > div")!.getBoundingClientRect().top);
export const deuxImages = (page: Page) =>
  page.evaluate(() => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok))));

/** Corps du personnage à l'écran, en pixels : sa boîte, telle qu'il est posé. */
export const corpsEntier = async (page: Page) => {
  const { racine, boite } = await page.evaluate(() => window.__room!.mesurer());
  const angle = (racine.rotationYDeg * Math.PI) / 180;
  const [cos, sin] = [Math.cos(angle), Math.sin(angle)];
  const [px, py, pz] = racine.position;
  const coins = [boite.min, boite.max].flatMap(([x]) =>
    [boite.min, boite.max].flatMap(([, y]) =>
      [boite.min, boite.max].map(([, , z]): Point => [
        cos * x + sin * z + px,
        y + py,
        -sin * x + cos * z + pz,
      ]),
    ),
  );
  return cadre(page, coins);
};
