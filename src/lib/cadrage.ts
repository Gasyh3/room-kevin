import type { Point } from "./extras";

/** Format pour lequel `ortho_hauteur` est calculé dans les GLB (CONVENTIONS §12). */
const FORMAT_REFERENCE = 16 / 9;

/** Part de l'écran laissée libre de chaque côté d'une zone, pour garder un peu de décor autour. */
export const MARGE_ZONE = 0.15;

export interface Boite {
  min: Point;
  max: Point;
}

/** Ce que montre la caméra : le point au centre de l'écran et la hauteur visible, en mètres. */
export interface Cadre {
  centre: Point;
  hauteur: number;
}

export interface Ecran {
  largeur: number;
  hauteur: number;
  /** Bande occupée par la barre de navigation, en bas de l'écran. Mêmes unités. */
  barre: number;
  /** Bandes prises par le panneau ouvert, à droite et en bas (barre comprise). Mêmes unités. */
  panneau?: Reserve;
}

export interface Reserve {
  droite: number;
  bas: number;
}

/**
 * Hauteur visible, en mètres, de la caméra orthographique. Sur un écran plus étroit que le 16:9, elle grandit
 * pour garder toute la largeur ; sur un écran plus large, elle ne change pas.
 */
export function hauteurVisible(orthoHauteur: number, largeurEcran: number, hauteurEcran: number): number {
  const format = largeurEcran / hauteurEcran;
  return orthoHauteur * Math.max(1, FORMAT_REFERENCE / format);
}

/**
 * Cadre centré sur une boîte, vue depuis la direction `vers` (unitaire, de la cible vers la caméra). La boîte
 * reste au milieu de l'écran : la bande de la barre est donc réservée en bas et, par symétrie, en haut. Avec un
 * panneau, elle est au milieu de la place qu'il laisse au-dessus de la barre.
 */
export function cadrerBoite({ min, max }: Boite, vers: Point, ecran: Ecran): Cadre {
  const demi = [0, 1, 2].map((i) => (max[i]! - min[i]!) / 2);
  const [x, y, z] = vers;
  const horizontal = Math.hypot(x, z);
  const droite = [z / horizontal, 0, -x / horizontal];
  const haut = [(-x * y) / horizontal, horizontal, (-z * y) / horizontal];
  // Étendue de la boîte à l'écran, le long d'un axe de la caméra.
  const etendue = (axe: number[]) => 2 * demi.reduce((somme, d, i) => somme + d * Math.abs(axe[i]!), 0);

  const part = 1 - 2 * MARGE_ZONE;
  // Écran presque aussi bas que la barre : on garde au moins un tiers de la hauteur pour la zone.
  const { panneau } = ecran;
  const pris = panneau ? Math.max(panneau.bas, ecran.barre) : 2 * ecran.barre;
  const hauteurUtile = Math.max(ecran.hauteur - pris, ecran.hauteur / 3);
  const largeurUtile = ecran.largeur - (panneau?.droite ?? 0);
  const metresParPixel = Math.max(etendue(haut) / hauteurUtile, etendue(droite) / largeurUtile) / part;
  const milieu = [(min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2] as const;
  // La caméra vise à côté de la boîte : celle-ci passe du milieu de l'écran à celui de la place libre.
  const versDroite = ((panneau?.droite ?? 0) / 2) * metresParPixel;
  const versBas = panneau ? ((ecran.hauteur - hauteurUtile) / 2) * metresParPixel : 0;
  const viser = (i: 0 | 1 | 2) => milieu[i] + versDroite * droite[i]! - versBas * haut[i]!;
  return {
    centre: panneau ? [viser(0), viser(1), viser(2)] : milieu,
    hauteur: metresParPixel * ecran.hauteur,
  };
}
