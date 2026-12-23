import { OMBRES } from "./ambiance";

/** Écran tactile dont le petit côté fait moins de 600 px, debout ou couché. Une tablette n'en est pas un. */
export const estTelephone = () =>
  window.matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) < 600;

/** Côté de la carte d'ombres, en texels. Choisi au chargement : tourner l'appareil ne le change pas. */
export const tailleOmbres = () => (estTelephone() ? OMBRES.tailleTelephone : OMBRES.taille);
