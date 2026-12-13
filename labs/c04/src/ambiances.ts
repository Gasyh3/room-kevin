// Valeurs des trois ambiances de Kevin's Room (C04, provisoires). Seul fichier à retoucher pour les régler.
// Repère Three.js : Y vers le haut ; la caméra isométrique regarde depuis +X / +Y / +Z.
// Le mur va de x = −1 à +1 m, y = 0 à 2,5 m, z = ±0,075 m (face avant vers +Z, côté caméra).
// Intensités au sens « physique » de three r155+ (directionnelle et ambiante : ≈ π pour l'albédo plein ;
// ponctuelles en candelas, décroissance 2).

export type NomAmbiance = "jour" | "crepuscule" | "nuit";

export interface Ambiance {
  libelle: string;
  fond: string;
  brouillard: { couleur: string; pres: number; loin: number };
  directionnelle: { couleur: string; intensite: number; position: [number, number, number] };
  ambiante: { couleur: string; intensite: number };
  ponctuelles: { couleur: string; intensite: number; distance: number; position: [number, number, number] }[];
}

export const AMBIANCES: Record<NomAmbiance, Ambiance> = {
  // Lumineux, fenêtre ouverte : soleil haut, légèrement chaud ; ambiance bleutée claire.
  jour: {
    libelle: "JOUR",
    fond: "#9FD3F0",
    brouillard: { couleur: "#9FD3F0", pres: 20, loin: 34 },
    directionnelle: { couleur: "#FFF4E0", intensite: 2.4, position: [4, 9, 6] },
    ambiante: { couleur: "#E3EEFF", intensite: 1.5 },
    ponctuelles: [],
  },
  // Coucher de soleil : soleil bas et orangé, venant de la gauche ; ambiance mauve.
  crepuscule: {
    libelle: "CRÉPUSCULE",
    fond: "#E9926B",
    brouillard: { couleur: "#E9926B", pres: 18, loin: 32 },
    directionnelle: { couleur: "#FF9A50", intensite: 2.6, position: [-3, 2.2, 7] },
    ambiante: { couleur: "#9B7AB5", intensite: 1.1 },
    ponctuelles: [],
  },
  // Nuit bleutée : lune froide et faible ; deux LED d'ambiance chaudes et tamisées sous le débord du toit.
  nuit: {
    libelle: "NUIT",
    fond: "#141C3A",
    brouillard: { couleur: "#141C3A", pres: 18, loin: 30 },
    directionnelle: { couleur: "#9FB4FF", intensite: 0.6, position: [-4, 7, 3] },
    ambiante: { couleur: "#3A4785", intensite: 0.9 },
    ponctuelles: [
      { couleur: "#FFB060", intensite: 1.2, distance: 3, position: [-0.55, 2.0, 0.4] },
      { couleur: "#FFB060", intensite: 1.2, distance: 3, position: [0.55, 2.0, 0.4] },
    ],
  },
};

// Paliers du dégradé toon (MeshToonMaterial.gradientMap), sur 0–255. three lit ce dégradé en
// (n·l) × 0,5 + 0,5 : la première moitié correspond aux faces DE DOS par rapport à la lampe. Elle vaut 0, sinon
// la lumière « traverse » les objets (constaté en C04 : LED de nuit visibles sur le dessus du toit).
// Résultat : 4 paliers = non éclairé (ambiante seule) + 3 niveaux éclairés.
export const PALIERS_TOON = [0, 0, 0, 120, 200, 255];

// Contour par post-traitement (détection des bords sur la profondeur et les normales).
export const CONTOUR_POST = {
  couleur: "#141414",
  // Écart des échantillons, en pixels ENTIERS : la profondeur est lue au plus proche ; avec 1,5 px le laplacien
  // ne s'annulait plus sur un plan vu en rasant (pan arrière du toit tout noir, constaté en C04).
  epaisseurPx: 2,
  seuilProfondeur: 0.04, // m, laplacien de la profondeur (nul sur un plan, quelle que soit sa pente)
  // Sobel sur les normales (0 à ≈ 11). Un pli à 45° (un côté de chanfrein) donne ≈ 3 : au-dessus, seul le pli
  // complet (le chanfrein entier, couvert par l'écart de 2 px) trace un trait ; à 2,4 le bord du sol était doublé.
  seuilNormale: 3.4,
};
