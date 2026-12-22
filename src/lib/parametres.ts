export interface Parametres {
  clip: string;
  vitesse: number;
}

export const CLIP_DEFAUT = "attente";
const VITESSE = { min: 0.5, max: 2, defaut: 1 };

/** Lit `?clip=` et `?vitesse=`. Toute valeur inconnue ou hors bornes revient au défaut. */
export function lireParametres(recherche: string, clipsConnus: readonly string[]): Parametres {
  const p = new URLSearchParams(recherche);
  const clip = p.get("clip") ?? CLIP_DEFAUT;
  const vitesse = Number(p.get("vitesse") ?? VITESSE.defaut);
  return {
    clip: clipsConnus.includes(clip) ? clip : CLIP_DEFAUT,
    vitesse: vitesse >= VITESSE.min && vitesse <= VITESSE.max ? vitesse : VITESSE.defaut,
  };
}
