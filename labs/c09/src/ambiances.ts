// Valeurs des trois ambiances de Kevin's Room pour des matériaux PBR (C09). Seul fichier à retoucher pour les
// régler. Point de départ : labs/c04/src/ambiances.ts (réglé pour un matériau toon) ; écarts notés « C04 → C09 ».
//
// Repère Three.js : Y vers le haut ; la caméra isométrique regarde depuis +X / +Y / +Z.
// Le mur va de x = −1 à +1 m, y = 0 à 2,5 m, z = ±0,075 m (face avant vers +Z, côté caméra).
// Intensités « physiques » de three r155+ : une directionnelle d'intensité π éclaire un albédo à 100 % sous
// incidence normale ; même échelle pour l'hémisphérique (éclairage indirect, le seul que l'AO cuite assombrit).

export type NomAmbiance = "jour" | "crepuscule" | "nuit";

export interface Ambiance {
  libelle: string;
  fond: string;
  brouillard: { couleur: string; pres: number; loin: number };
  directionnelle: { couleur: string; intensite: number; position: [number, number, number] };
  // C04 : AmbientLight uniforme. C09 : HemisphereLight (ciel / sol), plus juste en PBR : le dessous du débord
  // et les faces tournées vers le sol reçoivent la couleur du sol, pas celle du ciel.
  hemispherique: { ciel: string; sol: string; intensite: number };
  ponctuelles: { couleur: string; intensite: number; distance: number; position: [number, number, number] }[];
  exposition: number;
}

export const AMBIANCES: Record<NomAmbiance, Ambiance> = {
  // Lumineux : soleil haut, légèrement chaud ; ciel bleuté clair.
  jour: {
    libelle: "JOUR",
    fond: "#9FD3F0",
    brouillard: { couleur: "#9FD3F0", pres: 20, loin: 34 },
    directionnelle: { couleur: "#FFF4E0", intensite: 2.4, position: [4, 9, 6] }, // C04 → C09 : inchangé
    hemispherique: { ciel: "#E3EEFF", sol: "#C9B48A", intensite: 1.5 }, // C04 : ambiante #E3EEFF 1,5
    ponctuelles: [],
    exposition: 1.0,
  },
  // Coucher de soleil : soleil bas et orangé, venant de la gauche ; ciel mauve.
  crepuscule: {
    libelle: "CRÉPUSCULE",
    fond: "#E9926B",
    brouillard: { couleur: "#E9926B", pres: 18, loin: 32 },
    directionnelle: { couleur: "#FF9A50", intensite: 2.6, position: [-3, 2.2, 7] }, // C04 → C09 : inchangé
    hemispherique: { ciel: "#9B7AB5", sol: "#5A3B3A", intensite: 1.1 }, // C04 : ambiante #9B7AB5 1,1
    ponctuelles: [],
    exposition: 1.0,
  },
  // Nuit bleutée : lune froide et faible ; deux LED d'ambiance chaudes et tamisées sous le débord du toit.
  nuit: {
    libelle: "NUIT",
    fond: "#141C3A",
    brouillard: { couleur: "#141C3A", pres: 18, loin: 30 },
    directionnelle: { couleur: "#9FB4FF", intensite: 0.6, position: [-4, 7, 3] }, // C04 → C09 : inchangé
    hemispherique: { ciel: "#4A3F85", sol: "#1A1C2A", intensite: 0.9 }, // C04 : ambiante #3A4785 0,9 ; C09 : ciel tiré vers le violet (le toit virait au bleu marine)
    ponctuelles: [
      { couleur: "#FFB060", intensite: 1.2, distance: 3, position: [-0.55, 2.0, 0.4] },
      { couleur: "#FFB060", intensite: 1.2, distance: 3, position: [0.55, 2.0, 0.4] },
    ],
    exposition: 1.0,
  },
};
