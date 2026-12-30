import {
  BoxGeometry,
  FrontSide,
  Group,
  Mesh,
  MeshStandardMaterial,
  Object3D,
  OrthographicCamera,
  Texture,
  Vector2,
} from "three";
import { describe, expect, it } from "vitest";
import { AMBIANCES } from "@/lib/ambiance";
import { DUREE_ECLAIRAGE, Eclairage } from "@/lib/eclairage";
import { Visee } from "@/lib/visee";

const boite = (nom: string, materiau: MeshStandardMaterial, x: number, z: number, taille = 1) => {
  const m = new Mesh(new BoxGeometry(taille, taille, 0.2), materiau);
  m.name = nom;
  m.position.set(x, 0, z);
  return m;
};
const materiauDe = (o: Object3D) => (o as Mesh).material as MeshStandardMaterial;
const aspect = (o: Object3D) => {
  const m = materiauDe(o);
  return [...m.color.toArray(), ...m.emissive.toArray().map((c) => c * m.emissiveIntensity)];
};

describe("éclairage d'une zone", () => {
  const monter = () => {
    const atlas = new MeshStandardMaterial({ map: new Texture(), color: "#806040", side: FrontSide });
    const a1 = boite("a1", atlas, 0, 0);
    const a2 = boite("a2", atlas, 1, 0);
    const b = boite("b", atlas, 2, 0);
    const dehors = boite("dehors", atlas, 3, 0);
    const eclairage = new Eclairage(
      [
        { cible: "a", noeuds: [a1, a2] },
        { cible: "b", noeuds: [b] },
      ],
      AMBIANCES.jour.survol,
    );
    return { atlas, a1, a2, b, dehors, eclairage };
  };

  it("matériaux propres à chaque zone, textures partagées, matériau hors zone intact", () => {
    const { atlas, a1, a2, b, dehors } = monter();
    expect(materiauDe(dehors)).toBe(atlas);
    expect(materiauDe(a1)).toBe(materiauDe(a2));
    expect(new Set([atlas, materiauDe(a1), materiauDe(b)]).size).toBe(3);
    for (const o of [a1, b]) expect(materiauDe(o).map).toBe(atlas.map);
  });
  it("n'agit que sur sa zone, puis revient exactement à l'état de repos", () => {
    const { a1, b, dehors, eclairage } = monter();
    const repos = aspect(a1);
    expect(eclairage.avancer("a", 0, true)).toBe(false);
    aspect(a1).forEach((v, i) => expect(v).toBeGreaterThan(repos[i]!));
    expect(aspect(b)).toEqual(repos);
    expect(aspect(dehors)).toEqual(repos);
    eclairage.avancer(null, 0, true);
    expect(aspect(a1)).toEqual(repos);
  });
  it("suit la force de l'ambiance, même pendant un survol, sans toucher aux zones éteintes", () => {
    const { a1, b, eclairage } = monter();
    const repos = aspect(a1);
    eclairage.avancer("a", 0, true);
    eclairage.regler({ gain: 3, lueur: 0.1 });
    expect(aspect(a1)[0]).toBeCloseTo(3 * repos[0]!, 6);
    expect(aspect(a1)[3]).toBeCloseTo(0.1, 6);
    expect(aspect(b)).toEqual(repos);
    eclairage.avancer(null, 0, true);
    expect(aspect(a1)).toEqual(repos);
  });
  it("ce qui brille déjà (écran, tour) garde son émission, au survol comme après", () => {
    const image = new Texture();
    const allume = new MeshStandardMaterial({
      color: "#000000",
      emissive: "#ffffff",
      emissiveMap: image,
      emissiveIntensity: 1.7,
    });
    const ecran = boite("ecran", allume, 0, 0);
    const socle = boite("socle", new MeshStandardMaterial({ color: "#101010" }), 1, 0);
    const eclairage = new Eclairage([{ cible: "a", noeuds: [ecran, socle] }], AMBIANCES.nuit.survol);
    const emission = () => {
      const m = materiauDe(ecran);
      return [m.emissive.getHexString(), m.emissiveIntensity, m.emissiveMap];
    };
    const repos = aspect(socle);
    expect(emission()).toEqual(["ffffff", 1.7, image]);
    eclairage.avancer("a", 0, true);
    expect(emission()).toEqual(["ffffff", 1.7, image]);
    aspect(socle).forEach((v, i) => expect(v).toBeGreaterThan(repos[i]!));
    eclairage.regler(AMBIANCES.jour.survol);
    eclairage.avancer(null, 0, true);
    expect(emission()).toEqual(["ffffff", 1.7, image]);
  });
  it("transition courte, instantanée si mouvement réduit", () => {
    const { a1, eclairage } = monter();
    const repos = aspect(a1)[0]!;
    expect(eclairage.avancer("a", DUREE_ECLAIRAGE / 2, false)).toBe(true);
    const milieu = aspect(a1)[0]!;
    expect(eclairage.avancer("a", DUREE_ECLAIRAGE, false)).toBe(false);
    const plein = aspect(a1)[0]!;
    expect(milieu).toBeCloseTo((repos + plein) / 2, 6);
  });
});

