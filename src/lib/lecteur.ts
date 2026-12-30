import {
  type AnimationAction,
  AnimationMixer,
  Box3,
  type Camera,
  MathUtils,
  Matrix4,
  type Mesh,
  type Object3D,
  Vector3,
} from "three";
import type { Boite } from "./cadrage";
import { allerRetour, mangaVisible, tempsDansClip } from "./clips";
import { type ExtrasAnimation, lireExtras, type Point } from "./extras";
import { noeud, type Personnage, type Piece } from "./modeles";
import type { Parametres } from "./parametres";
import { SCENE_DEPART } from "./scenes";
import {
  avancer,
  avancerEnPause,
  ecartLecture,
  estArrive,
  type Etat,
  etatInitial,
  lireMonde,
  type Monde,
  type Pose,
  poseDe,
  poserEn,
} from "./visite";
import type { Cible } from "./vues";

const APPARITION = "wp_apparition";
const BIBLIOTHEQUE = "wp_bibliotheque";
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

/** Au-delà, une image a été retardée (onglet caché, chargement) : la visite reprend sans sauter. En secondes. */
export const IMAGE_MAX = 0.5;

/**
 * Pose le personnage à chaque image. En visite, la machine à états de `visite.ts` décide de tout. Avec `?clip=` (page
 * d'essai du salon), un seul clip tourne en boucle : pose, place et mangas viennent du même temps écoulé.
 */
export class Lecteur {
  private readonly anim: ExtrasAnimation;
  private readonly mixer: AnimationMixer;
  private readonly actions: Map<string, AnimationAction>;
  private readonly mangas: Object3D[];
  private readonly cadence: number;
  private piece!: Piece;
  private monde!: Monde;
  private etat!: Etat;
  private ecoule = 0;
  private fige = false;
  /** Le fauteuil, et lui debout devant : tout ce que la caméra garde à l'image pendant la lecture. Vide sans zone manga. */
  private lecture = new Box3();
  /** Son corps en attente, dans son repère : ce qu'il occupe une fois arrivé dans une zone sans geste. */
  private attente = new Box3();

  constructor(
    private readonly personnage: Personnage,
    piece: Piece,
    readonly parametres: Parametres,
    private readonly clipDemande: boolean,
  ) {
    const { clip: nom, vitesse } = parametres;
    const { animations } = personnage.extras;
    const anim = animations[nom];
    if (!anim) throw new Error(`Clip absent du personnage : ${nom}`);
    this.anim = anim;
    this.cadence = anim.vitesse_m_s === undefined ? 1 : vitesse;
    const noms = Object.values(animations).flatMap((a) => Object.keys(a.manga ?? {}));
    this.mangas = [...new Set(noms)].map((n) => noeud(personnage.support, n));
    this.mixer = new AnimationMixer(personnage.support);
    this.actions = new Map(
      Object.keys(animations).map((n) => {
        const clip = personnage.clips.find((c) => c.name === n);
        if (!clip) throw new Error(`Clip absent du personnage : ${n}`);
        return [n, this.mixer.clipAction(clip).setEffectiveWeight(0).play()];
      }),
    );
    this.entrer(piece);
  }

  /** Le place à l'apparition de cette pièce. */
  entrer(piece: Piece) {
    this.piece = piece;
    const milieux = piece.zones.map(({ cible, volume }) => ({
      cible,
      milieu: new Box3().setFromObject(volume).getCenter(new Vector3()).toArray(),
    }));
    // Aucun regard dans les extras d'apparition : il se tourne vers la caméra. L'azimut se mesure depuis +z vers +x,
    // comme la rotation autour de +y.
    const { x, z } = piece.camera.vers;
    this.monde = lireMonde(piece.points, milieux, this.personnage.extras, Math.atan2(x, z));
    this.etat = etatInitial(this.monde);
    this.appliquer();
    this.attente = this.boiteCorps();
    if (this.monde.approche) this.lecture = this.boiteLecture();
  }

  private get essai(): boolean {
    return this.clipDemande && this.piece.nom === SCENE_DEPART;
  }

  get estFige(): boolean {
    return this.fige;
  }

  /** Ce que la caméra suit dans cette vue : le personnage, une fois le tome en main. `null` : elle montre la zone. */
  suivi(vue: string): Boite | null {
    const ecart = this.essai || vue !== this.etat.zone ? null : ecartLecture(this.etat, this.monde);
    if (!ecart) return null;
    const { min, max } = this.lecture.clone().translate(new Vector3(ecart[0], 0, ecart[1]));
    return { min: min.toArray(), max: max.toArray() };
  }

  /** Tout son corps, une fois arrivé dans cette zone sans geste : il y est debout, tourné vers elle. */
  corpsArrive(zone: Cible): Boite {
    const { position, rotationY } = poseDe(poserEn(this.etat, zone, this.monde), this.monde);
    const place = new Matrix4().makeRotationY(rotationY).setPosition(new Vector3(...position));
    const { min, max } = this.attente.clone().applyMatrix4(place);
    return { min: min.toArray(), max: max.toArray() };
  }

