// Luminance relative (0 à 1, WCAG) de quelques surfaces du salon, vue d'ensemble figée à l'instant 0.
import type { Page } from "@playwright/test";
import type { Point } from "../../src/lib/extras";
import { couleurs, type Pixel, relever } from "./visibles";

const luminance = ([r, v, b]: number[]) => {
  const [lr, lv, lb] = [r!, v!, b!].map((c) => {
    const x = c / 255;
    return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * lr! + 0.7152 * lv! + 0.0722 * lb!;
};

/** Points du personnage debout, dans son repère (x vers sa gauche, y en haut, z devant lui), en mètres. */
const PERSONNAGE: Record<string, Point[]> = {
  visage: [-0.03, 0, 0.03].map((x) => [x, 0.965, 0.16]),
  verres: [-0.07, 0.05].map((x) => [x, 1.03, 0.16]),
  sweat: [-0.08, 0, 0.08].map((x) => [x, 0.7, 0.13]),
  short: [-0.09, 0.09].map((x) => [x, 0.42, 0.1]),
};

/** Moyenne de chaque surface ; `rvb` : la couleur moyenne, pour vérifier où l'on mesure. */
export async function mesurerSurfaces(page: Page) {
  const { pixelsDe } = await relever(page);
  const { x, y } = await page.evaluate(() => ({ x: innerWidth, y: innerHeight }));
  const projetes = await page.evaluate((points) => {
    const room = window.__room!;
    const { position, rotationYDeg } = room.mesurer().racine;
    const [c, s] = [Math.cos((rotationYDeg * Math.PI) / 180), Math.sin((rotationYDeg * Math.PI) / 180)];
    return Object.entries(points).map(([nom, liste]) => [
      nom,
      liste.map(([px, py, pz]) =>
        room.projeter([position[0] + c * px + s * pz, position[1] + py, position[2] - s * px + c * pz]),
      ),
    ]) as [string, (readonly [number, number, number])[]][];
  }, PERSONNAGE);
  const zones: Record<string, Pixel[]> = {
    canape: pixelsDe(["salon__canape"]),
    fauteuil: pixelsDe(["salon__fauteuil"]),
    guitare: pixelsDe(["salon__guitare"], 2, 1),
    sol: pixelsDe(["salon__statique"], 12).filter((p) => p.y > 0.72 * y),
  };
  for (const [nom, liste] of projetes)
    zones[nom] = liste.map(([px, py]) => ({ x: ((px + 1) / 2) * x, y: ((1 - py) / 2) * y }));
  const noms = Object.keys(zones);
  const toutes = await couleurs(
    page,
    noms.flatMap((n) => zones[n]!),
  );
  let i = 0;
  return Object.fromEntries(
    noms.map((nom) => {
      const lues = zones[nom]!.map(() => toutes[i++]!);
      const moyenne = (f: (c: number[]) => number) => lues.reduce((s, c) => s + f(c), 0) / lues.length;
      return [
        nom,
        { luminance: moyenne(luminance), rvb: [0, 1, 2].map((k) => Math.round(moyenne((c) => c[k]!))) },
      ];
    }),
  );
}

type Surface = "canape" | "fauteuil" | "guitare" | "sol" | "visage" | "verres" | "sweat" | "short";

export async function luminances(page: Page) {
  const surfaces = await mesurerSurfaces(page);
  return Object.fromEntries(
    Object.entries(surfaces).map(([nom, s]) => [nom, Number(s.luminance.toFixed(4))]),
  ) as Record<Surface, number>;
}
