// Ce que le visiteur voit à chaque pixel, calculé depuis le GLB sans le code de visée de l'application.
import { type Document, type Node, Primitive } from "@gltf-transform/core";
import type { Page } from "@playwright/test";
import {
  BoxGeometry,
  BufferAttribute,
  BufferGeometry,
  DoubleSide,
  FrontSide,
  MathUtils,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  Raycaster,
  Vector3,
} from "three";
import type { ExtrasZone } from "../../src/lib/extras";
import type { SceneDisponible } from "../../src/lib/scenes";
import { lireGlb, zonesDeClic } from "./reference";

export interface Pixel {
  x: number;
  y: number;
}

export const PERSONNAGE = "personnage";

export interface ZoneGlb {
  cible: string;
  /** Noms des nœuds à éclairer : les `objets`, puis le `meuble`. */
  noeuds: string[];
}

export function zonesGlb(doc: Document): ZoneGlb[] {
  return zonesDeClic(doc).map((n) => {
    const { cible, objets, meuble } = n.getExtras() as unknown as ExtrasZone;
    const [piece] = n.getName().split("__");
    return { cible, noeuds: [...objets, ...(meuble ? [meuble] : [])].map((r) => `${piece}__${r}`) };
  });
}

function maillage(noeud: Node, primitive: Primitive): Mesh {
  const positions = primitive.getAttribute("POSITION")!;
  const monde = new Matrix4().fromArray(noeud.getWorldMatrix());
  const sommets = new Float32Array(positions.getCount() * 3);
  const v = new Vector3();
  for (let i = 0; i < positions.getCount(); i++) {
    v.fromArray(positions.getElement(i, [] as number[]))
      .applyMatrix4(monde)
      .toArray(sommets, i * 3);
  }
  const forme = new BufferGeometry();
  forme.setAttribute("position", new BufferAttribute(sommets, 3));
  forme.setIndex(new BufferAttribute(new Uint32Array(primitive.getIndices()!.getArray()!), 1));
  const side = primitive.getMaterial()?.getDoubleSided() ? DoubleSide : FrontSide;
  const m = new Mesh(forme, new MeshBasicMaterial({ side }));
  m.name = noeud.getName();
  return m;
}

/** Relève la caméra de la page (déjà arrêtée) et rend le nœud vu à chaque pixel, `null` pour le ciel ; `sauf` : nœuds ignorés. */
export async function relever(page: Page, piece: SceneDisponible = "salon") {
  const salon = await lireGlb(piece);
  const objets = salon
    .getRoot()
    .listNodes()
    .filter((n) => n.getMesh() && !n.getExtras().cliquable)
    .flatMap((n) =>
      n
        .getMesh()!
        .listPrimitives()
        .map((p) => maillage(n, p)),
    );
  const { bords, mesures, largeur, hauteur } = await page.evaluate(() => {
    const room = window.__room!;
    const points = [
      [0, 0, 0],
      [1, 0, 0],
      [0, 1, 0],
      [0, 0, 1],
    ] as const;
    return {
      bords: points.map((p) => room.projeter(p)),
      mesures: room.mesurer(),
      largeur: window.innerWidth,
      hauteur: window.innerHeight,
    };
  });
  // Personnage : sa boîte englobante suffit pour savoir où il peut cacher une zone.
  const { min, max } = mesures.boite;
  const taille = new Vector3(...max).sub(new Vector3(...min));
  const boite = new Mesh(new BoxGeometry(...taille.toArray()), new MeshBasicMaterial());
  boite.geometry.translate(
    ...new Vector3(...min)
      .add(new Vector3(...max))
      .multiplyScalar(0.5)
      .toArray(),
  );
  boite.position.set(...mesures.racine.position);
  boite.rotation.y = MathUtils.degToRad(mesures.racine.rotationYDeg);
  boite.name = PERSONNAGE;
  boite.updateMatrixWorld();
  objets.push(boite);

  // La caméra est orthographique : `projeter` est affine, quatre points suffisent pour l'inverser.
  const [o, ...axes] = bords.map((p) => new Vector3(...p)) as [Vector3, Vector3, Vector3, Vector3];
  const inverse = new Matrix4()
    .makeBasis(axes[0].sub(o), axes[1].sub(o), axes[2].sub(o))
    .setPosition(o)
    .invert();
  const rayon = new Raycaster();
  const vuA = ({ x, y }: Pixel, sauf: readonly string[] = []): string | null => {
    const [px, py] = [(x / largeur) * 2 - 1, 1 - (y / hauteur) * 2];
    const depart = new Vector3(px, py, -1).applyMatrix4(inverse);
    const fin = new Vector3(px, py, 1).applyMatrix4(inverse);
    rayon.set(depart, fin.sub(depart).normalize());
    const vus = objets.filter((m) => !sauf.includes(m.name));
    return rayon.intersectObjects(vus, false)[0]?.object.name ?? null;
  };

  /** Pixels où l'on voit un de ces nœuds, avec ses voisins à `jeu` pixels : loin des bords. */
  const pixelsDe = (noms: readonly string[], pas = 6, jeu = 2): Pixel[] => {
    const xs: number[] = [];
    const ys: number[] = [];
    const v = new Vector3();
    const projeter = inverse.clone().invert();
    for (const m of objets.filter((m) => noms.includes(m.name))) {
      const p = m.geometry.getAttribute("position");
      for (let i = 0; i < p.count; i++) {
        v.fromBufferAttribute(p, i).applyMatrix4(projeter);
        xs.push(((v.x + 1) / 2) * largeur);
        ys.push(((1 - v.y) / 2) * hauteur);
      }
    }
    const liste: Pixel[] = [];
    const [x0, y0] = [Math.max(0, Math.min(...xs)), Math.max(0, Math.min(...ys))];
    const [x1, y1] = [Math.min(largeur, Math.max(...xs)), Math.min(hauteur, Math.max(...ys))];
    for (let y = Math.ceil(y0) + 0.5; y < y1; y += pas)
      for (let x = Math.ceil(x0) + 0.5; x < x1; x += pas) {
        const vus = [
          [0, 0],
          [-jeu, -jeu],
          [jeu, -jeu],
          [-jeu, jeu],
          [jeu, jeu],
        ].map(([dx, dy]) => vuA({ x: x + dx!, y: y + dy! }));
        if (vus.every((n) => n !== null && noms.includes(n))) liste.push({ x, y });
      }
    return liste;
  };
  return { zones: zonesGlb(salon), vuA, pixelsDe };
}

/** Couleur de l'écran à ces pixels, lue sur une capture : [rouge, vert, bleu] de 0 à 255. */
export async function couleurs(page: Page, pixels: readonly Pixel[]): Promise<number[][]> {
  const image = (await page.screenshot({ animations: "allow" })).toString("base64");
  return page.evaluate(
    async ([base64, points]) => {
      const octets = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
      const bitmap = await createImageBitmap(new Blob([octets], { type: "image/png" }));
      const toile = new OffscreenCanvas(bitmap.width, bitmap.height).getContext("2d")!;
      toile.drawImage(bitmap, 0, 0);
      const { data, width } = toile.getImageData(0, 0, bitmap.width, bitmap.height);
      return points.map(({ x, y }) => {
        const i = 4 * (Math.floor(y) * width + Math.floor(x));
        return [data[i]!, data[i + 1]!, data[i + 2]!];
      });
    },
    [image, pixels] as const,
  );
}
