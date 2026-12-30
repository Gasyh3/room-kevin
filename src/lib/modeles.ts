import {
  type AnimationClip,
  Box3,
  Color,
  DoubleSide,
  FrontSide,
  Group,
  MathUtils,
  type Mesh,
  type MeshStandardMaterial,
  type Object3D,
  RectAreaLight,
  Texture,
  Vector3,
} from "three";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { RectAreaLightUniformsLib } from "three/addons/lights/RectAreaLightUniformsLib.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import urls from "@/genere/modeles.json";
import { BROUILLARD, PLACE_APPOINT } from "./ambiance";
import type { Decor, Led } from "./atmosphere";
import {
  type ExtrasCamera,
  type ExtrasLumiere,
  type ExtrasPersonnage,
  type ExtrasZone,
  lireExtras,
  type Point,
} from "./extras";
import { limiterPortee } from "./portee";
import type { SceneDisponible } from "./scenes";
import { estDecor, ordonner, type Zone } from "./vues";

export interface ZonePiece extends Zone {
  /** Boîte de clic du GLB, jamais dessinée. */
  volume: Object3D;
  /** Nœuds à éclairer ensemble : les `objets` de la zone, puis son `meuble`. */
  noeuds: Object3D[];
}

/** Une pièce prête à afficher. */
export interface Piece {
  nom: SceneDisponible;
  scene: Object3D;
  /** Zones de clic (`cliquable`), sans les décors, dans l'ordre de la navigation. */
  zones: ZonePiece[];
  /** Points de passage du personnage. */
  points: { name: string; userData: Record<string, unknown>; position: Point }[];
  /** Lumières décrites par les nœuds `<pièce>__lumiere_*`. Leur force suit l'ambiance. */
  lumieres: Group;
  /** Ce que l'ambiance change : LED et rideaux. */
  decor: Decor;
  /** Faces avant des pochettes, prêtes à recevoir une image. `rang` : 1, 2, 3 de gauche à droite. */
  pochettes: { rang: number; face: Mesh }[];
  /** Dalle du téléviseur : un écran éteint dans le modèle. Un écran allumé garde son image. */
  ecran?: Mesh;
  camera: { cible: Object3D; vers: Vector3; distance: number; orthoHauteur: number };
}

export interface Personnage {
  /** Groupe parent : c'est lui que l'application place, jamais les nœuds du GLB. */
  support: Group;
  extras: ExtrasPersonnage;
  clips: AnimationClip[];
}

export function noeud(scene: Object3D, nom: string): Object3D {
  const trouve = scene.getObjectByName(nom);
  if (!trouve) throw new Error(`Nœud absent du modèle : ${nom}`);
  return trouve;
}

function maillages(objet: Object3D): Mesh[] {
  const liste: Mesh[] = [];
  objet.traverse((o) => {
    if ((o as Mesh).isMesh) liste.push(o as Mesh);
  });
  return liste;
}

const materiau = (maillage: Mesh) => maillage.material as MeshStandardMaterial;

function creerLumiere(repere: Object3D): { lumiere: RectAreaLight; led: Led; portee: number } {
  const e = lireExtras<ExtrasLumiere>(repere, [
    "type",
    "couleur",
    "puissance",
    "largeur_m",
    "hauteur_m",
    "portee_m",
    "led_intensite",
  ]);
  if (e.type !== "zone") throw new Error(`Type de lumière non géré sur ${repere.name} : ${e.type}`);
  const lumiere = new RectAreaLight(new Color(e.couleur), 0, e.largeur_m, e.hauteur_m);
  repere.matrixWorld.decompose(lumiere.position, lumiere.quaternion, lumiere.scale);
  // Le repère éclaire vers +z, RectAreaLight vers −z.
  lumiere.rotateY(Math.PI);
  const regler: Led["regler"] = (facteur, gain) => {
    lumiere.intensity = e.puissance * facteur * gain;
  };
  return { lumiere, led: { facteurs: e.led_intensite, regler }, portee: e.portee_m };
}

function lireRideaux(noeud: Object3D): Decor["rideaux"] {
  const { morph } = lireExtras<{ morph: string }>(noeud, ["morph"]);
  const maillage = noeud as Mesh;
  const forme = maillage.morphTargetDictionary?.[morph];
  if (forme === undefined) throw new Error(`Déformation « ${morph} » absente de ${noeud.name}`);
  // Tissu d'une seule face, tournée vers la pièce : sans cela, la lumière du dehors le traverse.
  materiau(maillage).shadowSide = DoubleSide;
  return { maillage, forme };
}

function lireZone(volume: Object3D, scene: Object3D, nom: SceneDisponible): ZonePiece {
  const { cible, objets, meuble } = lireExtras<ExtrasZone>(volume, ["cible", "objets"]);
  const { min, max } = new Box3().setFromObject(volume);
  const roles = meuble === undefined ? objets : [...objets, meuble];
  return {
    cible,
    boite: { min: min.toArray(), max: max.toArray() },
    volume,
    noeuds: roles.map((role) => noeud(scene, `${nom}__${role}`)),
  };
}

