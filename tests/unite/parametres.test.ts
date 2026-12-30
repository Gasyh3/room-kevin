import { describe, expect, it } from "vitest";
import { estEssai, lireParametres, lirePiece } from "@/lib/parametres";
import { FACTEUR_MARCHE } from "@/lib/clips";
import { CLIPS } from "../outils/reference";

const MARCHES = ["marche", "marche_manga"];
const lire = (recherche: string) => lireParametres(recherche, CLIPS, MARCHES);

describe("paramètres d'adresse", () => {
  it("sans paramètre : attente, vitesse 1", () => {
    expect(lire("")).toEqual({ clip: "attente", vitesse: 1 });
  });
  it.each(CLIPS)("clip=%s reconnu", (clip) => {
    expect(lire(`?clip=${clip}`)).toEqual({ clip, vitesse: MARCHES.includes(clip) ? 1.3 : 1 });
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
  it("facteur de marche : 1,3 fois la vitesse des extras", () => {
    expect(FACTEUR_MARCHE).toBe(1.3);
  });
  it.each(MARCHES)("%s : vitesse=1 redonne la vitesse des extras, une valeur inconnue garde 1,3", (clip) => {
    expect(lire(`?clip=${clip}&vitesse=1`).vitesse).toBe(1);
    expect(lire(`?clip=${clip}&vitesse=vite`).vitesse).toBe(FACTEUR_MARCHE);
  });
});

describe("page d'essai", () => {
  it.each([
    ["?clip=lire", true],
    ["?clip=attente&vue=manga", true],
    ["", false],
    ["?vue=manga", false],
    ["?clip=danser", false],
  ])("« %s » : %s", (recherche, essai) => {
    expect(estEssai(recherche, ["attente", "lire"])).toBe(essai);
  });
});

describe("lecture de ?piece=", () => {
  it.each([
    ["", "salon"],
    ["?piece=salon", "salon"],
    ["?piece=bureau", "bureau"],
    ["?piece=bureau&vue=projets", "bureau"],
    ["?vue=projets&piece=bureau", "bureau"],
    // Pas encore livrée, inconnue, mal écrite : le salon.
    ["?piece=chambre", "salon"],
    ["?piece=", "salon"],
    ["?piece=Bureau", "salon"],
    ["?piece=constructor", "salon"],
    // La page d'essai des clips se sert des points du salon.
    ["?piece=bureau&clip=lire", "salon"],
    ["?piece=bureau&clip=inconnu", "salon"],
  ])("« %s » : %s", (recherche, piece) => {
    expect(lirePiece(recherche)).toBe(piece);
  });
});
