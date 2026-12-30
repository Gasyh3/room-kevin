import {
  type Box3,
  Color,
  DirectionalLight,
  Fog,
  Group,
  HemisphereLight,
  type Mesh,
  type Object3D,
  PointLight,
  Vector3,
} from "three";
import { AMBIANCES, BROUILLARD, DUREE_TRANSITION, type NomAmbiance, OMBRES } from "./ambiance";
import type { Point } from "./extras";

/** LED de la pièce : une lumière, ou la bande qui brille. */
export interface Led {
  /** `led_intensite` des extras. */
  facteurs: Record<string, number>;
  /** Reçoit le facteur du moment et le gain de l'ambiance. */
  regler: (facteur: number, gain: number) => void;
}

/** Ce que l'ambiance change dans la pièce. */
export interface Decor {
  leds: readonly Led[];
  /** Rideaux, et la place de leur forme fermée parmi leurs déformations. */
  rideaux?: { maillage: Mesh; forme: number };
  /** Boîte de toute la pièce : la carte d'ombres la couvre, sans plus. */
  boite: Box3;
  /** Point visé par le soleil. */
  cible: Object3D;
  /** Place de la lampe d'appoint. */
  appoint: Point;
}

type Etat = { [cle: string]: number | readonly number[] | Etat };

const rvb = (couleur: string) => new Color(couleur).toArray();

/** Réglages d'une ambiance en nombres seulement, pour les mélanger. */
function etatDe(nom: NomAmbiance, leds: readonly Led[]) {
  const { fond, soleil, ciel, gainLed, appoint, rideaux, survol } = AMBIANCES[nom];
  return {
    fond: rvb(fond),
    soleil: {
      couleur: rvb(soleil.couleur),
      intensite: soleil.intensite,
      direction: new Vector3(...soleil.direction).normalize().toArray() as number[],
    },
    ciel: { haut: rvb(ciel.haut), bas: rvb(ciel.bas), intensite: ciel.intensite },
    leds: leds.map(({ facteurs }) => {
      const facteur = facteurs[nom];
      if (facteur === undefined) throw new Error(`led_intensite.${nom} absent de la pièce`);
      return facteur;
    }),
    gainLed,
    appoint: { couleur: rvb(appoint.couleur), intensite: appoint.intensite },
    rideaux: rideaux as number,
    survol: { ...survol },
  } satisfies Etat;
}
type EtatAmbiance = ReturnType<typeof etatDe>;

function melanger<E extends Etat | number | readonly number[]>(a: E, b: E, part: number): E {
  if (typeof a === "number") return (a + ((b as number) - a) * part) as E;
  if (Array.isArray(a))
    return a.map((x: number, i) => melanger(x, (b as readonly number[])[i]!, part)) as unknown as E;
  return Object.fromEntries(
    Object.entries(a).map(([cle, x]) => [cle, melanger(x, (b as Etat)[cle]!, part)]),
  ) as E;
}

/**
 * Lumières, ciel et rideaux. Les lumières sont les mêmes dans les trois ambiances et d'une pièce à l'autre : en
 * ajouter ou en retirer une ferait recompiler tous les matériaux, donc un à-coup à chaque changement.
 */
export class Atmosphere {
  readonly fond = new Color();
  readonly brouillard = new Fog(0, BROUILLARD.pres, BROUILLARD.loin);
  readonly lumieres = new Group();
  private readonly soleil = new DirectionalLight();
  private readonly ciel = new HemisphereLight();
  private readonly appoint = new PointLight();
  private etat!: EtatAmbiance;
  private depart!: EtatAmbiance;
  private temps = DUREE_TRANSITION;

  constructor(
    private decor: Decor,
    private but: NomAmbiance,
    readonly tailleOmbres: number = OMBRES.taille,
  ) {
    const { soleil, ciel, appoint } = this;
    soleil.castShadow = true;
    soleil.shadow.mapSize.set(tailleOmbres, tailleOmbres);
    soleil.shadow.bias = OMBRES.biais;
    soleil.shadow.normalBias = OMBRES.biaisNormale;
    soleil.shadow.radius = OMBRES.rayon;
    this.lumieres.add(soleil, ciel, appoint);
    this.entrer(decor);
  }

  /** Éclaire cette pièce, dans l'ambiance voulue et sans transition. */
  entrer(decor: Decor) {
    this.decor = decor;
    this.soleil.target = decor.cible;
    this.appoint.position.set(...decor.appoint);
    this.temps = DUREE_TRANSITION;
    this.etat = this.depart = etatDe(this.but, decor.leds);
    this.appliquer();
  }

  get enTransition(): boolean {
    return this.temps < DUREE_TRANSITION;
  }

  /** Poids de la forme fermée des rideaux : 0 ouverts, 1 fermés. */
  get rideaux(): number {
    return this.etat.rideaux;
  }

  /** Éclairage du survol dans l'ambiance du moment. */
  get survol(): { gain: number; lueur: number } {
    return this.etat.survol;
  }

  /** Va vers l'ambiance `nom`, depuis l'état du moment. Vrai si l'image a changé. */
  avancer(nom: NomAmbiance, delta: number, immediat: boolean): boolean {
    if (nom !== this.but) {
      this.but = nom;
      this.depart = this.etat;
      this.temps = 0;
      // Cette image commence le mouvement : `delta` compte le temps d'avant la demande.
      if (!immediat) return true;
    }
    if (!this.enTransition) return false;
    this.temps = immediat ? DUREE_TRANSITION : Math.min(this.temps + delta, DUREE_TRANSITION);
    const u = this.temps / DUREE_TRANSITION;
    const arrivee = etatDe(nom, this.decor.leds);
    this.etat = u === 1 ? arrivee : melanger(this.depart, arrivee, u * u * (3 - 2 * u));
    this.appliquer();
    return true;
  }

  private appliquer() {
    const { fond, soleil, ciel, leds, gainLed, appoint, rideaux } = this.etat;
    this.fond.fromArray(fond);
    this.brouillard.color.copy(this.fond);
    this.ciel.color.fromArray(ciel.haut);
    this.ciel.groundColor.fromArray(ciel.bas);
    this.ciel.intensity = ciel.intensite;
    this.appoint.color.fromArray(appoint.couleur);
    this.appoint.intensity = appoint.intensite;
    this.soleil.color.fromArray(soleil.couleur);
    this.soleil.intensity = soleil.intensite;
    this.orienterSoleil(new Vector3().fromArray(soleil.direction));
    this.decor.leds.forEach((led, i) => led.regler(leds[i]!, gainLed));
    if (this.decor.rideaux) {
      const { maillage, forme } = this.decor.rideaux;
      maillage.morphTargetInfluences![forme] = rideaux;
    }
  }

  /** Place le soleil et serre sa carte d'ombres autour de la pièce : plus le cadre est petit, plus l'ombre est fine. */
  private orienterSoleil(direction: Vector3) {
    const { soleil, decor } = this;
    const visee = decor.cible.getWorldPosition(new Vector3());
    soleil.position.copy(direction).setLength(OMBRES.distance).add(visee);
    soleil.updateMatrixWorld();
    const { camera } = soleil.shadow;
    camera.position.copy(soleil.position);
    camera.lookAt(visee);
    camera.updateMatrixWorld();
    const { min, max } = decor.boite.clone().expandByScalar(0.1).applyMatrix4(camera.matrixWorldInverse);
    Object.assign(camera, {
      left: min.x,
      right: max.x,
      bottom: min.y,
      top: max.y,
      near: -max.z,
      far: -min.z,
    });
    camera.updateProjectionMatrix();
  }
}
