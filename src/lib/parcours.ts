// Trajets du personnage : graphe des points de passage du salon, et courbe suivie au sol. Sans three.

/** Point du sol : [x, z], en mètres. */
export type Sol = readonly [number, number];

/** Points de passage du salon et leurs voisins (extra `voisins`) : le trajet droit entre deux voisins est libre. */
export type Graphe = Readonly<Record<string, { place: Sol; voisins: readonly string[] }>>;

/** Rayon des virages, en mètres : le personnage tourne en marchant, au lieu de pivoter à chaque point. */
export const RAYON_VIRAGE = 0.35;

export const ecart = (a: Sol, b: Sol) => Math.hypot(b[0] - a[0], b[1] - a[1]);

/** Rotation autour de +y qui tourne le regard (+z) de a vers b. */
export const capVers = (a: Sol, b: Sol) => Math.atan2(b[0] - a[0], b[1] - a[1]);

/** Angle le plus court pour passer d'un cap à l'autre, de −π à π. Positif : par la gauche. */
export function angleEntre(de: number, vers: number): number {
  const tour = 2 * Math.PI;
  const angle = (((vers - de) % tour) + tour) % tour;
  return angle > Math.PI ? angle - tour : angle;
}

/** Plus court chemin de `place` à `vers`, en passant d'abord par un des points `proches`. Rend les points et la longueur. */
export function chemin(graphe: Graphe, place: Sol, proches: readonly string[], vers: string) {
  const reste = new Map<string, { longueur: number; noms: string[] }>();
  for (const nom of proches) reste.set(nom, { longueur: ecart(place, graphe[nom]!.place), noms: [nom] });
  const vus = new Set<string>();
  for (;;) {
    const [nom, court] =
      [...reste].filter(([n]) => !vus.has(n)).sort((a, b) => a[1].longueur - b[1].longueur)[0] ?? [];
    if (nom === undefined || court === undefined) throw new Error(`Aucun trajet jusqu'à ${vers}`);
    if (nom === vers) return court;
    vus.add(nom);
    for (const voisin of graphe[nom]!.voisins) {
      const longueur = court.longueur + ecart(graphe[nom]!.place, graphe[voisin]!.place);
      if (longueur < (reste.get(voisin)?.longueur ?? Infinity))
        reste.set(voisin, { longueur, noms: [...court.noms, voisin] });
    }
  }
}

interface Morceau {
  debut: number;
  longueur: number;
  de: Sol;
  cap: number;
  /** Courbure signée, en radians par mètre ; 0 : tout droit. */
  courbure: number;
  /** Points de passage que l'on peut rejoindre tout droit depuis ce morceau. */
  proches: readonly string[];
}

/** Ligne brisée aux coins arrondis. Un virage reste à l'intérieur du coin, donc près des trajets libres du graphe. */
export class Courbe {
  readonly longueur: number;
  private readonly morceaux: Morceau[] = [];

  /** `noms` : points de passage à suivre depuis `depart` ; `proches` : ceux d'où l'on vient. */
  constructor(graphe: Graphe, depart: Sol, proches: readonly string[], noms: readonly string[]) {
    const points = [{ place: depart, noms: proches }];
    for (const nom of noms) {
      const { place } = graphe[nom]!;
      if (ecart(points.at(-1)!.place, place) > 1e-6) points.push({ place, noms: [nom] });
    }
    let longueur = 0;
    let de = depart;
    const ajouter = (m: Omit<Morceau, "debut">) => {
      if (m.longueur > 1e-9) this.morceaux.push({ ...m, debut: longueur });
      longueur += m.longueur;
    };
    for (let i = 1; i < points.length; i++) {
      const [a, b, c] = [points[i - 1]!, points[i]!, points[i + 1]];
      const cap = capVers(a.place, b.place);
      const angle = c ? angleEntre(cap, capVers(b.place, c.place)) : 0;
      const tangente = Math.tan(Math.abs(angle) / 2);
      // Un virage ne prend jamais plus de la moitié d'un segment : le suivant garde la sienne.
      const libre = c ? Math.min(ecart(a.place, b.place), ecart(b.place, c.place)) / 2 : 0;
      const recul = Math.min(RAYON_VIRAGE * tangente, libre);
      const droit = ecart(de, b.place) - recul;
      ajouter({ longueur: droit, de, cap, courbure: 0, proches: [...a.noms, ...b.noms] });
      de = [de[0] + Math.sin(cap) * droit, de[1] + Math.cos(cap) * droit];
      if (c && recul > 1e-9) {
        const courbure = (Math.sign(angle) * tangente) / recul;
        const proches = [...a.noms, ...b.noms, ...c.noms];
        ajouter({ longueur: angle / courbure, de, cap, courbure, proches });
        const sortie = cap + angle;
        de = [b.place[0] + Math.sin(sortie) * recul, b.place[1] + Math.cos(sortie) * recul];
      }
    }
    this.longueur = longueur;
  }

  private morceau(s: number): Morceau {
    return this.morceaux.findLast((m) => m.debut <= s + 1e-9) ?? this.morceaux[0]!;
  }

  /** Place et regard après `s` mètres. */
  a(s: number): { place: Sol; cap: number; proches: readonly string[] } {
    const { debut, de, cap, courbure, proches } = this.morceau(s);
    const d = s - debut;
    if (courbure === 0)
      return { place: [de[0] + Math.sin(cap) * d, de[1] + Math.cos(cap) * d], cap, proches };
    const fin = cap + courbure * d;
    const place: Sol = [
      de[0] - (Math.cos(fin) - Math.cos(cap)) / courbure,
      de[1] + (Math.sin(fin) - Math.sin(cap)) / courbure,
    ];
    return { place, cap: fin, proches };
  }

  /** Longueur du premier segment droit. */
  get finDroite(): number {
    return this.morceaux[0]!.longueur;
  }

  /** Fin du virage en cours à `s`, ou `s` si le personnage va tout droit. */
  finVirage(s: number): number {
    const { debut, longueur, courbure } = this.morceau(s);
    return courbure === 0 ? s : debut + longueur;
  }
}