  /** Point du sol d'où part la visite. */
  get depart(): Point {
    return this.point(this.role(APPARITION));
  }

  /** Zone où il est arrivé, geste fini ; `null` en route, sans zone demandée, ou sur la page d'essai. */
  get arrivee(): string | null {
    return !this.essai && estArrive(this.etat, this.monde) ? this.etat.zone : null;
  }

  /**
   * `zone` : dernière zone demandée. `immediat` (mouvement réduit) : posé à sa place finale, sans marche. `pause` : il
   * finit ce qu'on lui a demandé, puis se fige ; sur la page d'essai, le clip s'arrête.
   */
  avancer(delta: number, zone: string | null, immediat: boolean, pause: boolean) {
    if (this.fige) return;
    if (!pause) this.ecoule += delta * this.cadence;
    if (immediat) this.etat = poserEn(this.etat, zone, this.monde);
    // Mouvement réduit : le temps s'arrête, les boucles d'attente et de lecture aussi.
    const faire = pause ? avancerEnPause : avancer;
    this.etat = faire(this.etat, zone, immediat ? 0 : Math.min(delta, IMAGE_MAX), this.monde);
    this.appliquer();
  }

  /**
   * Arrête le personnage à cet instant (captures et tests) ; `null` le relance. En visite : l'instant compté depuis
   * l'apparition, comme si `zone` venait d'être choisie.
   */
  figer(temps: number | null, zone: string | null, immediat: boolean) {
    this.fige = temps !== null;
    if (temps === null) return;
    this.ecoule = temps;
    const depart = etatInitial(this.monde);
    this.etat = avancer(immediat ? poserEn(depart, zone, this.monde) : depart, zone, temps, this.monde);
    this.appliquer();
  }

  /** Ce que fait le personnage, pour les tests. */
  get visite() {
    const { zone, geste, image } = this.etat;
    return { zone, geste: geste.type, ...image, arrive: estArrive(this.etat, this.monde) };
  }

  private appliquer() {
    const { position, rotationY, images, mangas } = this.essai
      ? this.poseEssai()
      : poseDe(this.etat, this.monde);
    for (const [nom, action] of this.actions) {
      const image = images.find((i) => i.clip === nom);
      action.setEffectiveWeight(image?.poids ?? 0);
      if (image) action.time = image.temps;
    }
    this.mixer.update(0);
    for (const m of this.mangas) m.visible = mangas.includes(m.name);
    this.personnage.support.position.set(...position);
    this.personnage.support.rotation.y = rotationY;
  }

  private poseEssai(): Pose {
    const { duree_s, manga = {} } = this.anim;
    const temps = tempsDansClip(this.ecoule, duree_s);
    return {
      ...this.place(),
      images: [{ clip: this.parametres.clip, temps, poids: 1 }],
      mangas: Object.keys(manga).filter((nom) => mangaVisible(manga[nom], temps, duree_s)),
    };
  }

  private place(): { position: Point; rotationY: number } {
    const { lieu, vitesse_m_s } = this.anim;
    if (vitesse_m_s !== undefined)
      return allerRetour(vitesse_m_s * this.ecoule, this.depart, this.point(this.role(BIBLIOTHEQUE)));
    if (lieu === "approche") {
      const { position, rotation_y_deg } = this.personnage.extras.approche_fauteuil;
      return { position, rotationY: MathUtils.degToRad(rotation_y_deg) };
    }
    if (lieu !== undefined) {
      const e = lireExtras<{ rotation_y_deg: number }>(noeud(this.piece.scene, lieu), ["rotation_y_deg"]);
      return { position: this.point(lieu), rotationY: MathUtils.degToRad(e.rotation_y_deg) };
    }
    return { position: this.depart, rotationY: this.monde.capDepart };
  }

  private role(role: string): string {
    return `${this.piece.nom}__${role}`;
  }

  private point(nom: string): Point {
    return noeud(this.piece.scene, nom).getWorldPosition(new Vector3()).toArray();
  }

  private boiteLecture(): Box3 {
    const { depuis, position, rotation_y_deg } = this.personnage.extras.approche_fauteuil;
    const { assise } = lireExtras<{ assise: { meuble: string } }>(noeud(this.piece.scene, depuis), [
      "assise",
    ]);
    const devant = new Matrix4()
      .makeRotationY(MathUtils.degToRad(rotation_y_deg))
      .setPosition(new Vector3(...position));
    return new Box3()
      .setFromObject(noeud(this.piece.scene, this.role(assise.meuble)))
      .union(this.attente.clone().applyMatrix4(devant));
  }

  /** Boîte du corps tel qu'il est posé, dans le repère du personnage. */
  private boiteCorps(): Box3 {
    const { support } = this.personnage;
    support.updateMatrixWorld(true);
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
    return boite;
  }

  mesurer(camera: Camera): Mesures {
    const { support } = this.personnage;
    support.updateMatrixWorld(true);
    const os = OS_MESURES.map((n) => [
      n,
      support.worldToLocal(noeud(support, n).getWorldPosition(new Vector3())).toArray(),
    ]);
    const boite = this.boiteCorps();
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
