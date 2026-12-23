import { CanvasTexture, Mesh, MeshStandardMaterial, PlaneGeometry, SRGBColorSpace, Texture } from "three";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AMBIANCES } from "@/lib/ambiance";
import { Eclairage } from "@/lib/eclairage";
import { HOBBYS, type Titre } from "@/lib/hobbys";
import { DUREE_JEU, Imagerie } from "@/lib/imagerie";

type Materiau = MeshStandardMaterial;
const materiau = (m: Mesh) => m.material as Materiau;
const src = (nom: string) => `/images/hobbys/${nom}.webp`;
const POCHETTES = { 1: src("luv-sic-part-2"), 2: src("starboy"), 3: src("live-love-asap") };
const JEUX = ["elden-ring", "league-of-legends", "gta-vi", "nba-2k27"].map(src);

const face = (couleur: string) =>
  new Mesh(new PlaneGeometry(), new MeshStandardMaterial({ color: couleur, roughness: 0.7 }));

function monter({
  echecs = [] as string[],
  musique = HOBBYS.musique as readonly Titre[],
  jeux_video = HOBBYS.jeux_video as readonly Titre[],
} = {}) {
  // Rangs dans le désordre : seul l'extra compte, pas la place dans le modèle.
  const pochettes = [3, 1, 2].map((rang) => ({ rang, face: face("#b3ada3") }));
  const ecran = face("#060608");
  const dessins: unknown[] = [];
  const toiles: { width: number; height: number }[] = [];
  const lire = vi.fn(async (adresse: string) => {
    if (echecs.includes(adresse)) throw new Error("404");
    const texture = new Texture();
    // Assez d'une étiquette à la place de l'image : rien n'est vraiment dessiné ici.
    (texture as { image: unknown }).image = adresse;
    return texture;
  });
  const creerToile = () => {
    const toile = { width: 0, height: 0, getContext: () => ({ drawImage: (i: unknown) => dessins.push(i) }) };
    toiles.push(toile);
    return toile as unknown as HTMLCanvasElement;
  };
  const imagerie = new Imagerie({ pochettes, ecran }, { musique, jeux_video }, lire, creerToile);
  const parRang = (rang: number) => pochettes.find((p) => p.rang === rang)!.face;
  return { imagerie, pochettes, ecran, dessins, toiles, lire, parRang };
}

let alerte: ReturnType<typeof vi.spyOn>;
beforeEach(() => {
  alerte = vi.spyOn(console, "warn").mockImplementation(() => {});
});
afterEach(() => vi.restoreAllMocks());

describe("pochettes", () => {
  it("chaque rang reçoit son album, en blanc, sRGB, flipY = false", async () => {
    const { imagerie, parRang } = monter();
    await imagerie.charger(() => {});
    expect(imagerie.pochettes).toEqual(POCHETTES);
    for (const [rang, adresse] of Object.entries(POCHETTES)) {
      const { map, color, roughness } = materiau(parRang(Number(rang)));
      expect(map!.image).toBe(adresse);
      expect(map!.colorSpace).toBe(SRGBColorSpace);
      expect(map!.flipY).toBe(false);
      expect(color.getHexString()).toBe("ffffff");
      expect(roughness).toBe(0.7);
    }
  });

  it("image retirée de hobbys.ts : la face garde son matériau, les autres gardent leur rang", async () => {
    const musique = HOBBYS.musique.map((t, i) => (i === 1 ? { titre: t.titre, detail: t.detail } : t));
    const { imagerie, parRang } = monter({ musique });
    const avant = parRang(2).material;
    await imagerie.charger(() => {});
    expect(parRang(2).material).toBe(avant);
    expect(imagerie.pochettes).toEqual({ 1: POCHETTES[1], 3: POCHETTES[3] });
  });

  it("image en échec : la face garde son matériau, sans rejet, avec un avertissement", async () => {
    const { imagerie, parRang } = monter({ echecs: [POCHETTES[1]] });
    const avant = parRang(1).material;
    await imagerie.charger(() => {});
    expect(imagerie.prete).toBe(true);
    expect(parRang(1).material).toBe(avant);
    expect(Object.keys(imagerie.pochettes)).toEqual(["2", "3"]);
    expect(alerte).toHaveBeenCalledOnce();
  });
});

