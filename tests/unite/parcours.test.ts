import type { Document } from "@gltf-transform/core";
import { beforeAll, describe, expect, it } from "vitest";
import { angleEntre, chemin, Courbe, RAYON_VIRAGE } from "@/lib/parcours";
import { avancer, estArrive, etatInitial, type Monde, poseDe } from "@/lib/visite";
import { type Bloc, blocs, corps, degagement, distanceAuSol, enfoncement, mondeGlb } from "../outils/monde";
import { lireGlb, noeudGlb } from "../outils/reference";

let personnage: Document;
let salon: Document;
let monde: Monde;
let meubles: Bloc[];
let bureau: Document;
beforeAll(async () => {
  [salon, bureau, personnage] = await Promise.all([
    lireGlb("salon"),
    lireGlb("bureau"),
    lireGlb("personnage"),
  ]);
  monde = mondeGlb(salon, personnage);
  meubles = blocs(salon);
});

const ZONES = ["jeux_video", "manga", "musique"];

describe("courbe", () => {
  const graphe = {
    a: { place: [0, 0], voisins: ["b"] },
    b: { place: [0, 2], voisins: ["a", "c"] },
    c: { place: [2, 2], voisins: ["b"] },
  } as const;
  it("arrondit les coins sans saut de place ni de regard, et finit sur le dernier point", () => {
    const courbe = new Courbe(graphe, [0, 0], ["a"], ["b", "c"]);
    expect(courbe.longueur).toBeCloseTo(4 - 2 * RAYON_VIRAGE + (Math.PI / 2) * RAYON_VIRAGE, 9);
    let avant = courbe.a(0);
    expect(avant).toMatchObject({ place: [0, 0], cap: 0 });
    for (let s = 0.01; s <= courbe.longueur; s += 0.01) {
      const ici = courbe.a(s);
      expect(Math.hypot(ici.place[0] - avant.place[0], ici.place[1] - avant.place[1])).toBeLessThan(0.0101);
      expect(Math.abs(angleEntre(avant.cap, ici.cap))).toBeLessThanOrEqual(0.01 / RAYON_VIRAGE + 1e-9);
      avant = ici;
    }
    const fin = courbe.a(courbe.longueur);
    expect(fin.place[0]).toBeCloseTo(2, 9);
    expect(fin.place[1]).toBeCloseTo(2, 9);
    expect(fin.cap).toBeCloseTo(Math.PI / 2, 9);
  });
  it("prend le plus court chemin du graphe", () => {
    expect(chemin(graphe, [0, 0], ["a"], "c")).toEqual({ longueur: 4, noms: ["a", "b", "c"] });
    // Entre a et b, il repart du côté le plus proche.
    expect(chemin(graphe, [0, 1.5], ["a", "b"], "c").noms).toEqual(["b", "c"]);
    expect(() => chemin({ ...graphe, d: { place: [9, 9], voisins: [] } }, [0, 0], ["a"], "d")).toThrow(/d/);
  });
});

