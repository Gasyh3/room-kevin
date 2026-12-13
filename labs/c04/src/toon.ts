import {
  Color,
  DataTexture,
  FrontSide,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  MeshToonMaterial,
  NearestFilter,
  Object3D,
  RedFormat,
} from "three";
import { PALIERS_TOON } from "./ambiances";

const ENCRE = new Color("#141414");

export function degradeToon(): DataTexture {
  const tex = new DataTexture(new Uint8Array(PALIERS_TOON), PALIERS_TOON.length, 1, RedFormat);
  tex.minFilter = NearestFilter;
  tex.magFilter = NearestFilter;
  tex.generateMipmaps = false;
  tex.needsUpdate = true;
  return tex;
}

/**
 * Remplace les matériaux glTF au chargement :
 * - MAT_encre (coque inversée) -> MeshBasicMaterial noir, non éclairé, face avant seulement (le glTF retourne
 *   l'enroulement de la coque : seule sa face arrière, autour de la silhouette, est dessinée) ; pas d'ombre portée ;
 * - les autres -> MeshToonMaterial à paliers, qui garde la couleur (aplat ou texture cuite) et l'occlusion
 *   ambiante cuite (aoMap, qui n'agit que sur la lumière ambiante dans three).
 */
export function convertirEnToon(racine: Object3D, degrade: DataTexture): void {
  racine.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    const src = mesh.material as MeshStandardMaterial;
    if (src.name === "MAT_encre") {
      mesh.material = new MeshBasicMaterial({ name: "MAT_encre", color: ENCRE, side: FrontSide, fog: true });
      mesh.userData.encre = true;
      mesh.castShadow = false;
      return;
    }
    mesh.material = new MeshToonMaterial({
      name: src.name,
      color: src.color,
      map: src.map,
      aoMap: src.aoMap,
      aoMapIntensity: 1,
      gradientMap: degrade,
      side: FrontSide,
    });
  });
}
