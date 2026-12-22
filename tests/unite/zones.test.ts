import { Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { type Boite, cadrerBoite, MARGE_ZONE } from "@/lib/cadrage";

// Boîte et direction quelconques, volontairement différentes de celles du salon.
const BOITE: Boite = { min: [-2, 0.5, 1], max: [-1, 2.5, 1.5] };
const VERS = new Vector3().setFromSphericalCoords(1, (55 * Math.PI) / 180, (30 * Math.PI) / 180);

/** Coins de la boîte à l'écran, en pixels depuis le haut à gauche, par la définition même d'une vue. */
function coins(largeur: number, hauteur: number, barre: number, boite = BOITE) {
  const cadre = cadrerBoite(boite, VERS.toArray(), { largeur, hauteur, barre });
  const droite = new Vector3(0, 1, 0).cross(VERS).normalize();
  const haut = VERS.clone().cross(droite);
  const pixels = hauteur / cadre.hauteur;
  const points = [0, 1, 2, 3, 4, 5, 6, 7].map((n) => {
    const coin = new Vector3(...[0, 1, 2].map((i) => ((n >> i) & 1 ? boite.max : boite.min)[i]!));
    coin.sub(new Vector3(...cadre.centre));
    return { x: largeur / 2 + coin.dot(droite) * pixels, y: hauteur / 2 - coin.dot(haut) * pixels };
  });
  return { cadre, xs: points.map((p) => p.x), ys: points.map((p) => p.y) };
}

describe("cadrage d'une zone", () => {
  it.each([
    ["16:9", 1920, 1080],
    ["4:3", 1024, 768],
    ["portrait", 390, 844],
  ])("%s : boîte centrée, entière, avec sa marge et au-dessus de la barre", (_nom, l, h) => {
    const barre = 70;
    const { cadre, xs, ys } = coins(l, h, barre);
    expect(cadre.centre).toEqual([-1.5, 1.5, 1.25]);
    const utile = h - 2 * barre;
    const [gauche, droite] = [Math.min(...xs), Math.max(...xs)];
    const [haut, bas] = [Math.min(...ys), Math.max(...ys)];
    expect(gauche).toBeGreaterThanOrEqual(l * MARGE_ZONE - 1e-6);
    expect(droite).toBeLessThanOrEqual(l * (1 - MARGE_ZONE) + 1e-6);
    expect(haut).toBeGreaterThanOrEqual(barre + utile * MARGE_ZONE - 1e-6);
    expect(bas).toBeLessThanOrEqual(h - barre - utile * MARGE_ZONE + 1e-6);
    // Le plus serré possible : un des deux sens touche exactement sa marge.
    const jeu = Math.min(gauche - l * MARGE_ZONE, haut - barre - utile * MARGE_ZONE);
    expect(jeu).toBeCloseTo(0, 6);
  });
  it("une boîte large est limitée par la largeur en portrait", () => {
    const { xs } = coins(390, 844, 70, { min: [0, 0, 0], max: [4, 0.2, 0.2] });
    expect(Math.min(...xs)).toBeCloseTo(390 * MARGE_ZONE, 6);
  });
  it("écran très bas : la boîte reste entière à l'écran", () => {
    const { ys } = coins(480, 150, 70);
    expect(Math.min(...ys)).toBeGreaterThan(0);
    expect(Math.max(...ys)).toBeLessThan(150);
  });
});