function preparerPiece(scene: Object3D, nom: SceneDisponible): Piece {
  scene.updateMatrixWorld(true);
  const lumieres = new Group();
  const zones: ZonePiece[] = [];
  const pochettes: Piece["pochettes"] = [];
  let ecran: Mesh | undefined;
  const leds: Led[] = [];
  const portees = new Set<number>();
  const points: Piece["points"] = [];
  let rideaux: Decor["rideaux"];
  scene.traverse((o) => {
    if (o.userData.cliquable) {
      o.visible = false;
      const zone = lireZone(o, scene, nom);
      if (!estDecor(zone.cible)) zones.push(zone);
    }
    if (o.name.startsWith(`${nom}__lumiere_`)) {
      const { lumiere, led, portee } = creerLumiere(o);
      lumieres.add(lumiere);
      leds.push(led);
      portees.add(portee);
    }
    if (o.userData.wp)
      points.push({
        name: o.name,
        userData: o.userData,
        position: o.getWorldPosition(new Vector3()).toArray(),
      });
    if (o.userData.pochette)
      pochettes.push({ rang: lireExtras<{ rang: number }>(o, ["rang"]).rang, face: o as Mesh });
    if (o.userData.ecran && o.userData.eteint) ecran = o as Mesh;
    if ((o as Mesh).isMesh) {
      o.castShadow = true;
      o.receiveShadow = true;
      materiau(o as Mesh).shadowSide = FrontSide;
    }
    if (o.userData.rideau) rideaux = lireRideaux(o);
  });
  // Après la boucle : ces extras sont sur un nœud qui peut regrouper plusieurs maillages.
  scene.traverse((o) => {
    if (o.userData.vitre) {
      for (const m of maillages(o)) {
        m.castShadow = false;
        materiau(m).depthWrite = false;
      }
    }
    if (o.userData.led) {
      const force = o.userData.intensite as number | undefined;
      if (force === undefined) return; // repère de lumière, traité plus haut
      const e = lireExtras<{ led_intensite: Record<string, number> }>(o, ["led_intensite"]);
      const materiaux = maillages(o).map(materiau);
      const regler: Led["regler"] = (facteur) => {
        for (const m of materiaux) m.emissiveIntensity = force * facteur;
      };
      leds.push({ facteurs: e.led_intensite, regler });
    }
  });

  // Le programme des matériaux ne connaît qu'une portée, la même pour toutes les bandes.
  if (portees.size > 1) throw new Error(`Portées de LED différentes : ${[...portees].join(", ")}`);
  for (const portee of portees) limiterPortee(portee);

  const cible = noeud(scene, `${nom}__camera_cible`);
  const e = lireExtras<ExtrasCamera>(cible, ["azimut_deg", "elevation_deg", "ortho_hauteur"]);
  const vers = new Vector3().setFromSphericalCoords(
    1,
    MathUtils.degToRad(90 - e.elevation_deg),
    MathUtils.degToRad(e.azimut_deg),
  );
  // Caméra reculée juste assez pour que la pièce tienne avant le début du brouillard (sans effet sur la taille :
  // la caméra est orthographique).
  const boite = new Box3().setFromObject(scene);
  const { min, max } = boite.clone();
  const rayon = max.sub(cible.position).max(min.sub(cible.position).negate()).length();
  return {
    nom,
    scene,
    zones: ordonner(zones),
    points,
    lumieres,
    decor: { leds, rideaux, boite, cible, appoint: PLACE_APPOINT[nom] },
    pochettes,
    ecran,
    camera: { cible, vers, distance: BROUILLARD.pres - rayon, orthoHauteur: e.ortho_hauteur },
  };
}

function preparerPersonnage(scene: Object3D, clips: AnimationClip[]): Personnage {
  const racine = noeud(scene, "personnage__racine");
  const extras = lireExtras<ExtrasPersonnage>(racine, [
    "animations",
    "approche_fauteuil",
    "fondu_marche_s",
    "marche_tenue_s",
  ]);
  for (const m of maillages(scene)) {
    m.castShadow = true;
    m.receiveShadow = true;
    // Les os déplacent le corps hors du volume calculé au repos (saut vers le fauteuil).
    m.frustumCulled = false;
  }
  const support = new Group();
  support.add(scene);
  return { support, extras, clips };
}

const charger = (url: string) => new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(url);

export const chargerPiece = async (nom: SceneDisponible) =>
  preparerPiece((await charger(urls[nom])).scene, nom);

/** Une seule fois : il passe d'une pièce à l'autre. */
export async function chargerPersonnage(): Promise<Personnage> {
  RectAreaLightUniformsLib.init();
  const { scene, animations } = await charger(urls.personnage);
  return preparerPersonnage(scene, animations);
}

/** Rend à la carte graphique tout ce qu'occupe une pièce, puis à la mémoire les images de ses textures. */
export function liberer({ scene }: Piece) {
  for (const m of maillages(scene)) {
    m.geometry.dispose();
    for (const texture of Object.values(materiau(m)))
      if (texture instanceof Texture) {
        texture.dispose();
        (texture.source.data as Partial<ImageBitmap> | null)?.close?.();
      }
    materiau(m).dispose();
  }
}
