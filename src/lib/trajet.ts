import type { Cadre } from "./cadrage";

/** Durée d'un changement de vue, en secondes. */
export const DUREE_TRAJET = 0.9;

/** Plus grand : la caméra colle davantage à ce qu'elle suit. En 1/s ; elle rattrape l'essentiel en 4 / RAIDEUR s. */
const RAIDEUR = 4;

// Le logarithme de la hauteur, et non la hauteur : le grossissement paraît alors régulier.
const versEtat = ({ centre, hauteur }: Cadre) => [...centre, Math.log(hauteur)];

/**
 * Mouvement de la caméra d'un cadre à un autre : courbe d'Hermite cubique, arrêtée à l'arrivée. Un nouveau
 * trajet lancé en route repart du cadre et de la vitesse du moment, donc sans saut ni à-coup. Une fois arrivée, la
 * caméra peut suivre un cadre qui bouge.
 */
export class Trajet {
  private depart: number[];
  private arrivee: number[];
  private vitesse = [0, 0, 0, 0];
  private temps = DUREE_TRAJET;
  /** Vitesse une fois arrivée : nulle, sauf pendant un suivi. */
  private elan = [0, 0, 0, 0];

  constructor(cadre: Cadre) {
    this.depart = this.arrivee = versEtat(cadre);
  }

  get fini(): boolean {
    return this.temps >= DUREE_TRAJET;
  }

  get cadre(): Cadre {
    const [x, y, z, h] = this.etat() as [number, number, number, number];
    return { centre: [x, y, z], hauteur: Math.exp(h) };
  }

  aller(cadre: Cadre) {
    const [etat, vitesse] = [this.etat(), this.vitesseCourante()];
    this.depart = etat;
    this.vitesse = vitesse;
    this.arrivee = versEtat(cadre);
    this.temps = 0;
    this.elan = [0, 0, 0, 0];
  }

  /** Place la caméra sans mouvement. */
  poser(cadre: Cadre) {
    this.depart = this.arrivee = versEtat(cadre);
    this.vitesse = [0, 0, 0, 0];
    this.temps = DUREE_TRAJET;
    this.elan = [0, 0, 0, 0];
  }

  /**
   * Trajet fini : rejoint en douceur un cadre qui peut bouger, sans le dépasser. Ressort amorti au plus juste, résolu
   * exactement : stable quelle que soit la durée de l'image.
   */
  suivre(cadre: Cadre, delta: number) {
    const but = versEtat(cadre);
    const reste = Math.exp(-RAIDEUR * delta);
    const [ecarts, elan] = [this.arrivee.map((x, i) => x - but[i]!), this.elan];
    const pentes = ecarts.map((e, i) => elan[i]! + RAIDEUR * e);
    this.arrivee = but.map((x, i) => x + (ecarts[i]! + pentes[i]! * delta) * reste);
    this.elan = elan.map((v, i) => (v - RAIDEUR * pentes[i]! * delta) * reste);
  }

  avancer(delta: number) {
    this.temps = Math.min(this.temps + delta, DUREE_TRAJET);
  }

  private etat(): number[] {
    if (this.fini) return this.arrivee;
    const u = this.temps / DUREE_TRAJET;
    const [part, elan] = [u * u * (3 - 2 * u), u * (1 - u) ** 2 * DUREE_TRAJET];
    return this.depart.map((a, i) => a + (this.arrivee[i]! - a) * part + this.vitesse[i]! * elan);
  }

  private vitesseCourante(): number[] {
    if (this.fini) return this.elan;
    const u = this.temps / DUREE_TRAJET;
    const [part, elan] = [(6 * u * (1 - u)) / DUREE_TRAJET, (1 - u) * (1 - 3 * u)];
    return this.depart.map((a, i) => (this.arrivee[i]! - a) * part + this.vitesse[i]! * elan);
  }
}
