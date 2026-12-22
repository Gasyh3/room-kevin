// Ambiance « jour » d'assets-3d/CONVENTIONS.md §12. Les deux autres viendront en P05.
export const JOUR = {
  /** Clé des facteurs `led_intensite` des extras du salon. */
  nom: "jour",
  fond: "#9FD3F0",
  brouillard: { pres: 20, loin: 34 },
  // Seule la direction du soleil compte (lumière directionnelle).
  soleil: { couleur: "#FFF4E0", intensite: 2.4, direction: [4, 9, 6] },
  ciel: { haut: "#E3EEFF", bas: "#C9B48A", intensite: 1.5 },
} as const;

/** Ombres du soleil (CONVENTIONS §12) : cadre de ± 6 m autour du salon. */
export const OMBRES = {
  taille: 2048,
  biais: -0.0003,
  biaisNormale: 0.015,
  demiCadre: 6,
  distance: 15,
} as const;
