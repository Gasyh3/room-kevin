// Tous les réglages des trois ambiances. Points de départ : assets-3d/CONVENTIONS.md §12, puis réglés sur captures.

import type { SceneDisponible } from "./scenes";

type Couleur = `#${string}`;
type Point = readonly [number, number, number];

/** Noms des ambiances : ce sont aussi les clés de `led_intensite` dans les extras des pièces. */
export type NomAmbiance = "jour" | "crepuscule" | "nuit";

export interface Reglages {
  nom: string;
  /** Heure de début, incluse ; l'ambiance dure jusqu'au début de la suivante. */
  debut: `${number}:${number}`;
  /** Ciel autour de la pièce, brouillard et fond de la page. */
  fond: Couleur;
  /** Texte posé directement sur le fond (« Chargement… »). */
  texte: Couleur;
  /** Lumière directionnelle, avec ombres : le soleil, ou la lune. Seule sa direction compte, pas sa distance. */
  soleil: { couleur: Couleur; intensite: number; direction: Point };
  /** Lumière du ciel : `haut` éclaire ce qui regarde en l'air, `bas` est le reflet du sol. */
  ciel: { haut: Couleur; bas: Couleur; intensite: number };
  /** Multiplie la `puissance` des lumières de LED, en plus du `led_intensite` des extras. */
  gainLed: number;
  /** Lampe ponctuelle sans ombre, en candelas. */
  appoint: { couleur: Couleur; intensite: number };
  /** 0 : rideaux ouverts ; 1 : fermés. */
  rideaux: 0 | 1;
  /** Zone survolée : chaque couleur est multipliée par `gain` ; `lueur` s'ajoute, pour les objets noirs. */
  survol: { gain: number; lueur: number };
}

/** Dans l'ordre de la journée. */
export const AMBIANCES: Record<NomAmbiance, Reglages> = {
  jour: {
    nom: "Jour",
    debut: "07:00",
    fond: "#9FD3F0",
    texte: "#1F2A37",
    soleil: { couleur: "#FFF4E0", intensite: 2.4, direction: [4, 9, 6] },
    ciel: { haut: "#E3EEFF", bas: "#D6DCE6", intensite: 2.1 },
    gainLed: 1,
    appoint: { couleur: "#FFD2A0", intensite: 0 },
    rideaux: 0,
    survol: { gain: 2, lueur: 0.022 },
  },
  crepuscule: {
    nom: "Crépuscule",
    debut: "18:00",
    fond: "#E9926B",
    texte: "#1F2A37",
    soleil: { couleur: "#FF9A50", intensite: 3.2, direction: [-2.4, 2.6, 7] },
    ciel: { haut: "#C99AA8", bas: "#A06A58", intensite: 1.7 },
    gainLed: 3,
    appoint: { couleur: "#FFB070", intensite: 6 },
    rideaux: 0,
    survol: { gain: 2, lueur: 0.022 },
  },
  nuit: {
    nom: "Nuit",
    debut: "20:30",
    fond: "#141C3A",
    texte: "#E8ECF6",
    soleil: { couleur: "#9FB4FF", intensite: 0.6, direction: [5, 8, 5] },
    ciel: { haut: "#8A7690", bas: "#94786C", intensite: 1 },
    gainLed: 8,
    appoint: { couleur: "#FFB878", intensite: 12 },
    rideaux: 1,
    survol: { gain: 2, lueur: 0.022 },
  },
};

export const NOMS_AMBIANCES = Object.keys(AMBIANCES) as NomAmbiance[];

/** Passage d'une ambiance à l'autre, en secondes. */
export const DUREE_TRANSITION = 1.5;

/**
 * Place de la lampe d'appoint dans chaque pièce, en mètres : entre le personnage et le premier plan. Commune aux trois
 * ambiances, pour qu'elle ne se déplace pas.
 */
export const PLACE_APPOINT: Record<SceneDisponible, Point> = {
  salon: [0.3, 2, 2],
  bureau: [0.9, 1.6, 1.6],
};

/** Distances du brouillard, communes : la caméra se place d'après `pres`, et le salon reste devant. */
export const BROUILLARD = { pres: 20, loin: 34 } as const;

/**
 * Ombres du soleil et de la lune. Le cadre de la carte s'ajuste seul au salon. À 2048, le bord des ombres reste granuleux
 * sous la fenêtre ; 4096 pèse 67 Mo au lieu de 38, sans gain visible.
 */
export const OMBRES = {
  taille: 3072,
  /** 16,8 Mo : son écran, petit et dense, cache mieux le grain. */
  tailleTelephone: 2048,
  biais: -0.0003,
  biaisNormale: 0.015,
  rayon: 1.5,
  distance: 15,
} as const;
