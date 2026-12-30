// Le monde de la visite, lu dans les GLB sans three ni GLTFLoader, et le corps du personnage face aux meubles.
import { type Document, getBounds, type Node } from "@gltf-transform/core";
import { Box3, Matrix4, Triangle, Vector3 } from "three";
import type { Point } from "../../src/lib/extras";
import { lireMonde, type Monde, type Pose } from "../../src/lib/visite";
import { extrasPersonnage, poser, zonesDeClic } from "./reference";

export function mondeGlb(salon: Document, personnage: Document): Monde {
  const noeuds = salon.getRoot().listNodes();
  const points = noeuds
    .filter((n) => n.getExtras().wp)
    .map((n) => ({ name: n.getName(), userData: n.getExtras(), position: n.getWorldTranslation() }));
  const zones = zonesDeClic(salon).map((n) => {
    const { min, max } = getBounds(n);
    return {
      cible: n.getExtras().cible as string,
      milieu: min.map((v, i) => (v + max[i]!) / 2) as unknown as Point,
    };
  });
  const { azimut_deg } = noeuds.find((n) => n.getName().endsWith("__camera_cible"))!.getExtras();
  return lireMonde(points, zones, extrasPersonnage(personnage), ((azimut_deg as number) * Math.PI) / 180);
}

export interface Bloc {
  nom: string;
  min: Vector3;
  max: Vector3;
  triangles: Triangle[];
  /** Les mêmes, à plat : neuf nombres par triangle. */
  sommets: Float64Array;
}

/** Meubles et objets posés au sol. Sans les tapis, sur lesquels il marche. */
export function blocs(salon: Document): Bloc[] {
  const auSol = (n: Node) => {
    const { meuble, type, support } = n.getExtras();
    return (meuble === true && !String(type).startsWith("tapis")) || support === "sol";
  };
  return salon
    .getRoot()
    .listNodes()
    .filter(auSol)
    .map((n) => {
      const monde = new Matrix4().fromArray(n.getWorldMatrix());
      const triangles = n
        .getMesh()!
        .listPrimitives()
        .flatMap((p) => {
          const positions = p.getAttribute("POSITION")!;
          const indices = p.getIndices()!.getArray()!;
          const sommet = (i: number) =>
            new Vector3().fromArray(positions.getElement(indices[i]!, [] as number[])).applyMatrix4(monde);
          return Array.from(
            { length: indices.length / 3 },
            (_, i) => new Triangle(sommet(3 * i), sommet(3 * i + 1), sommet(3 * i + 2)),
          );
        });
      const { min, max } = new Box3().setFromPoints(triangles.flatMap(({ a, b, c }) => [a, b, c]));
      const sommets = new Float64Array(
        triangles.flatMap(({ a, b, c }) => [...a.toArray(), ...b.toArray(), ...c.toArray()]),
      );
      return { nom: n.getName(), min, max, triangles, sommets };
    });
}

/**
 * Profondeur d'un point dans un meuble, 0 dehors. Somme des angles solides : juste même si des faces cachées manquent
 * au modèle, ou si plusieurs volumes se recoupent.
 */
function profondeur(p: Vector3, { triangles, sommets: s }: Bloc): number {
  let somme = 0;
  // Nombres nus, sans objet : cette boucle tourne des millions de fois.
  for (let i = 0; i < s.length; i += 9) {
    const [ax, ay, az] = [s[i]! - p.x, s[i + 1]! - p.y, s[i + 2]! - p.z];
    const [bx, by, bz] = [s[i + 3]! - p.x, s[i + 4]! - p.y, s[i + 5]! - p.z];
    const [cx, cy, cz] = [s[i + 6]! - p.x, s[i + 7]! - p.y, s[i + 8]! - p.z];
    const la = Math.sqrt(ax * ax + ay * ay + az * az);
    const lb = Math.sqrt(bx * bx + by * by + bz * bz);
    const lc = Math.sqrt(cx * cx + cy * cy + cz * cz);
    const haut = ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx);
    const bas =
      la * lb * lc +
      (ax * bx + ay * by + az * bz) * lc +
      (bx * cx + by * cy + bz * cz) * la +
      (cx * ax + cy * ay + cz * az) * lb;
    somme += 2 * Math.atan2(haut, bas);
  }
  if (somme / (4 * Math.PI) <= 0.5) return 0;
  const proche = new Vector3();
  return Math.min(...triangles.map((t) => t.closestPointToPoint(p, proche).distanceTo(p)));
}