describe("télé", () => {
  it("une seule texture de 720 × 405, redessinée à chaque jeu, qui boucle", async () => {
    const { imagerie, ecran, dessins, toiles } = monter();
    expect(imagerie.jeu).toBeNull();
    await imagerie.charger(() => {});
    const { map, toneMapped } = materiau(ecran);
    expect(map).toBeInstanceOf(CanvasTexture);
    expect([map!.colorSpace, map!.flipY, toneMapped]).toEqual([SRGBColorSpace, false, false]);
    expect(toiles).toHaveLength(1);
    expect(toiles[0]).toMatchObject({ width: 720, height: 405 });

    const vus = [imagerie.jeu];
    for (let i = 0; i < JEUX.length; i++) {
      const version = map!.version;
      expect(imagerie.avancer(DUREE_JEU - 0.01, false)).toBe(false);
      expect(imagerie.avancer(0.01, false)).toBe(true);
      expect(materiau(ecran).map).toBe(map);
      expect(map!.version).toBe(version + 1);
      vus.push(imagerie.jeu);
    }
    expect(vus).toEqual([...JEUX, JEUX[0]]);
    expect(dessins).toEqual(vus);
    expect(toiles).toHaveLength(1);
  });

  it("5 s par jeu ; une longue pause n'en fait passer qu'un", async () => {
    expect(DUREE_JEU).toBe(5);
    const { imagerie } = monter();
    await imagerie.charger(() => {});
    imagerie.avancer(3601, false);
    expect(imagerie.jeu).toBe(JEUX[1]);
  });

  it("mouvement réduit : le premier jeu reste, et revient si le réglage change en route", async () => {
    const { imagerie } = monter();
    await imagerie.charger(() => {});
    expect(imagerie.avancer(60, true)).toBe(false);
    expect(imagerie.jeu).toBe(JEUX[0]);
    imagerie.avancer(DUREE_JEU, false);
    expect(imagerie.jeu).toBe(JEUX[1]);
    expect(imagerie.avancer(0.1, true)).toBe(true);
    expect(imagerie.jeu).toBe(JEUX[0]);
  });

  it("figée : ne change plus", async () => {
    const { imagerie } = monter();
    await imagerie.charger(() => {});
    imagerie.figee = true;
    expect(imagerie.avancer(60, false)).toBe(false);
    expect(imagerie.jeu).toBe(JEUX[0]);
  });

  it("jeu retiré ou en échec : sauté ; un seul jeu : fixe", async () => {
    const jeux_video = HOBBYS.jeux_video.map((t, i) => (i === 0 ? { titre: t.titre, detail: t.detail } : t));
    const { imagerie } = monter({ jeux_video, echecs: [JEUX[2]!] });
    await imagerie.charger(() => {});
    const vus = [0, 1, 2].map(() => {
      const { jeu } = imagerie;
      imagerie.avancer(DUREE_JEU, false);
      return jeu;
    });
    expect(vus).toEqual([JEUX[1], JEUX[3], JEUX[1]]);

    const seul = monter({ echecs: JEUX.slice(1) });
    await seul.imagerie.charger(() => {});
    expect(seul.imagerie.avancer(DUREE_JEU, false)).toBe(false);
  });

  it("aucune image : la télé reste éteinte", async () => {
    const { imagerie, ecran, toiles } = monter({ echecs: JEUX });
    const avant = ecran.material;
    await imagerie.charger(() => {});
    expect(imagerie.avancer(60, false)).toBe(false);
    expect(ecran.material).toBe(avant);
    expect(imagerie.jeu).toBeNull();
    expect(toiles).toHaveLength(0);
  });
});

describe("survol", () => {
  const aspect = (m: Mesh) => {
    const { color, emissive, emissiveIntensity } = materiau(m);
    const lueur = emissive ? emissive.toArray().map((c) => c * emissiveIntensity) : [];
    return [...color.toArray(), ...lueur];
  };

  it("les faces imagées ne reçoivent ni gain ni lueur, même posées pendant un survol", async () => {
    const { imagerie, pochettes, ecran, parRang } = monter({ echecs: [POCHETTES[2]] });
    const voisin = face("#806040");
    const noeuds = [...pochettes.map((p) => p.face), ecran, voisin];
    const eclairage = new Eclairage([{ cible: "a", noeuds }], AMBIANCES.jour.survol);
    const repos = noeuds.map(aspect);
    eclairage.avancer("a", 0, true);
    await imagerie.charger(() => {});
    const imagees = [parRang(1), parRang(3), ecran];
    const allumees = imagees.map(aspect);
    expect(aspect(parRang(1))).toEqual([1, 1, 1, 0, 0, 0]);
    // Le reste de la zone, et la face sans image, s'éclairent comme avant.
    for (const m of [voisin, parRang(2)])
      expect(aspect(m)[0]).toBeCloseTo(2 * repos[noeuds.indexOf(m)]![0]!, 6);
    eclairage.avancer(null, 0, true);
    expect(imagees.map(aspect)).toEqual(allumees);
    expect(aspect(voisin)).toEqual(repos.at(-1));
  });
});
