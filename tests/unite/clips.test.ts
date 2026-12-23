import { beforeAll, describe, expect, it } from "vitest";
import { allerRetour, mangaVisible, tempsDansClip } from "@/lib/clips";
import type { ExtrasPersonnage } from "@/lib/extras";
import { CLIPS, extrasPersonnage, lireGlb } from "../outils/reference";

let extras: ExtrasPersonnage;
beforeAll(async () => {
  extras = extrasPersonnage(await lireGlb("personnage"));
});

// Attendu écrit à la main d'après docs/rapports/A08.md §5 : [instant, manga en main].
const ATTENDU: Record<string, [number, "aucun" | "ferme" | "ouvert"][]> = {
  attente: [
    [0, "aucun"],
    [2, "aucun"],
    [4, "aucun"],
  ],
  marche: [
    [0, "aucun"],
    [0.4, "aucun"],
    [0.8, "aucun"],
  ],
  marche_manga: [
    [0, "ferme"],
    [0.4, "ferme"],
    [0.8, "ferme"],
  ],
  prendre_manga: [
    [0, "aucun"],
    [1.39, "aucun"],
    [1.4, "ferme"],
    [2.7, "ferme"],
  ],
  asseoir: [
    [0, "ferme"],
    [3.19, "ferme"],
    [3.2, "ouvert"],
    [4.2, "ouvert"],
  ],
  lire: [
    [0, "ouvert"],
    [3, "ouvert"],
    [6, "ouvert"],
  ],
  se_lever: [
    [0, "ouvert"],
    [0.59, "ouvert"],
    [0.6, "ferme"],
    [3.59, "ferme"],
    [3.6, "aucun"],
    [4.2, "aucun"],
  ],
};

describe("visibilité des mangas", () => {
  it.each(CLIPS)("%s : bons états, bornes comprises", (clip) => {
    const { duree_s, manga } = extras.animations[clip]!;
    for (const [t, attendu] of ATTENDU[clip]!) {
      const vus = ["ferme", "ouvert"].filter((etat) =>
        mangaVisible(manga?.[`personnage__manga_${etat}`], t, duree_s),
      );
      expect(vus, `${clip} à ${t} s`).toEqual(attendu === "aucun" ? [] : [attendu]);
    }
  });
});

describe("temps dans le clip", () => {
  it("rejoue en boucle et garde la dernière image", () => {
    expect(tempsDansClip(0, 4)).toBe(0);
    expect(tempsDansClip(4, 4)).toBe(4);
    expect(tempsDansClip(5, 4)).toBe(1);
  });
});

describe("aller-retour", () => {
  const a = [0, 0, 0] as const;
  const b = [-3, 0, -4] as const;
  it.each([
    ["départ", 0, a, -3, -4],
    ["milieu de l'aller", 2.5, [-1.5, 0, -2], -3, -4],
    ["demi-tour", 5, b, 3, 4],
    ["milieu du retour", 7.5, [-1.5, 0, -2], 3, 4],
    ["deuxième tour", 10, a, -3, -4],
  ] as const)("%s", (_nom, distance, position, versX, versZ) => {
    const p = allerRetour(distance, a, b);
    p.position.forEach((x, i) => expect(x).toBeCloseTo(position[i]!, 10));
    // Le regard (+z tourné de rotationY) suit la marche.
    expect(Math.sin(p.rotationY) * 5).toBeCloseTo(versX, 10);
    expect(Math.cos(p.rotationY) * 5).toBeCloseTo(versZ, 10);
  });
});
