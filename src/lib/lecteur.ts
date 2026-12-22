import { AnimationMixer, Box3, type Camera, MathUtils, type Mesh, type Object3D, Vector3 } from "three";
import { allerRetour, mangaVisible, tempsDansClip } from "./clips";
import { type ExtrasAnimation, lireExtras, type Point } from "./extras";
import { noeud, type Personnage, type Salon } from "./modeles";
import type { Parametres } from "./parametres";

const APPARITION = "salon__wp_apparition";
const BIBLIOTHEQUE = "salon__wp_bibliotheque";
const OS_MESURES = ["os_main_R", "os_tete", "os_pied_L", "os_pied_R"];

export interface Mesures {
  racine: { position: Point; rotationYDeg: number };
  /** Positions dans le repère du personnage. */
  os: Record<string, Point>;
  boite: { min: Point; max: Point };
  mangas: Record<string, boolean>;
  /** Place du personnage à l'écran, de −1 à 1. */
  ecran: Point;
}

/** Joue un clip en boucle : pose, place dans le salon et mangas, tous déduits du même temps écoulé. */
export class Lecteur {
  private readonly anim: ExtrasAnimation;
  private readonly mixer: AnimationMixer;
  private readonly action;
  private readonly mangas: Object3D[];
  private readonly cadence: number;
  private ecoule = 0;
  private fige = false;

  constructor(
    private readonly personnage: Personnage,
    private readonly salon: Salon,
    readonly parametres: Parametres,
  ) {
    const { clip: nom, vitesse } = parametres;
    const anim = personnage.extras.animations[nom];
    const clip = personnage.clips.find((c) => c.name === nom);
    if (!anim || !clip) throw new Error(`Clip absent du personnage : ${nom}`);
    this.anim = anim;
    this.cadence = anim.vitesse_m_s === undefined ? 1 : vitesse;
    const noms = Object.values(personnage.extras.animations).flatMap((a) => Object.keys(a.manga ?? {}));
    this.mangas = [...new Set(noms)].map((n) => noeud(personnage.support, n));
    this.mixer = new AnimationMixer(personnage.support);
    this.action = this.mixer.clipAction(clip).play();
    this.appliquer();
  }

  avancer(delta: number) {
    if (this.fige) return;
    this.ecoule += delta * this.cadence;
    this.appliquer();
  }

  /** Arrête le clip à cet instant (captures et tests) ; `null` le relance. */
  figer(temps: number | null) {
    this.fige = temps !== null;
    if (temps !== null) this.ecoule = temps;
    this.appliquer();
  }

  arreter() {
    this.mixer.stopAllAction();
  }

  private appliquer() {
    const { duree_s, manga } = this.anim;
    const temps = tempsDansClip(this.ecoule, duree_s);
    this.action.time = temps;
    this.mixer.update(0);
    for (const m of this.mangas) m.visible = mangaVisible(manga?.[m.name], temps, duree_s);
    const { position, rotationY } = this.place();
    this.personnage.support.position.set(...position);
    this.personnage.support.rotation.y = rotationY;
  }

  private place(): { position: Point; rotationY: number } {
    const { lieu, vitesse_m_s } = this.anim;
    if (vitesse_m_s !== undefined)
      return allerRetour(vitesse_m_s * this.ecoule, this.point(APPARITION), this.point(BIBLIOTHEQUE));
    if (lieu === "approche") {
      const { position, rotation_y_deg } = this.personnage.extras.approche_fauteuil;
      return { position, rotationY: MathUtils.degToRad(rotation_y_deg) };
    }
    if (lieu !== undefined) {
      const e = lireExtras<{ rotation_y_deg: number }>(noeud(this.salon.scene, lieu), ["rotation_y_deg"]);
      return { position: this.point(lieu), rotationY: MathUtils.degToRad(e.rotation_y_deg) };
    }
    // `salon__wp_apparition` n'impose aucun regard : le personnage se tourne vers la caméra. L'azimut se mesure
    // depuis +z vers +x, comme la rotation autour de +y.
    const { x, z } = this.salon.camera.vers;
    return { position: this.point(APPARITION), rotationY: Math.atan2(x, z) };
  }

  private point(nom: string): Point {
    return noeud(this.salon.scene, nom).getWorldPosition(new Vector3()).toArray();
  }

  mesurer(camera: Camera): Mesures {
    const { support } = this.personnage;
    support.updateMatrixWorld(true);
    const os = OS_MESURES.map((n) => [
      n,
      support.worldToLocal(noeud(support, n).getWorldPosition(new Vector3())).toArray(),
    ]);
    const boite = new Box3();
    const sommet = new Vector3();
    support.traverseVisible((o) => {
      const m = o as Mesh;
      if (!m.isMesh) return;
      const nombre = m.geometry.getAttribute("position").count;
      for (let i = 0; i < nombre; i++) {
        m.getVertexPosition(i, sommet).applyMatrix4(m.matrixWorld);
        boite.expandByPoint(support.worldToLocal(sommet));
      }
    });
    return {
      racine: {
        position: support.position.toArray(),
        rotationYDeg: MathUtils.radToDeg(support.rotation.y),
      },
      os: Object.fromEntries(os),
      boite: { min: boite.min.toArray(), max: boite.max.toArray() },
      mangas: Object.fromEntries(this.mangas.map((m) => [m.name, m.visible])),
      ecran: support.getWorldPosition(new Vector3()).project(camera).toArray(),
    };
  }
}
