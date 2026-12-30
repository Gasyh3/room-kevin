import { type Camera, type Scene, Vector3, type WebGLRenderer } from "three";
import type { NomAmbiance } from "./ambiance";
import type { Atmosphere } from "./atmosphere";
import type { Reserve } from "./cadrage";
import type { Point } from "./extras";
import { ambianceVoulue, type Choix, useHorloge } from "./horloge";
import type { Imagerie } from "./imagerie";
import type { Lecteur, Mesures } from "./lecteur";
import { mouvementReduit } from "./mouvement";
import { useNavigation } from "./navigation";
import type { SceneDisponible } from "./scenes";

interface Compte {
  avecOmbres: number;
  sansOmbres: number;
}

/** `window.__room` : état lu par les tests et les captures. */
export interface Room {
  pret: boolean;
  /** Pièce affichée, dès sa première image. */
  piece: SceneDisponible;
  clip: string;
  vitesse: number;
  clips: string[];
  /** Vue courante : `ensemble` ou la cible d'une zone. Change dès la demande. */
  readonly vue: string;
  /** Vues possibles, dans l'ordre de la navigation, sans l'ensemble. */
  readonly cibles: string[];
  /** Vrai pendant un changement de vue ; faux une fois arrivée, même si la caméra suit ensuite le personnage. */
  readonly enTransition: boolean;
  /** Zone éclairée sous le pointeur, ou `null`. */
  readonly survol: string | null;
  /** `zone` : la zone du panneau ouvert, `null` s'il est fermé. `reserve` : sa place mesurée, en pixels. */
  readonly panneau: { ouvert: boolean; zone: string | null; reserve: Reserve };
  /** Textures et géométries sur la carte graphique. */
  readonly memoire: { textures: number; geometries: number };
  /** Images des faces : `pochettes` par rang, `jeu` affiché à la télé. `pretes` : toutes arrivées, ou en échec. */
  readonly images: { pretes: boolean; pochettes: Record<number, string>; jeu: string | null };
  /** `nom` change dès la demande ; `rideaux` : 0 ouverts, 1 fermés, entre les deux pendant la transition. */
  readonly ambiance: { choix: Choix; nom: NomAmbiance; enTransition: boolean; rideaux: number };
  /** Côté de la carte d'ombres, en texels. */
  readonly tailleOmbres: number;
  /** Le personnage : dernière zone demandée, geste en cours, image du clip ; `arrive` : à sa place, geste fini. */
  readonly personnage: Lecteur["visite"];
  /** Relevés une fois, à l'affichage. */
  appels: Compte;
  triangles: Compte;
  /** Arrête tout. Le personnage est montré `temps` secondes après son départ de l'apparition ; `null` relance. */
  figer: (temps: number | null) => void;
  mesurer: () => Mesures;
  /** Appels de dessin et triangles de la scène telle qu'elle est maintenant. */
  compter: () => Pick<Room, "appels" | "triangles">;
  /** Place d'un point de la scène à l'écran, de −1 à 1. */
  projeter: (point: Point) => Point;
}

declare global {
  interface Window {
    __room?: Room;
  }
}

function compter(gl: WebGLRenderer, scene: Scene, camera: Camera): Pick<Room, "appels" | "triangles"> {
  // three compte la passe d'ombres et l'image ensemble : une image sans mise à jour des ombres donne l'écart.
  const { info, shadowMap } = gl;
  shadowMap.autoUpdate = false;
  gl.render(scene, camera);
  const sans = { ...info.render };
  shadowMap.autoUpdate = true;
  gl.render(scene, camera);
  const avec = { ...info.render };
  return {
    appels: { avecOmbres: avec.calls, sansOmbres: sans.calls },
    triangles: { avecOmbres: avec.triangles, sansOmbres: sans.triangles },
  };
}

export function publierRoom(
  piece: SceneDisponible,
  lecteur: Lecteur,
  imagerie: Imagerie,
  atmosphere: Atmosphere,
  clips: string[],
  gl: WebGLRenderer,
  scene: Scene,
  camera: Camera,
  boucler: (actif: boolean) => void,
) {
  window.__room = {
    pret: true,
    piece,
    clip: lecteur.parametres.clip,
    vitesse: lecteur.parametres.vitesse,
    clips,
    get vue() {
      return useNavigation.getState().vue;
    },
    get cibles() {
      return useNavigation.getState().cibles;
    },
    get enTransition() {
      return useNavigation.getState().enTransition;
    },
    get survol() {
      return useNavigation.getState().survol;
    },
    get panneau() {
      const { panneau, vue, reserve } = useNavigation.getState();
      return { ouvert: panneau, zone: panneau ? vue : null, reserve };
    },
    get memoire() {
      return { textures: gl.info.memory.textures, geometries: gl.info.memory.geometries };
    },
    get images() {
      return { pretes: imagerie.prete, pochettes: { ...imagerie.pochettes }, jeu: imagerie.jeu };
    },
    get ambiance() {
      const horloge = useHorloge.getState();
      const { enTransition, rideaux } = atmosphere;
      return { choix: horloge.choix, nom: ambianceVoulue(horloge), enTransition, rideaux };
    },
    get personnage() {
      return lecteur.visite;
    },
    tailleOmbres: atmosphere.tailleOmbres,
    ...compter(gl, scene, camera),
    // Image figée : une seule image redessinée, puis la boucle de rendu s'arrête.
    figer(temps) {
      lecteur.figer(temps, useNavigation.getState().visite, mouvementReduit());
      imagerie.figee = temps !== null;
      boucler(temps === null);
    },
    mesurer: () => lecteur.mesurer(camera),
    compter: () => compter(gl, scene, camera),
    projeter: (point) => new Vector3(...point).project(camera).toArray(),
  };
}