describe("trajets dans le salon", () => {
  it("à 0,3 m au moins des meubles, fauteuil à part, de chaque zone à chaque autre et en changeant d'avis", () => {
    const RAYON = 0.3; // rayon du personnage dans les contrôles d'A02
    const pire = new Map<string, number>();
    for (const de of [null, ...ZONES])
      for (const vers of ZONES)
        for (const puis of ZONES)
          for (const instant of puis === vers ? [0] : [1, 2.3, 3.6, 4.9, 8.2, 11.5, 14.8]) {
            let etat = avancer(etatInitial(monde), de, 60, monde);
            for (let t = 0; t < 60; t += 0.05) {
              etat = avancer(etat, t < instant ? vers : puis, 0.05, monde);
              const { nom, m } = degagement(poseDe(etat, monde).position, meubles);
              pire.set(nom, Math.min(pire.get(nom) ?? Infinity, m));
              if (t > instant && estArrive(etat, monde)) break;
            }
          }
    console.log([...pire].map(([nom, m]) => `${nom} : ${m.toFixed(3)} m`).join(" · "));
    // Le point d'approche des extras est à 0,2 m du fauteuil : il doit pouvoir s'y asseoir.
    expect(pire.get("salon__fauteuil")).toBeCloseTo(0.2, 4);
    pire.delete("salon__fauteuil");
    for (const [nom, m] of pire) expect(m, nom).toBeGreaterThan(RAYON);
  });

  it.each([
    [null, "manga"],
    ["musique", "manga"],
    ["jeux_video", "manga"],
    ["manga", "musique"],
    [null, "jeux_video"],
    ["musique", "jeux_video"],
  ] as const)(
    "%s → %s : aucun membre dans un meuble, corps entier dans le salon",
    { timeout: 60_000 },
    (de, vers) => {
      const { emprise } = noeudGlb(salon, "salon__racine").getExtras() as {
        emprise: { x: [number, number]; y: [number, number] };
      };
      let etat = avancer(etatInitial(monde), de, 60, monde);
      const pire = { nom: "aucun", m: 0, geste: "" };
      let marge = Infinity;
      for (let t = 0; t < 60; t += 1 / 15) {
        etat = avancer(etat, vers, 1 / 15, monde);
        if (estArrive(etat, monde)) break;
        const { clip } = etat.image;
        // Assis ou presque : contrôlé sur toutes les images des clips par A08 et A09, l'assise s'écrase exprès.
        if (clip === "lire" || (etat.geste.type === "jouer" && clip !== "prendre_manga")) continue;
        const pose = poseDe(etat, monde);
        const sommets = corps(personnage, pose);
        // Repère du modèle : y de Blender = −z ici.
        for (const v of sommets)
          marge = Math.min(
            marge,
            v.x - emprise.x[0],
            emprise.x[1] - v.x,
            -v.z - emprise.y[0],
            emprise.y[1] + v.z,
          );
        if (degagement(pose.position, meubles).m > 0.6) continue;
        const { nom, m } = enfoncement(sommets, meubles);
        if (m > pire.m) Object.assign(pire, { nom, m, geste: `${etat.geste.type} ${clip}` });
      }
      console.log(
        `${de ?? "apparition"} → ${vers} : enfoncement ${(pire.m * 1000).toFixed(1)} mm (${pire.nom} ${pire.geste}), marge aux bords ${marge.toFixed(3)} m`,
      );
      // Seuil d'A08 pour les meubles.
      expect(pire.m).toBeLessThan(0.005);
      expect(marge).toBeGreaterThan(0);
    },
  );

  it(
    "changer d'avis tout près de la bibliothèque ou du fauteuil : aucun membre dedans",
    { timeout: 60_000 },
    () => {
      const pire = { nom: "aucun", m: 0, cas: "" };
      const instants = [5.2, 5.5, 5.8, 6.1, 9.3, 9.6, 9.9, 10.3, 15.8, 16.1, 16.4, 16.7, 17, 17.3, 17.7];
      for (const instant of instants)
        for (const puis of ["musique", "jeux_video"]) {
          let etat = avancer(etatInitial(monde), "manga", instant, monde);
          for (let t = 0; t < 3; t += 1 / 15) {
            etat = avancer(etat, puis, 1 / 15, monde);
            // Déjà contrôlé par A08 sur toutes ses images.
            if (etat.geste.type === "jouer" && etat.image.clip !== "prendre_manga") break;
            const pose = poseDe(etat, monde);
            if (degagement(pose.position, meubles).m > 0.6) continue;
            const { nom, m } = enfoncement(corps(personnage, pose), meubles);
            const cas = `${instant} s → ${puis}, ${etat.geste.type} ${etat.image.clip}`;
            if (m > pire.m) Object.assign(pire, { nom, m, cas });
          }
        }
      console.log(
        `changement d'avis : enfoncement ${(pire.m * 1000).toFixed(1)} mm (${pire.nom}, ${pire.cas})`,
      );
      expect(pire.m).toBeLessThan(0.005);
    },
  );
});

