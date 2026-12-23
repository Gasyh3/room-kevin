// Forme des extras glTF lus par l'application (assets-3d/CONVENTIONS.md §5 et §13).

export type Point = readonly [number, number, number];

export interface ExtrasAnimation {
  duree_s: number;
  boucle: boolean;
  /** Présent pour les marches : l'application déplace la racine à cette vitesse. */
  vitesse_m_s?: number;
  /** `approche` (extra `approche_fauteuil`) ou nom d'un point de passage du salon ; absent : libre. */
  lieu?: string;
  /** Nœud du manga → [apparaît, disparaît], en secondes. */
  manga?: Record<string, [number, number]>;
}

export interface ExtrasPersonnage {
  approche_fauteuil: {
    position: Point;
    rotation_y_deg: number;
    /** Point de passage d'où l'on vient. */
    depuis: string;
    demi_tour: "gauche" | "droite";
    /** Instant du cycle où la marche s'arrête, en secondes. */
    arret_marche_s: number;
  };
  /** Fondu entre la marche et une autre pose, en secondes. */
  fondu_marche_s: number;
  /** Instants du cycle où la marche peut être tenue pour un fondu. */
  marche_tenue_s: readonly number[];
  animations: Record<string, ExtrasAnimation>;
}

export interface ExtrasCamera {
  azimut_deg: number;
  elevation_deg: number;
  ortho_hauteur: number;
}

export interface ExtrasZone {
  cible: string;
  /** Rôles des nœuds à éclairer au survol : `<scène>__<rôle>`. */
  objets: string[];
  meuble?: string;
}

export interface ExtrasLumiere {
  type: string;
  couleur: string;
  puissance: number;
  largeur_m: number;
  hauteur_m: number;
  portee_m: number;
  led_intensite: Record<string, number>;
}

/** Rend les extras du nœud ; échoue avec un message clair s'il en manque un, plutôt que d'inventer une valeur. */
export function lireExtras<T extends object>(
  noeud: { name: string; userData: Record<string, unknown> },
  cles: readonly (keyof T & string)[],
): T {
  const manquantes = cles.filter((cle) => noeud.userData[cle] === undefined);
  if (manquantes.length > 0)
    throw new Error(`Extras absents sur ${noeud.name || "un nœud"} : ${manquantes.join(", ")}`);
  return noeud.userData as T;
}
