/** Format pour lequel `ortho_hauteur` est calculé dans les GLB (CONVENTIONS §12). */
const FORMAT_REFERENCE = 16 / 9;

/**
 * Hauteur visible, en mètres, de la caméra orthographique. Sur un écran plus étroit que le 16:9, elle grandit
 * pour garder toute la largeur ; sur un écran plus large, elle ne change pas.
 */
export function hauteurVisible(orthoHauteur: number, largeurEcran: number, hauteurEcran: number): number {
  const format = largeurEcran / hauteurEcran;
  return orthoHauteur * Math.max(1, FORMAT_REFERENCE / format);
}