describe("trajets dans le bureau", () => {
  const BUREAU = { projets: "bureau", diplomes: "diplomes", competences: "competences" };
  const zones = Object.keys(BUREAU) as (keyof typeof BUREAU)[];

  it("part de l'apparition, marche au point de chaque zone et s'y tourne selon le regard des extras", () => {
    const monde = mondeGlb(bureau, personnage);
    const apparition = noeudGlb(bureau, "bureau__wp_apparition").getWorldTranslation();
    poseDe(etatInitial(monde), monde).position.forEach((v, i) => expect(v).toBeCloseTo(apparition[i]!, 6));
    for (const zone of zones) {
      const clips = new Set<string>();
      let etat = etatInitial(monde);
      for (let t = 0; t < 30 && !(t > 0 && estArrive(etat, monde)); t += 1 / 30) {
        etat = avancer(etat, zone, 1 / 30, monde);
        clips.add(etat.image.clip);
      }
      const point = noeudGlb(bureau, `bureau__wp_${BUREAU[zone]}`);
      const { position, rotationY, mangas } = poseDe(etat, monde);
      const [x, , z] = point.getWorldTranslation();
      expect(position[0], zone).toBeCloseTo(x, 6);
      expect(position[2], zone).toBeCloseTo(z, 6);
      const regard = ((point.getExtras().rotation_y_deg as number) * Math.PI) / 180;
      expect(angleEntre(rotationY, regard), zone).toBeCloseTo(0, 6);
      // Ni assise, ni manga : la pose assise au bureau n'est pas de cette étape.
      expect([...clips].sort()).toEqual(["attente", "marche"]);
      expect(etat.image.clip).toBe("attente");
      expect(mangas).toEqual([]);
    }
  });

  it(
    "aucun membre dans un meuble, corps entier dans la pièce, en changeant d'avis aussi",
    { timeout: 60_000 },
    () => {
      const monde = mondeGlb(bureau, personnage);
      const meubles = blocs(bureau);
      const { emprise } = noeudGlb(bureau, "bureau__racine").getExtras() as {
        emprise: { x: [number, number]; y: [number, number] };
      };
      const pire = { nom: "aucun", m: 0, cas: "" };
      let marge = Infinity;
      let axe = Infinity;
      const suivre = (de: string | null, vers: string, puis: string, instant: number) => {
        let etat = avancer(etatInitial(monde), de, 60, monde);
        // Changement d'avis : seuls le demi-tour et ses premiers pas sont nouveaux.
        const [debut, fin] = puis === vers ? [0, 30] : [instant, instant + 1.5];
        for (let t = 0; t < fin; t += 1 / 15) {
          etat = avancer(etat, t < instant ? vers : puis, 1 / 15, monde);
          if (t < debut) continue;
          if (estArrive(etat, monde)) break;
          const pose = poseDe(etat, monde);
          const sommets = corps(personnage, pose);
          for (const v of sommets)
            marge = Math.min(
              marge,
              v.x - emprise.x[0],
              emprise.x[1] - v.x,
              -v.z - emprise.y[0],
              emprise.y[1] + v.z,
            );
          for (const b of meubles) axe = Math.min(axe, distanceAuSol(pose.position, b));
          const { nom, m } = enfoncement(sommets, meubles);
          if (m > pire.m) Object.assign(pire, { nom, m, cas: `${de} → ${vers} → ${puis} à ${instant} s` });
        }
      };
      for (const de of [null, ...zones])
        for (const vers of zones.filter((z) => z !== de)) {
          suivre(de, vers, vers, 0);
          // Tous les 0,2 s : un demi-tour raté dure plus longtemps que cela.
          for (const puis of zones.filter((z) => z !== vers))
            for (let instant = 0.3; instant < 4.4; instant += 0.2) suivre(de, vers, puis, instant);
        }
      console.log(
        `bureau : enfoncement ${(pire.m * 1000).toFixed(1)} mm (${pire.nom}, ${pire.cas}), marge aux bords ${marge.toFixed(3)} m, axe du corps à ${axe.toFixed(3)} m du meuble le plus proche`,
      );
      expect(pire.m).toBeLessThan(0.005);
      expect(marge).toBeGreaterThan(0);
      // Rayon du personnage dans les contrôles d'A02 et d'A12b.
      expect(axe).toBeGreaterThan(0.3);
    },
  );
});
