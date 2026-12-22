import { describe, expect, it } from "vitest";
import { lireParametres } from "@/lib/parametres";
import { CLIPS } from "../outils/reference";

const lire = (recherche: string) => lireParametres(recherche, CLIPS);

describe("paramètres d'adresse", () => {
  it("sans paramètre : attente, vitesse 1", () => {
    expect(lire("")).toEqual({ clip: "attente", vitesse: 1 });
  });
  it.each(CLIPS)("clip=%s reconnu", (clip) => {
    expect(lire(`?clip=${clip}`)).toEqual({ clip, vitesse: 1 });
  });
  it.each(["", "danse", "Marche", "constructor"])("clip inconnu « %s » : attente", (clip) => {
    expect(lire(`?clip=${clip}`).clip).toBe("attente");
  });
  it.each([
    ["0.5", 0.5],
    ["1.5", 1.5],
    ["2", 2],
  ])("vitesse=%s acceptée", (texte, attendu) => {
    expect(lire(`?clip=marche&vitesse=${texte}`)).toEqual({ clip: "marche", vitesse: attendu });
  });
  it.each(["", "0", "0.49", "2.01", "-1", "vite", "NaN", "Infinity", "1,5"])(
    "vitesse inconnue « %s » : 1",
    (texte) => {
      expect(lire(`?vitesse=${texte}`).vitesse).toBe(1);
    },
  );
});
