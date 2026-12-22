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
});
