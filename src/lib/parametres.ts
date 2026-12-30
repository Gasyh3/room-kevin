import { FACTEUR_MARCHE } from "./clips";
import { PIECES, SCENE_DEPART, type SceneDisponible } from "./scenes";
import { ENSEMBLE } from "./vues";

export interface Parametres {
  clip: string;
  vitesse: number;
}

export const CLIP_DEFAUT = "attente";
const VITESSE = { min: 0.5, max: 2 };

/**
 * Lit `?clip=` et `?vitesse=`. Toute valeur inconnue ou hors bornes revient au défaut : `attente`, et une vitesse de
 * `FACTEUR_MARCHE` pour les marches, 1 pour les autres clips.
 */
export function lireParametres(
  recherche: string,
  clipsConnus: readonly string[],
  marches: readonly string[],
): Parametres {
  const p = new URLSearchParams(recherche);
  const demande = p.get("clip") ?? CLIP_DEFAUT;
  const clip = clipsConnus.includes(demande) ? demande : CLIP_DEFAUT;
  const vitesse = Number(p.get("vitesse") ?? NaN);
  const defaut = marches.includes(clip) ? FACTEUR_MARCHE : 1;
  return {
    clip,
    vitesse: vitesse >= VITESSE.min && vitesse <= VITESSE.max ? vitesse : defaut,
  };
}

/** Vrai avec un `?clip=` connu : ce clip tourne en boucle, le personnage ne suit pas les zones. */
export const estEssai = (recherche: string, clipsConnus: readonly string[]) =>
  clipsConnus.includes(new URLSearchParams(recherche).get("clip") ?? "");

/** Lit `?piece=` ; toute autre valeur donne le salon. `?clip=` aussi : la page d'essai se sert de ses points de passage. */
export function lirePiece(recherche: string): SceneDisponible {
  const p = new URLSearchParams(recherche);
  if (p.has("clip")) return SCENE_DEPART;
  return PIECES.find((nom) => nom === p.get("piece")) ?? SCENE_DEPART;
}

/** Lit `?vue=` : la cible d'une zone de la scène ; toute autre valeur donne la vue d'ensemble. */
export function lireVue(recherche: string, cibles: readonly string[]): string {
  const vue = new URLSearchParams(recherche).get("vue") ?? ENSEMBLE;
  return cibles.includes(vue) ? vue : ENSEMBLE;
}
