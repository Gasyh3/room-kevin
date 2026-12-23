import { describe, expect, it } from "vitest";
import {
  type Cadre,
  cadrerSerre,
  type Ecran,
  estPetit,
  hauteurVisible,
  MARGE_SERREE,
  MARGE_ZONE,
} from "@/lib/cadrage";
import type { Point } from "@/lib/extras";

const ORTHO = 9;
const LARGEUR = 16; // 9 m de haut en 16:9

describe("cadrage de la caméra", () => {
  it("16:9 : hauteur des extras telle quelle", () => {
    expect(hauteurVisible(ORTHO, 1920, 1080)).toBeCloseTo(ORTHO, 10);
  });
  it("plus large que 16:9 : même hauteur", () => {
    expect(hauteurVisible(ORTHO, 3440, 1440)).toBe(ORTHO);
  });
  it.each([
    ["4:3", 1024, 768, 12],
    ["portrait", 390, 844, (LARGEUR * 844) / 390],
  ])("%s : hauteur élargie, largeur gardée", (_nom, l, h, attendu) => {
    const hauteur = hauteurVisible(ORTHO, l, h);
    expect(hauteur).toBeCloseTo(attendu, 10);
    expect((hauteur * l) / h).toBeCloseTo(LARGEUR, 10);
  });
});

describe("petit écran", () => {
  it.each([
    [390, 844, true],
    [844, 390, true],
    [768, 1024, true],
    [1024, 768, false],
    [1280, 720, false],
    [1920, 1080, false],
  ])("%d × %d : %s", (l, h, attendu) => {
    expect(estPetit(l, h)).toBe(attendu);
  });

  // Caméra du salon : 45° d'azimut, 30° d'élévation.
  const [a, e] = [Math.PI / 4, Math.PI / 6];
  const vers: Point = [Math.cos(e) * Math.sin(a), Math.sin(e), Math.cos(e) * Math.cos(a)];
  const boite = { min: [-3, 0, -3.5], max: [3, 2.8, 3.5] } as const;
  const coins = [0, 1, 2, 3, 4, 5, 6, 7].map(
    (k) => [0, 1, 2].map((i) => ((k >> i) & 1 ? boite.max : boite.min)[i]!) as unknown as Point,
  );
  /** Place d'un point à l'écran, en pixels, sans le code du cadrage. */
  const placer = ({ centre, hauteur }: Cadre, ecran: Ecran, p: Point) => {
    const [x, y, z] = p.map((v, i) => v - centre[i]!) as [number, number, number];
    const parMetre = ecran.hauteur / hauteur;
    const droite = x * Math.cos(a) - z * Math.sin(a);
    const haut = y * Math.cos(e) - (x * Math.sin(a) + z * Math.cos(a)) * Math.sin(e);
    return [ecran.largeur / 2 + droite * parMetre, ecran.hauteur / 2 - haut * parMetre] as const;
  };

  const ECRANS = [
    [390, 844],
    [844, 390],
    [768, 1024],
    [320, 568],
    [568, 320],
  ] as const;
  it.each(ECRANS)("%d × %d : boîte entière au-dessus de la barre, aussi grande que possible", (l, h) => {
    const ecran = { largeur: l, hauteur: h, barre: 64 };
    const cadre = cadrerSerre(boite, vers, ecran, MARGE_SERREE);
    const places = coins.map((c) => placer(cadre, ecran, c));
    const [xs, ys] = [places.map(([x]) => x), places.map(([, y]) => y)];
    const [haut, bas] = [l < h ? 64 : 0, h - 64];
    expect(Math.min(...xs)).toBeGreaterThanOrEqual(l * MARGE_SERREE - 1e-6);
    expect(Math.max(...xs)).toBeLessThanOrEqual(l * (1 - MARGE_SERREE) + 1e-6);
    expect(Math.min(...ys)).toBeGreaterThan(haut);
    expect(Math.max(...ys)).toBeLessThan(bas);
    // Au milieu de la place libre, et collée à une des deux marges.
    expect(Math.min(...ys) + Math.max(...ys)).toBeCloseTo(haut + bas, 6);
    const pleine = (Math.max(...ys) - Math.min(...ys)) / (bas - haut);
    const large = (Math.max(...xs) - Math.min(...xs)) / l;
    expect(Math.max(pleine, large)).toBeCloseTo(1 - 2 * MARGE_SERREE, 6);
  });
  it.each(ECRANS)("%d × %d : le pied demandé reste visible, la boîte au milieu de la largeur", (l, h) => {
    const ecran = { largeur: l, hauteur: h, barre: 64 };
    const pied: Point = [5, 0, 6];
    const cadre = cadrerSerre(boite, vers, ecran, MARGE_ZONE, pied);
    const places = coins.map((c) => placer(cadre, ecran, c));
    const [xs, ys] = [places.map(([x]) => x), places.map(([, y]) => y)];
    expect(placer(cadre, ecran, pied)[1]).toBeLessThan(h - 64);
    expect(Math.min(...ys)).toBeGreaterThan(0);
    expect(Math.min(...xs) + Math.max(...xs)).toBeCloseTo(l, 6);
  });
});
