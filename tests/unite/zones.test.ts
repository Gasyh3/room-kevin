import { Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { type Boite, cadrerBoite, MARGE_ZONE, type Reserve } from "@/lib/cadrage";

// Boîte et direction quelconques, volontairement différentes de celles du salon.
const BOITE: Boite = { min: [-2, 0.5, 1], max: [-1, 2.5, 1.5] };
const VERS = new Vector3().setFromSphericalCoords(1, (55 * Math.PI) / 180, (30 * Math.PI) / 180);

/** Coins de la boîte à l'écran, en pixels depuis le haut à gauche, par la définition même d'une vue. */
function coins(largeur: number, hauteur: number, barre: number, boite = BOITE, panneau?: Reserve) {
  const cadre = cadrerBoite(boite, VERS.toArray(), { largeur, hauteur, barre, panneau });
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

describe("cadrage d'une zone, panneau ouvert", () => {
  const BARRE = 70;
  it.each([
    ["à droite, 16:9", 1920, 1080, { droite: 400, bas: 0 }],
    ["à droite, 4:3", 1024, 768, { droite: 336, bas: 0 }],
    ["en bas, portrait", 390, 844, { droite: 0, bas: 410 }],
  ])("%s : boîte au milieu de la place libre, avec la même marge", (_nom, largeur, hauteur, panneau) => {
    const { xs, ys } = coins(largeur, hauteur, BARRE, BOITE, panneau);
    const libre = { l: largeur - panneau.droite, h: hauteur - Math.max(panneau.bas, BARRE) };
    const [gauche, droite] = [Math.min(...xs), Math.max(...xs)];
    const [haut, bas] = [Math.min(...ys), Math.max(...ys)];
    expect((gauche + droite) / 2).toBeCloseTo(libre.l / 2, 6);
    expect((haut + bas) / 2).toBeCloseTo(libre.h / 2, 6);
    const jeu = [gauche - libre.l * MARGE_ZONE, haut - libre.h * MARGE_ZONE];
    expect(Math.min(...jeu)).toBeCloseTo(0, 6);
  });
});

describe("deux boîtes à montrer ensemble", () => {
  const VOISINE: Boite = { min: [0.5, 0, 2], max: [1, 1.8, 2.6] };
  const DROITE = new Vector3(0, 1, 0).cross(VERS).normalize();
  const HAUT = VERS.clone().cross(DROITE);
  it.each([
    ["portrait", 390, 844, undefined],
    ["tablette", 768, 1024, undefined],
    ["portrait, panneau en bas", 390, 844, { droite: 0, bas: 410 }],
    ["tablette, panneau à droite", 768, 1024, { droite: 336, bas: 0 }],
  ])(
    "%s : entières toutes les deux, au milieu de la place libre, aussi serré que possible",
    (_nom, l, h, panneau) => {
      const barre = 70;
      const cadre = cadrerBoite(BOITE, VERS.toArray(), { largeur: l, hauteur: h, barre, panneau }, VOISINE);
      const [xs, ys]: [number[], number[]] = [[], []];
      for (const { min, max } of [BOITE, VOISINE])
        for (let n = 0; n < 8; n++) {
          const coin = new Vector3(...[0, 1, 2].map((i) => ((n >> i) & 1 ? max : min)[i]!));
          coin.sub(new Vector3(...cadre.centre));
          xs.push(l / 2 + (coin.dot(DROITE) * h) / cadre.hauteur);
          ys.push(h / 2 - (coin.dot(HAUT) * h) / cadre.hauteur);
        }
      const dessus = panneau ? 0 : barre;
      const libre = { l: l - (panneau?.droite ?? 0), h: h - Math.max(panneau?.bas ?? 0, barre) - dessus };
      const [gauche, haut] = [Math.min(...xs), Math.min(...ys) - dessus];
      expect(gauche + Math.max(...xs)).toBeCloseTo(libre.l, 6);
      expect(haut + Math.max(...ys) - dessus).toBeCloseTo(libre.h, 6);
      expect(Math.min(gauche - libre.l * MARGE_ZONE, haut - libre.h * MARGE_ZONE)).toBeCloseTo(0, 6);
    },
  );
});

describe("cadrages de P02, sans panneau", () => {
  // Boîtes du salon (P02 §2), direction et barre fixes ; résultats du code de P02 (f9bd47c), au chiffre près.
  const BOITES: Record<string, Boite> = {
    guitare: { min: [-2.962, 0, 2.338], max: [-2.478, 1.109, 2.822] },
    jeux_video: { min: [0.5, 0.09, -3.49], max: [2.076, 1.27, -3.02] },
    manga: { min: [-3.01, 0, -3.48], max: [-2.6, 1.93, -2.52] },
    musique: { min: [-3.029, 0, 1.07], max: [-2.5, 1.042, 2.33] },
  };
  it.each([
    ["guitare", 1920, 1080, [-2.72, 0.5545, 2.58], 2.1471319330253853],
    ["jeux_video", 1920, 1080, [1.288, 0.68, -3.255], 2.863703243337618],
    ["manga", 1920, 1080, [-2.8049999999999997, 0.965, -3], 3.5597639307183915],
    ["musique", 1920, 1080, [-2.7645, 0.521, 1.7000000000000002], 2.538377319053794],
    ["guitare", 1024, 768, [-2.72, 0.5545, 2.58], 2.290274061893744],
    ["jeux_video", 1024, 768, [1.288, 0.68, -3.255], 3.0546167928934596],
    ["manga", 1024, 768, [-2.8049999999999997, 0.965, -3], 3.7970815260996176],
    ["musique", 1024, 768, [-2.7645, 0.521, 1.7000000000000002], 2.7076024736573805],
    ["guitare", 390, 844, [-2.72, 0.5545, 2.58], 2.2436506256337645],
    ["jeux_video", 390, 844, [1.288, 0.68, -3.255], 4.52017745380485],
    ["manga", 390, 844, [-2.8049999999999997, 0.965, -3], 3.7197837950325896],
    ["musique", 390, 844, [-2.7645, 0.521, 1.7000000000000002], 3.878136507594252],
  ] as const)("%s en %i × %i", (cible, largeur, hauteur, centre, attendue) => {
    const vers = [0.6, 0.5, Math.sqrt(1 - 0.36 - 0.25)] as const;
    const cadre = cadrerBoite(BOITES[cible]!, vers, { largeur, hauteur, barre: 72 });
    expect(cadre).toEqual({ centre, hauteur: attendue });
  });
});