describe("visée", () => {
  // Caméra en +z : deux zones, un mur derrière, un décor et le personnage à placer.
  const camera = new OrthographicCamera(-5, 5, 5, -5, 0.1, 50);
  camera.position.z = 20;
  camera.updateMatrixWorld();
  const monter = () => {
    const mat = new MeshStandardMaterial();
    const salon = new Group();
    const personnage = new Group();
    const mur = boite("mur", mat, 0, -5, 20);
    const [a, b] = [boite("a", mat, 0, 2, 0.4), boite("b", mat, 0, 0, 2)];
    const [va, vb] = [boite("va", mat, 0, 2, 1), boite("vb", mat, 0, 0, 2.4)];
    va.visible = vb.visible = false;
    va.userData.cliquable = vb.userData.cliquable = true;
    salon.add(mur, a, b, va, vb);
    const zones = [
      { cible: "a", volume: va, noeuds: [a] },
      { cible: "b", volume: vb, noeuds: [b] },
    ];
    const pret = () => {
      salon.updateMatrixWorld(true);
      personnage.updateMatrixWorld(true);
      const visee = new Visee(salon, zones, personnage);
      return (x: number) => visee.viser(new Vector2(x / 5, 0), camera);
    };
    return { mat, salon, personnage, pret };
  };

  it("deux zones l'une devant l'autre : la plus proche de la caméra gagne", () => {
    expect(monter().pret()(0)).toBe("a");
  });
  it("à côté de l'objet de devant, on voit l'autre zone : c'est elle qui est visée", () => {
    expect(monter().pret()(0.4)).toBe("b");
  });
  it("sur le mur nu, la boîte de clic prend le relais ; plus loin, rien", () => {
    const viser = monter().pret();
    expect(viser(1.1)).toBe("b");
    expect(viser(3)).toBeNull();
  });
  it.each(["meuble", "petit_objet"])("un décor (%s) devant une zone arrête le rayon", (extra) => {
    const { mat, salon, pret } = monter();
    const decor = boite("decor", mat, 0, 4);
    decor.userData[extra] = true;
    salon.add(decor);
    expect(pret()(0)).toBeNull();
  });
  it("boîte de clic d'un décor, inconnue des zones : le rayon la traverse", () => {
    const { mat, salon, pret } = monter();
    const ignoree = boite("ignoree", mat, 1.1, 4, 2.5);
    ignoree.visible = false;
    ignoree.userData.cliquable = true;
    salon.add(ignoree);
    const viser = pret();
    expect([viser(0), viser(1.1), viser(2)]).toEqual(["a", "b", null]);
  });
  it("un décor derrière la boîte de clic n'est pas cliquable non plus", () => {
    const { mat, salon, pret } = monter();
    const decor = boite("decor", mat, 1.6, -2);
    decor.userData.meuble = true;
    salon.add(decor);
    expect(pret()(1.15)).toBeNull();
  });
  it("le personnage devant une zone arrête le rayon ; derrière ou caché, non", () => {
    const { mat, personnage, pret } = monter();
    const corps = boite("corps", mat, 0, 4);
    personnage.add(corps);
    const viser = pret();
    expect(viser(0)).toBeNull();
    corps.visible = false;
    expect(viser(0)).toBe("a");
    corps.visible = true;
    corps.position.z = -2;
    corps.updateMatrixWorld();
    expect(viser(0)).toBe("a");
  });
});
