import type { Point } from "./extras";

/** Format pour lequel `ortho_hauteur` est calculé dans les GLB (CONVENTIONS §12). */
const FORMAT_REFERENCE = 16 / 9;

/** Part de l'écran laissée libre de chaque côté d'une zone, pour garder un peu de décor autour. */
export const MARGE_ZONE = 0.15;
/** La même, sur un petit écran, autour de tout le salon. */
export const MARGE_SERREE = 0.03;

/** Téléphone couché : hauteur maximale, en pixels. Même borne que la variante `couche` de `globals.css`. */
const HAUTEUR_COUCHE = 500;

export interface Boite {
  min: Point;
  max: Point;
}

/** Ce que montre la caméra : le point au centre de l'écran et la hauteur visible, en mètres. */
export interface Cadre {
  centre: Point;
  hauteur: number;
}

export interface Ecran {
  largeur: number;
  hauteur: number;
  /** Bande occupée par la barre de navigation, en bas de l'écran. Mêmes unités. */
  barre: number;
  /** Bandes prises par le panneau ouvert, à droite et en bas (barre comprise). Mêmes unités. */
  panneau?: Reserve;
}

export interface Reserve {
  droite: number;
  bas: number;
}

/**
 * Hauteur visible, en mètres, de la caméra orthographique. Sur un écran plus étroit que le 16:9, elle grandit
 * pour garder toute la largeur ; sur un écran plus large, elle ne change pas.
 */
export function hauteurVisible(orthoHauteur: number, largeurEcran: number, hauteurEcran: number): number {
  const format = largeurEcran / hauteurEcran;
  return orthoHauteur * Math.max(1, FORMAT_REFERENCE / format);
}

/** Téléphone, debout ou couché, et tablette debout : la vue d'ensemble se serre sur le salon. */
export const estPetit = (largeur: number, hauteur: number) => largeur < hauteur || hauteur <= HAUTEUR_COUCHE;

/** Axes de l'écran dans la scène, vus depuis la direction `vers`. */
function axes([x, y, z]: Point) {
  const horizontal = Math.hypot(x, z);
  return {
    droite: [z / horizontal, 0, -x / horizontal],
    haut: [(-x * y) / horizontal, horizontal, (-z * y) / horizontal],
  };
}

const milieuDe = ({ min, max }: Boite): Point => [
  (min[0] + max[0]) / 2,
  (min[1] + max[1]) / 2,
  (min[2] + max[2]) / 2,
];

/** Étendue de la boîte à l'écran, le long d'un axe de la caméra. */
const etendue = ({ min, max }: Boite, axe: number[]) =>
  axe.reduce((somme, a, i) => somme + (max[i]! - min[i]!) * Math.abs(a), 0);

/**
 * Cadre serré, pour un petit écran : la boîte entière dans la place que laisse la barre, sous les boutons du haut si
 * l'écran est debout (couché, ils sont à côté). `pied` : point du sol à garder aussi à l'image, sous la boîte ; il ne
 * décale pas la boîte vers le côté. `marge` : part de la largeur laissée libre de chaque côté.
 */
export function cadrerSerre(boite: Boite, vers: Point, ecran: Ecran, marge: number, pied?: Point): Cadre {
  const { droite, haut } = axes(vers);
  const milieu = milieuDe(boite);
  const dessus = etendue(boite, haut) / 2;
  const sousPied = pied ? haut.reduce((s, h, i) => s + h * (pied[i]! - milieu[i]!), 0) : 0;
  const dessous = Math.min(-dessus, sousPied);
  const debout = ecran.largeur < ecran.hauteur;
  const libre = Math.max(ecran.hauteur - (debout ? 2 : 1) * ecran.barre, ecran.hauteur / 3);
  const metresParPixel = Math.max(
    (dessus - dessous) / (libre * (1 - 2 * MARGE_SERREE)),
    etendue(boite, droite) / (ecran.largeur * (1 - 2 * marge)),
  );
  // Le milieu de ce qu'on montre va au milieu de la place libre.
  const versBas = debout ? 0 : ((ecran.hauteur - libre) / 2) * metresParPixel;
  const monter = (dessus + dessous) / 2 - versBas;
  const viser = (i: 0 | 1 | 2) => milieu[i] + monter * haut[i]!;
  return { centre: [viser(0), viser(1), viser(2)], hauteur: metresParPixel * ecran.hauteur };
}

/** Milieu et étendue, à l'écran, de deux boîtes prises ensemble : au plus juste, sans le vide entre elles. */
function reunir(a: Boite, b: Boite, droite: number[], haut: number[]) {
  const milieu = milieuDe(a);
  const versB = milieuDe(b).map((v, i) => v - milieu[i]!);
  const [enLargeur, enHauteur] = [droite, haut].map((axe) => {
    const ecart = axe.reduce((s, v, i) => s + v * versB[i]!, 0);
    const [demiA, demiB] = [etendue(a, axe) / 2, etendue(b, axe) / 2];
    const [debut, fin] = [Math.min(-demiA, ecart - demiB), Math.max(demiA, ecart + demiB)];
    return { taille: fin - debut, decalage: (debut + fin) / 2 };
  }) as [{ taille: number; decalage: number }, { taille: number; decalage: number }];
  const viser = (i: 0 | 1 | 2) => milieu[i] + enLargeur.decalage * droite[i]! + enHauteur.decalage * haut[i]!;
  return {
    milieu: [viser(0), viser(1), viser(2)] as Point,
    largeur: enLargeur.taille,
    hauteur: enHauteur.taille,
  };
}

/**
 * Cadre centré sur une boîte, vue depuis la direction `vers` (unitaire, de la cible vers la caméra). La boîte
 * reste au milieu de l'écran : la bande de la barre est donc réservée en bas et, par symétrie, en haut. Avec un
 * panneau, elle est au milieu de la place qu'il laisse au-dessus de la barre. `aussi` : deuxième boîte à montrer en
 * entier ; le cadre est alors centré sur les deux.
 */
export function cadrerBoite(boite: Boite, vers: Point, ecran: Ecran, aussi?: Boite): Cadre {
  const { droite, haut } = axes(vers);
  const part = 1 - 2 * MARGE_ZONE;
  // Écran presque aussi bas que la barre : on garde au moins un tiers de la hauteur pour la zone.
  const { panneau } = ecran;
  const pris = panneau ? Math.max(panneau.bas, ecran.barre) : 2 * ecran.barre;
  const hauteurUtile = Math.max(ecran.hauteur - pris, ecran.hauteur / 3);
  const largeurUtile = ecran.largeur - (panneau?.droite ?? 0);
  const { milieu, largeur, hauteur } = aussi
    ? reunir(boite, aussi, droite, haut)
    : { milieu: milieuDe(boite), largeur: etendue(boite, droite), hauteur: etendue(boite, haut) };
  const metresParPixel = Math.max(hauteur / hauteurUtile, largeur / largeurUtile) / part;
  // La caméra vise à côté de la boîte : celle-ci passe du milieu de l'écran à celui de la place libre.
  const versDroite = ((panneau?.droite ?? 0) / 2) * metresParPixel;
  const versBas = panneau ? ((ecran.hauteur - hauteurUtile) / 2) * metresParPixel : 0;
  const viser = (i: 0 | 1 | 2) => milieu[i] + versDroite * droite[i]! - versBas * haut[i]!;
  return {
    centre: panneau ? [viser(0), viser(1), viser(2)] : milieu,
    hauteur: metresParPixel * ecran.hauteur,
  };
}
