import { describe, expect, it } from "vitest";
import { lireVue } from "@/lib/parametres";
import { SCENE_DEPART, SCENES } from "@/lib/scenes";
import { ENSEMBLE, nomZone, ordonner, voisine } from "@/lib/vues";
import urls from "@/genere/modeles.json";

const CIBLES = ["guitare", "jeux_video", "manga", "musique"];
const boite = { min: [0, 0, 0], max: [1, 1, 1] } as const;

describe("ordre des vues", () => {
  it("range les zones dans l'ordre de la navigation, quel que soit celui du GLB", () => {
    const zones = ["musique", "manga", "guitare", "jeux_video"].map((cible) => ({ cible, boite }));
    expect(ordonner(zones).map((z) => z.cible)).toEqual(CIBLES);
  });
  it("noms affichés", () => {
    expect(CIBLES.map(nomZone)).toEqual(["Guitare", "Jeux vidéo", "Manga", "Musique"]);
  });
  it("refuse une zone sans nom", () => {
    expect(() => ordonner([{ cible: "piano", boite }])).toThrow("piano");
  });
  it("suivante : de l'ensemble à la première, puis en boucle sur les zones", () => {
    const parcours = [ENSEMBLE];
    for (let i = 0; i < 5; i++) parcours.push(voisine(CIBLES, parcours.at(-1)!, 1));
    expect(parcours).toEqual([ENSEMBLE, ...CIBLES, "guitare"]);
  });
  it("précédente : de l'ensemble à la dernière, puis en boucle sur les zones", () => {
    const parcours = [ENSEMBLE];
    for (let i = 0; i < 5; i++) parcours.push(voisine(CIBLES, parcours.at(-1)!, -1));
    expect(parcours).toEqual([ENSEMBLE, ...CIBLES.toReversed(), "musique"]);
  });
  it("scène sans zone : reste sur l'ensemble", () => {
    expect([voisine([], ENSEMBLE, 1), voisine([], ENSEMBLE, -1)]).toEqual([ENSEMBLE, ENSEMBLE]);
  });
});

describe("lecture de ?vue=", () => {
  it.each(CIBLES)("vue=%s reconnue", (vue) => {
    expect(lireVue(`?vue=${vue}`, CIBLES)).toBe(vue);
  });
  it.each(["", "?vue=", "?vue=ensemble", "?vue=piano", "?vue=Manga", "?vue=constructor"])(
    "« %s » : ensemble",
    (recherche) => {
      expect(lireVue(recherche, CIBLES)).toBe(ENSEMBLE);
    },
  );
  it("se combine avec ?clip=", () => {
    expect(lireVue("?clip=lire&vue=musique", CIBLES)).toBe("musique");
  });
});

describe("registre des scènes", () => {
  it("quatre scènes, seul le salon est disponible", () => {
    expect(Object.keys(SCENES)).toEqual(["salon", "bureau", "chambre", "exterieur"]);
    const disponibles = Object.entries(SCENES).filter(([, s]) => s.disponible);
    expect(disponibles.map(([nom]) => nom)).toEqual([SCENE_DEPART]);
  });
  it("une scène est disponible si, et seulement si, son modèle est livré", () => {
    for (const [nom, { disponible }] of Object.entries(SCENES)) expect(nom in urls, nom).toBe(disponible);
  });
});
