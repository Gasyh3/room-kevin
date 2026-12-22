import { describe, expect, it } from "vitest";
import { hauteurVisible } from "@/lib/cadrage";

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
