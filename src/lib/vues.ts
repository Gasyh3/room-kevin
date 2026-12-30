import type { Boite } from "./cadrage";
import { PIECES, type SceneDisponible } from "./scenes";

/** Vue de toute la scène : le cadrage de `<scène>__camera_cible`. Les autres vues portent la `cible` de leur zone. */
export const ENSEMBLE = "ensemble";

/** Zone de clic trouvée dans le GLB par ses extras. */
export interface Zone {
  cible: string;
  boite: Boite;
}

/** Nom affiché de chaque `cible`, pièce par pièce. L'ordre des lignes est celui de la navigation. */
const NOMS_PAR_PIECE = {
  salon: { jeux_video: "Jeux vidéo", manga: "Manga", musique: "Musique" },
  bureau: { projets: "Projets", diplomes: "Diplômes", competences: "Compétences" },
} as const satisfies Record<SceneDisponible, Record<string, string>>;
type Noms = typeof NOMS_PAR_PIECE;

/** Zones de clic du modèle que l'application ignore : leurs objets sont de simples décors. */
const DECORS: readonly string[] = ["guitare"];

export const estDecor = (cible: string) => DECORS.includes(cible);

/** Zones que l'application sait nommer. */
export type Cible = { [P in keyof Noms]: keyof Noms[P] }[keyof Noms];
export type CibleSalon = keyof Noms["salon"];

/** Zones d'une pièce, dans l'ordre de la navigation. */
export const ciblesDe = (piece: SceneDisponible) => Object.keys(NOMS_PAR_PIECE[piece]) as Cible[];

/** Toutes les zones, pièce après pièce. */
export const CIBLES = PIECES.flatMap(ciblesDe);

const NOMS = new Map<string, string>(Object.values(NOMS_PAR_PIECE).flatMap((noms) => Object.entries(noms)));

export const estCible = (vue: string): vue is Cible => NOMS.has(vue);

export function nomZone(cible: string): string {
  const nom = NOMS.get(cible);
  if (nom === undefined) throw new Error(`Zone de clic sans nom affiché : ${cible}`);
  return nom;
}

/** Zones dans l'ordre de la navigation. Une zone inconnue arrête le chargement : il lui faut un nom. */
export function ordonner<Z extends Zone>(zones: readonly Z[]): Z[] {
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
