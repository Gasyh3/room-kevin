import { describe, expect, it } from "vitest";
import type { Cadre } from "@/lib/cadrage";
import { DUREE_TRAJET, Trajet } from "@/lib/trajet";

const A: Cadre = { centre: [0, 1, 0], hauteur: 9 };
const B: Cadre = { centre: [3, 0, -2], hauteur: 2 };
const C: Cadre = { centre: [-3, 1, 2], hauteur: 3 };

function proche(recu: Cadre, attendu: Cadre) {
  recu.centre.forEach((x, i) => expect(x).toBeCloseTo(attendu.centre[i]!, 9));
  expect(recu.hauteur).toBeCloseTo(attendu.hauteur, 9);
}

describe("trajet de la caméra", () => {
  it("part du premier cadre et arrive exactement sur le second", () => {
    const t = new Trajet(A);
    expect(t.fini).toBe(true);
    t.aller(B);
    proche(t.cadre, A);
    t.avancer(DUREE_TRAJET / 2);
    expect(t.fini).toBe(false);
    expect(t.cadre.centre[0]).toBeCloseTo(1.5, 9);
    t.avancer(DUREE_TRAJET);
    expect(t.fini).toBe(true);
    proche(t.cadre, B);
  });
  it("interrompu : ni saut de place ni saut de vitesse, puis arrive sur la dernière vue", () => {
    const pas = 1e-5;
    const x = (t: Trajet) => t.cadre.centre[0];
    const t = new Trajet(A);
    t.aller(B);
    t.avancer(DUREE_TRAJET * 0.4 - pas);
    const x0 = x(t);
    t.avancer(pas);
    const x1 = x(t);
    t.aller(C);
    expect(x(t)).toBeCloseTo(x1, 9);
    t.avancer(pas);
    const [avant, apres] = [(x1 - x0) / pas, (x(t) - x1) / pas];
    expect(avant).toBeGreaterThan(1);
    expect(Math.abs(apres - avant)).toBeLessThan(0.01);
    t.avancer(DUREE_TRAJET);
    proche(t.cadre, C);
  });
  it("posé : arrivé tout de suite, sans élan", () => {
    const t = new Trajet(A);
    t.aller(B);
    t.avancer(0.2);
    t.poser(C);
    expect(t.fini).toBe(true);
    proche(t.cadre, C);
  });
  it("suivi : part et s'arrête en douceur, sans dépasser, au même endroit quel que soit le nombre d'images", () => {
    const finales = [10, 60, 240].map((ips) => {
      const t = new Trajet(A);
      let avant = 0;
      for (let i = 0; i < ips; i++) {
        t.suivre(B, 1 / ips);
        const x = t.cadre.centre[0];
        expect(x).toBeGreaterThan(avant);
        expect(x).toBeLessThan(3);
        avant = x;
      }
      return avant;
    });
    expect(finales[0]).toBeCloseTo(finales[2]!, 9);
    const t = new Trajet(A);
    t.suivre(B, 1e-3);
    expect(t.cadre.centre[0] / 1e-3).toBeLessThan(0.05);
    for (let i = 0; i < 300; i++) t.suivre(B, 1 / 60);
    t.cadre.centre.forEach((x, i) => expect(x).toBeCloseTo(B.centre[i]!, 5));
  });
  it("suivi d'un cadre immobile déjà atteint : rien ne bouge", () => {
    const t = new Trajet(A);
    for (const delta of [0, 0.016, 3]) t.suivre(A, delta);
    expect(t.cadre).toEqual(new Trajet(A).cadre);
  });
  it("changer de vue pendant un suivi : garde la vitesse du moment", () => {
    const pas = 1e-5;
    const t = new Trajet(A);
    for (let i = 0; i < 20; i++) t.suivre(B, 1 / 60);
    const x0 = t.cadre.centre[0];
    t.suivre(B, pas);
    const x1 = t.cadre.centre[0];
    t.aller(C);
    t.avancer(pas);
    const [avant, apres] = [(x1 - x0) / pas, (t.cadre.centre[0] - x1) / pas];
    expect(avant).toBeGreaterThan(1);
    expect(Math.abs(apres - avant)).toBeLessThan(0.01);
    t.avancer(DUREE_TRAJET);
    proche(t.cadre, C);
  });
});