const poses = new Map<string, Vector3[]>();

/** Sommets du personnage dans le salon. Un fondu compte ses deux poses. */
export function corps(personnage: Document, pose: Pose): Vector3[] {
  const [cos, sin] = [Math.cos(pose.rotationY), Math.sin(pose.rotationY)];
  const [px, py, pz] = pose.position;
  return pose.images.flatMap(({ clip, temps, poids }) => {
    if (poids === 0) return [];
    // Les clips ont 30 images par seconde : les poses se relisent d'un trajet à l'autre.
    const t = Math.round(temps * 30) / 30;
    const cle = `${clip} ${t.toFixed(4)} ${pose.mangas.join()}`;
    if (!poses.has(cle)) {
      // Les arêtes vives doublent les sommets : une place suffit.
      const { sommets } = poser(personnage, clip, t, pose.mangas);
      poses.set(cle, [
        ...new Map(
          sommets.map((v) => [
            v
              .toArray()
              .map((x) => x.toFixed(4))
              .join(),
            v,
          ]),
        ).values(),
      ]);
    }
    return poses
      .get(cle)!
      .map(({ x, y, z }) => new Vector3(cos * x + sin * z + px, y + py, -sin * x + cos * z + pz));
  });
}

/** Pire enfoncement d'un sommet dans un meuble, en mètres. */
export function enfoncement(
  sommets: readonly Vector3[],
  meubles: readonly Bloc[],
): { nom: string; m: number } {
  const pire = { nom: "aucun", m: 0 };
  for (const bloc of meubles) {
    const { nom, min, max } = bloc;
    // Aucun sommet plus près des bords que le pire déjà trouvé : inutile de lire le maillage.
    const bord = ({ x, y, z }: Vector3) =>
      Math.min(x - min.x, max.x - x, y - min.y, max.y - y, z - min.z, max.z - z);
    for (const v of sommets) {
      if (bord(v) <= Math.max(pire.m, 1e-4)) continue;
      const m = profondeur(v, bloc);
      if (m > pire.m) Object.assign(pire, { nom, m });
    }
  }
  return pire;
}

/** Distance d'un point au meuble le plus proche, vus de dessus. */
export function degagement([x, , z]: Point, meubles: readonly Bloc[]): { nom: string; m: number } {
  return meubles
    .map(({ nom, min, max }) => ({
      nom,
      m: Math.hypot(Math.max(0, min.x - x, x - max.x), Math.max(0, min.z - z, z - max.z)),
    }))
    .reduce((a, b) => (a.m < b.m ? a : b));
}

/** Distance d'un point à la matière d'un meuble, vue de dessus : juste aussi pour un bureau en L, que sa boîte remplit. */
export function distanceAuSol([x, , z]: Point, { triangles }: Bloc): number {
  const p = new Vector3(x, 0, z);
  const [plat, proche] = [new Triangle(), new Vector3()];
  const aPlat = (de: Vector3, vers: Vector3) => vers.set(de.x, 0, de.z);
  return Math.min(
    ...triangles.map(({ a, b, c }) => {
      aPlat(a, plat.a);
      aPlat(b, plat.b);
      aPlat(c, plat.c);
      return plat.closestPointToPoint(p, proche).distanceTo(p);
    }),
  );
}
