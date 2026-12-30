// Lecture des GLB de assets-3d/export/ sans GLTFLoader ni AnimationMixer : sert de référence aux tests.
import { resolve } from "node:path";
import { type AnimationSampler, type Document, getBounds, type Node, NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { MeshoptDecoder } from "meshoptimizer";
import { Box3, Matrix4, Quaternion, Vector3 } from "three";
import type { ExtrasPersonnage, Point } from "../../src/lib/extras";
import type { SceneDisponible } from "../../src/lib/scenes";

type Triplet = [number, number, number];
type Quadruplet = [number, number, number, number];

export const CLIPS = ["attente", "marche", "marche_manga", "prendre_manga", "asseoir", "lire", "se_lever"];

export async function lireGlb(nom: SceneDisponible | "personnage"): Promise<Document> {
  await MeshoptDecoder.ready;
  return new NodeIO()
    .registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({ "meshopt.decoder": MeshoptDecoder })
    .read(resolve("assets-3d/export", `${nom}.glb`));
}

export function noeudGlb(doc: Document, nom: string): Node {
  const noeud = doc
    .getRoot()
    .listNodes()
    .find((n) => n.getName() === nom);
  if (!noeud) throw new Error(`Nœud absent : ${nom}`);
  return noeud;
}

export function extrasPersonnage(doc: Document): ExtrasPersonnage {
  return noeudGlb(doc, "personnage__racine").getExtras() as unknown as ExtrasPersonnage;
}

/** Valeur d'une piste à l'instant t : par paliers (STEP), linéaire, ou sphérique pour les rotations. */
function valeur(piste: AnimationSampler, t: number, rotation: boolean): number[] {
  const [temps, valeurs, mode] = [piste.getInput()!, piste.getOutput()!, piste.getInterpolation()];
  if (mode === "CUBICSPLINE") throw new Error("Interpolation CUBICSPLINE non prévue");
  const n = temps.getCount();
  let i = 0;
  while (i < n - 1 && temps.getScalar(i + 1) <= t) i++;
  const a = valeurs.getElement(i, [] as number[]);
  if (mode === "STEP" || i === n - 1 || t <= temps.getScalar(i)) return a;
  const b = valeurs.getElement(i + 1, [] as number[]);
  const part = (t - temps.getScalar(i)) / (temps.getScalar(i + 1) - temps.getScalar(i));
  if (rotation)
    return new Quaternion(...(a as Quadruplet)).slerp(new Quaternion(...(b as Quadruplet)), part).toArray();
  return a.map((x, k) => x + (b[k]! - x) * part);
}

export interface Pose {
  os: Record<string, Triplet>;
  boite: { min: Triplet; max: Triplet };
  sommets: Vector3[];
}

/** Os, sommets et boîte englobante des maillages visibles, dans le repère du personnage, à l'instant t du clip. */
export function poser(doc: Document, clip: string, t: number, mangasVisibles: string[]): Pose {
  const racine = doc.getRoot();
  const animation = racine.listAnimations().find((a) => a.getName() === clip);
  if (!animation) throw new Error(`Clip absent : ${clip}`);

  const pistes = new Map<Node, Record<string, number[]>>();
  for (const canal of animation.listChannels()) {
    const [cible, chemin, piste] = [canal.getTargetNode()!, canal.getTargetPath()!, canal.getSampler()!];
    const v = valeur(piste, t, chemin === "rotation");
    pistes.set(cible, { ...pistes.get(cible), [chemin]: v });
  }

  const monde = new Map<Node, Matrix4>();
  const matrice = (n: Node): Matrix4 => {
    let m = monde.get(n);
    if (!m) {
      const p = pistes.get(n) ?? {};
      m = new Matrix4().compose(
        new Vector3(...((p.translation ?? n.getTranslation()) as Triplet)),
        new Quaternion(...((p.rotation ?? n.getRotation()) as Quadruplet)),
        new Vector3(...((p.scale ?? n.getScale()) as Triplet)),
      );
      const parent = n.getParentNode();
      if (parent) m.premultiply(matrice(parent));
      monde.set(n, m);
    }
    return m;
  };

  const sommets: Vector3[] = [];
  for (const n of racine.listNodes()) {
    const maillage = n.getMesh();
    if (!maillage || (n.getName().includes("__manga_") && !mangasVisibles.includes(n.getName()))) continue;
    const peau = n.getSkin();
    const os = peau?.listJoints().map((j, i) => {
      const inverse = new Matrix4().fromArray(peau.getInverseBindMatrices()!.getElement(i, [] as number[]));
      return matrice(j).clone().multiply(inverse);
    });
    for (const p of maillage.listPrimitives()) {
      const positions = p.getAttribute("POSITION")!;
      for (let i = 0; i < positions.getCount(); i++) {
        const v = new Vector3(...(positions.getElement(i, [] as number[]) as Triplet));
        if (!os) {
          sommets.push(v.applyMatrix4(matrice(n)));
          continue;
        }
        const joints = p.getAttribute("JOINTS_0")!.getElement(i, [] as number[]);
        const poids = p.getAttribute("WEIGHTS_0")!.getElement(i, [] as number[]);
        const somme = new Vector3();
        joints.forEach((j, k) => {
          if (poids[k]) somme.addScaledVector(v.clone().applyMatrix4(os[j]!), poids[k]!);
        });
        sommets.push(somme);
      }
    }
  }
  const boite = new Box3().setFromPoints(sommets);
  const position = (nom: string) =>
    new Vector3().setFromMatrixPosition(matrice(noeudGlb(doc, nom))).toArray() as Triplet;
  return {
    os: Object.fromEntries(
      ["os_main_R", "os_tete", "os_pied_L", "os_pied_R"].map((nom) => [nom, position(nom)]),
    ),
    boite: { min: boite.min.toArray() as Triplet, max: boite.max.toArray() as Triplet },
    sommets,
  };
}

const huitCoins = ({ min, max }: { min: readonly number[]; max: readonly number[] }) =>
  [0, 1, 2, 3, 4, 5, 6, 7].map(
    (k) => [0, 1, 2].map((i) => ((k >> i) & 1 ? max : min)[i]!) as unknown as Point,
  );

/** Zones de clic que l'application propose. Celle de la guitare reste dans le modèle, mais l'objet n'est qu'un décor. */
export const zonesDeClic = (piece: Document): Node[] =>
  piece
    .getRoot()
    .listNodes()
    .filter((n) => n.getExtras().cliquable && n.getExtras().cible !== "guitare");

/** Huit coins de chaque zone de clic, lus dans le GLB sans three. */
export async function coinsDesZones(piece: SceneDisponible = "salon"): Promise<Record<string, Point[]>> {
  const zones = zonesDeClic(await lireGlb(piece));
  return Object.fromEntries(
    zones.map((n) => {
      return [n.getExtras().cible as string, huitCoins(getBounds(n))];
    }),
  );
}

/** Huit coins de tout ce qui se voit dans la pièce : murs, sol et meubles. */
export async function coinsDeLaPiece(piece: SceneDisponible): Promise<Point[]> {
  const boite = new Box3();
  for (const n of (await lireGlb(piece)).getRoot().listNodes()) {
    if (!n.getMesh() || n.getExtras().cliquable) continue;
    const { min, max } = getBounds(n);
    boite.union(new Box3(new Vector3(...min), new Vector3(...max)));
  }
  return huitCoins({ min: boite.min.toArray(), max: boite.max.toArray() });
}

export const coinsDuSalon = () => coinsDeLaPiece("salon");
