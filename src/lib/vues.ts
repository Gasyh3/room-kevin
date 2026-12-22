import type { Boite } from "./cadrage";

/** Vue de toute la scène : le cadrage de `<scène>__camera_cible`. Les autres vues portent la `cible` de leur zone. */
export const ENSEMBLE = "ensemble";

/** Zone de clic trouvée dans le GLB par ses extras. */
export interface Zone {
  cible: string;
  boite: Boite;
}

/** Nom affiché de chaque `cible`. L'ordre des lignes est celui de la navigation. */
const NOMS = new Map([
  ["guitare", "Guitare"],
  ["jeux_video", "Jeux vidéo"],
  ["manga", "Manga"],
  ["musique", "Musique"],
]);

export function nomZone(cible: string): string {
  const nom = NOMS.get(cible);
  if (nom === undefined) throw new Error(`Zone de clic sans nom affiché : ${cible}`);
  return nom;
}

/** Zones dans l'ordre de la navigation. Une zone inconnue arrête le chargement : il lui faut un nom. */
export function ordonner(zones: readonly Zone[]): Zone[] {
  const rang = new Map([...NOMS.keys()].map((cible, i) => [cible, i]));
  for (const { cible } of zones) nomZone(cible);
  return [...zones].sort((a, b) => rang.get(a.cible)! - rang.get(b.cible)!);
}

/** Zone suivante (1) ou précédente (−1), en boucle. Depuis l'ensemble : la première ou la dernière. */
export function voisine(cibles: readonly string[], vue: string, sens: 1 | -1): string {
  const i = cibles.indexOf(vue);
  const suivant = i === -1 && sens === -1 ? cibles.length - 1 : (i + sens + cibles.length) % cibles.length;
  return cibles[suivant] ?? ENSEMBLE;
}
