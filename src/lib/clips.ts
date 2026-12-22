import type { Point } from "./extras";

/** Instant à lire dans le clip après `ecoule` secondes, clip rejoué en boucle. La dernière image reste lisible. */
export function tempsDansClip(ecoule: number, duree: number): number {
  return ecoule <= duree ? ecoule : ecoule % duree;
}

/** Vrai de `debut` (compris) à `fin` (non compris, sauf si l'intervalle va jusqu'à la fin du clip). */
export function mangaVisible(
  intervalle: readonly [number, number] | undefined,
  temps: number,
  duree: number,
): boolean {
  if (!intervalle) return false;
  const [debut, fin] = intervalle;
  return temps >= debut && (temps < fin || fin >= duree);
}

/** Position et rotation (autour de +y, en radians) après `distance` mètres d'aller-retour entre a et b. */
export function allerRetour(distance: number, a: Point, b: Point): { position: Point; rotationY: number } {
  const [dx, dz] = [b[0] - a[0], b[2] - a[2]];
  const longueur = Math.hypot(dx, dz);
  const s = distance % (2 * longueur);
  const aller = s < longueur;
  const part = (aller ? s : 2 * longueur - s) / longueur;
  return {
    position: [a[0] + dx * part, a[1] + (b[1] - a[1]) * part, a[2] + dz * part],
    // Le personnage regarde vers +z : la rotation qui l'amène sur (x, z) est atan2(x, z).
    rotationY: aller ? Math.atan2(dx, dz) : Math.atan2(-dx, -dz),
  };
}
