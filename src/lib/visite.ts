import { FACTEUR_MARCHE, mangaVisible, tempsDansClip } from "./clips";
import { type ExtrasPersonnage, lireExtras, type Point } from "./extras";
import { angleEntre, capVers, chemin, Courbe, ecart, type Graphe, type Sol } from "./parcours";
import type { Cible } from "./vues";

// Machine à états du personnage. Pure : ni three, ni horloge, ni rendu. `avancer(état, zone, secondes, monde)` rend
// l'état suivant. Aucune suite de gestes n'est gardée en mémoire : à chaque fin de geste, `prochain` choisit le suivant
// d'après la pose, la place et la zone voulue. Le dernier choix gagne donc toujours, à n'importe quel moment.

/**
 * Point de passage où il s'arrête pour chaque zone sans geste. La zone manga suit les extras de ses clips. Il regarde où
 * disent les extras du point ; à défaut, vers la zone.
 */
export const POINT_PAR_ZONE: Record<Exclude<Cible, "manga">, string> = {
  jeux_video: "tele",
  musique: "sud_fauteuil",
  projets: "bureau",
  diplomes: "diplomes",
  competences: "competences",
};
export const ZONE_MANGA: Cible = "manga";
const DEPART = "apparition";
/** Point d'approche du fauteuil, ajouté au graphe : il vient de `personnage.glb`. */
const APPROCHE = "approche";

/** Ce que la machine lit dans les deux GLB, une fois pour toutes. */
export interface Monde {
  graphe: Graphe;
  sol: number;
  clips: ExtrasPersonnage["animations"];
  /** Regard à l'apparition : vers la caméra. */
  capDepart: number;
  /** Zone → point d'arrêt et regard. Pour la zone manga : devant la bibliothèque. */
  arrets: Readonly<Record<string, { point: string; cap: number }>>;
  /** Devant le fauteuil ; `null` dans une pièce sans zone manga. */
  approche: { cap: number; sens: 1 | -1; arret: number } | null;
  /** Sièges à éviter du bras en faisant demi-tour. Vide au salon : ses trajets passent loin d'eux, ou s'y assoient. */
  sieges: readonly Sol[];
  fondu: number;
  /** Moitié du cycle de marche : seuls instants, avec 0, où la marche peut s'arrêter pour un fondu. */
  demiCycle: number;
  /** Mètres par demi-cycle, et mètres par seconde à l'allure de Kévin. */
  demiPas: number;
  vitesse: number;
}

interface NoeudLu {
  name: string;
  userData: Record<string, unknown>;
  position: Point;
}

/** `points` : nœuds `wp` de la pièce ; `zones` : cible et milieu de chaque zone de clic. */
export function lireMonde(
  points: readonly NoeudLu[],
  zones: readonly { cible: string; milieu: Point }[],
  personnage: ExtrasPersonnage,
  capDepart: number,
): Monde {
  const radians = (degres: number) => (degres * Math.PI) / 180;
  const auSol = ([x, , z]: Point): Sol => [x, z];
  const noms = new Map<string, string>();
  const regards = new Map<string, unknown>();
  const graphe: Record<string, { place: Sol; voisins: string[] }> = {};
  const sieges: Sol[] = [];
  for (const n of points) {
    const { wp, voisins } = lireExtras<{ wp: string; voisins: string[] }>(n, ["wp", "voisins"]);
    noms.set(n.name, wp);
    regards.set(wp, n.userData.rotation_y_deg);
    graphe[wp] = { place: auSol(n.position), voisins: [...voisins] };
    const { assise } = n.userData as { assise?: { point: Point } };
    if (assise) sieges.push(auSol(assise.point));
  }
  const pointDe = (noeud: string | undefined) => {
    const nom = noms.get(noeud ?? "");
    if (nom === undefined) throw new Error(`Point de passage absent de la pièce : ${noeud}`);
    return nom;
  };
  const { approche_fauteuil: approche, animations: clips, marche_tenue_s: tenues } = personnage;
  const avecManga = zones.some(({ cible }) => cible === ZONE_MANGA);
  if (avecManga) {
    const depuis = pointDe(approche.depuis);
    graphe[depuis]!.voisins.push(APPROCHE);
    graphe[APPROCHE] = { place: auSol(approche.position), voisins: [depuis] };
  }

  const { duree_s, vitesse_m_s } = clips.marche!;
  const demiCycle = duree_s / 2;
  if (vitesse_m_s === undefined || tenues.join() !== [0, demiCycle].join())
    throw new Error(`Marche : instants d'arrêt imprévus (${tenues.join(", ")})`);

  const arrets = Object.fromEntries(
    zones.map(({ cible, milieu }) => {
      const manga = cible === ZONE_MANGA;
      const point = manga
        ? pointDe(clips.prendre_manga?.lieu)
        : POINT_PAR_ZONE[cible as keyof typeof POINT_PAR_ZONE];
      if (!graphe[point]) throw new Error(`Aucun point de passage pour la zone ${cible}`);
      const regard = regards.get(point);
      if (typeof regard === "number") return [cible, { point, cap: radians(regard) }];
      if (manga) throw new Error(`Regard absent sur ${point}`);
      return [cible, { point, cap: capVers(graphe[point].place, auSol(milieu)) }];
    }),
  );
  return {
    graphe,
    sol: approche.position[1],
    clips,
    capDepart,
    arrets,
    approche: avecManga
      ? {
          cap: radians(approche.rotation_y_deg),
          sens: approche.demi_tour === "gauche" ? 1 : -1,
          arret: approche.arret_marche_s,
        }
      : null,
    sieges: avecManga ? [] : sieges,
    fondu: personnage.fondu_marche_s,
    demiCycle,
    demiPas: vitesse_m_s * demiCycle,
    vitesse: vitesse_m_s * FACTEUR_MARCHE,
  };
}

type Tour = Extract<Geste, { type: "tour" }>;
type Marche = Extract<Geste, { type: "marche" }>;

/** Une image d'un clip. */
interface Image {
  clip: string;
  temps: number;
}

type Geste =
  | { type: "boucle" }
  /** Clip joué une fois ; il finit sur la pose `suite`. */
  | { type: "jouer"; suite: Image }
  /** Les deux images sont à l'arrêt, le personnage aussi. */
  | { type: "fondu"; vers: Image; ecoule: number }
  /**
   * `pas` : demi-cycles de marche faits en tournant ; 0 : pose tenue. `avance` : premiers mètres faits en tournant,
   * au départ d'une marche.
   */
  | {
      type: "tour";
      de: number;
      angle: number;
      pas: number;
      depuis: number;
      avance: { courbe: Courbe; metres: number } | null;
      ecoule: number;
      duree: number;
    }
  /** `cadence` : demi-cycles par mètre, ajustée pour finir pile sur un instant d'arrêt. */
  | { type: "marche"; courbe: Courbe; vers: string; s: number; demis: number; cadence: number };

export interface Etat {
  geste: Geste;
  image: Image;
  place: Sol;
  cap: number;
  /** Points de passage que l'on peut rejoindre tout droit. */
  proches: readonly string[];
  /** Dernière zone demandée ; `null` : aucune. */
  zone: string | null;
}

/** Ce qu'il faut afficher. Les poids font 1. */
export interface Pose {
  position: Point;
  rotationY: number;
  images: (Image & { poids: number })[];
  /** Nœuds de manga visibles. */
  mangas: string[];
}

const BOUCLE: Geste = { type: "boucle" };
const PRECISION = 1e-9;
/** En dessous, le changement de regard ne se voit pas : pas de pas sur place. */
const ANGLE_MIN = 0.01;
/** Au-delà de cet angle, deux pas sur place au lieu d'un. */
const ANGLE_UN_PAS = (100 * Math.PI) / 180;
/** Au-delà, les deux sens se valent à l'œil. */
const DEMI_TOUR = (170 * Math.PI) / 180;
/** Du corps au milieu d'un siège, en mètres : plus loin, le bras ne l'atteint pas. */
const PRES_DU_SIEGE = 1;

/** Un coin pris trop court, après un changement de route, ne fait pas tourner plus vite. En radians par seconde. */
const ROTATION_MAX = 6;

const debutDe = (clip: string): Image => ({ clip, temps: 0 });

export function etatInitial(monde: Monde): Etat {
  return {
    geste: BOUCLE,
    image: debutDe("attente"),
    place: monde.graphe[DEPART]!.place,
    cap: monde.capDepart,
    proches: [DEPART],
    zone: null,
  };
}

const mangasDe = ({ clip, temps }: Image, { clips }: Monde) => {
  const { duree_s, manga = {} } = clips[clip]!;
  return Object.keys(manga).filter((nom) => mangaVisible(manga[nom], temps, duree_s));
};
const auPoint = ({ place }: Etat, point: string, { graphe }: Monde) =>
  ecart(place, graphe[point]!.place) < 1e-6;

const fondre = (clip: string, temps = 0): Geste => ({ type: "fondu", vers: { clip, temps }, ecoule: 0 });

function tourner(etat: Etat, cap: number, monde: Monde, sens?: 1 | -1): Tour {
  let angle = angleEntre(etat.cap, cap);
  if (sens !== undefined && Math.sign(angle) !== sens) angle += sens * 2 * Math.PI;
  const demis = Math.abs(angle) > ANGLE_UN_PAS ? 2 : 1;
  return {
    type: "tour",
    de: etat.cap,
    angle,
    pas: monde.clips[etat.image.clip]!.vitesse_m_s === undefined ? 0 : demis,
    depuis: etat.image.temps,
    avance: null,
    ecoule: 0,
    duree: (demis * monde.demiCycle) / FACTEUR_MARCHE,
  };
}

const tourne = (etat: Etat, cap: number) => Math.abs(angleEntre(etat.cap, cap)) > ANGLE_MIN;

/** Demi-tour près d'un siège : par le côté qui lui tourne le dos, sinon un bras le touche. Ailleurs, au plus court. */
function sensDemiTour({ place, cap }: Etat, vers: number, { sieges }: Monde): 1 | -1 | undefined {
  if (Math.abs(angleEntre(cap, vers)) < DEMI_TOUR) return undefined;
  const siege = sieges.find((s) => ecart(place, s) < PRES_DU_SIEGE);
  if (!siege) return undefined;
  return angleEntre(capVers(place, siege), cap) < 0 ? -1 : 1;
}

/** Marche jusqu'à `vers`, depuis l'instant `demis` du cycle. */
function marcher(etat: Etat, vers: string, demis: number, monde: Monde): Marche {
  const { noms } = chemin(monde.graphe, etat.place, etat.proches, vers);
  const courbe = new Courbe(monde.graphe, etat.place, etat.proches, noms);
  const voulu = demis + courbe.longueur / monde.demiPas;
  let fin = Math.max(Math.round(voulu), Math.ceil(demis + PRECISION));
  // Au fauteuil, un seul instant convient : à l'autre, un bras ou un pied le touche.
  if (vers === APPROCHE && fin % 2 !== Math.round(monde.approche!.arret / monde.demiCycle))
    fin += voulu > fin || fin - 1 <= demis ? 1 : -1;
  return { type: "marche", courbe, vers, s: 0, demis, cadence: (fin - demis) / courbe.longueur };
}

/** Premier geste du départ vers `vers`, la marche tenue à `temps`. `ecartCadence` : ce que la cadence s'écarte du clip. */
function depart(
  etat: Etat,
  vers: string,
  temps: number,
  monde: Monde,
): { geste: Geste; ecartCadence: number } {
  const demis = Math.round(temps / monde.demiCycle) % 2;
  const jauger = (m: Marche) => ({ geste: m, ecartCadence: Math.abs(m.cadence * monde.demiPas - 1) });
  const marche = marcher(etat, vers, demis, monde);
  const { courbe } = marche;
  const { cap } = courbe.a(0);
  if (!tourne(etat, cap)) return jauger(marche);
  // Il se tourne en faisant ses premiers pas : pivoter sur place devant la bibliothèque y enfoncerait un bras.
  const tour = tourner(etat, cap, monde, sensDemiTour(etat, cap, monde));
  const metres = Math.min(monde.vitesse * tour.duree, courbe.finDroite / 2);
  const { place, proches } = courbe.a(metres);
  const suite = marcher({ ...etat, place, proches }, vers, (demis + tour.pas) % 2, monde);
  return { ...jauger(suite), geste: { ...tour, avance: { courbe, metres } } };
}

/** Se met en marche vers `vers` : fondu vers la marche, tenue à l'instant qui respecte le mieux sa cadence, puis départ. */
function partir(etat: Etat, clip: "marche" | "marche_manga", vers: string, monde: Monde): Geste {
  if (etat.image.clip === clip) return depart(etat, vers, etat.image.temps, monde).geste;
  const [debut, milieu] = [0, monde.demiCycle].map(
    (temps) => depart({ ...etat, image: { clip, temps } }, vers, temps, monde).ecartCadence,
  ) as [number, number];
  return fondre(clip, milieu < debut ? monde.demiCycle : 0);
}

/** Geste qui suit, d'après la pose, la place et la zone voulue. */
function prochain(etat: Etat, monde: Monde): Geste {
  const { image, zone } = etat;
  const lire = zone === ZONE_MANGA;
  if (image.clip === "lire") return lire ? BOUCLE : fondre("se_lever");
  if (image.clip === "se_lever") return lire ? fondre("lire") : { type: "jouer", suite: debutDe("attente") };

  if (mangasDe(image, monde).length > 0) {
    if (auPoint(etat, APPROCHE, monde)) {
      // Le demi-tour va toujours au bout : à mi-chemin, un bras est au-dessus du fauteuil.
      if (image.clip !== "asseoir") return fondre("asseoir");
      const { cap, sens } = monde.approche!;
      if (tourne(etat, cap)) return tourner(etat, cap, monde, sens);
      if (lire) return { type: "jouer", suite: debutDe("lire") };
    }
    if (lire) return partir(etat, "marche_manga", APPROCHE, monde);
    // Le tome disparaît, puis le bras redescend, comme à la fin de `se_lever`. Les jambes ne bougent pas.
    return fondre("marche", image.clip === "marche_manga" ? image.temps : 0);
  }

  const arret = zone === null ? undefined : monde.arrets[zone];
  if (!arret) return image.clip === "attente" ? BOUCLE : fondre("attente");
  if (!auPoint(etat, arret.point, monde)) return partir(etat, "marche", arret.point, monde);
  // Devant la bibliothèque, il se tourne bras le long du corps : ceux de la marche la toucheraient.
  if (lire && image.clip !== "prendre_manga") return fondre("prendre_manga");
  if (tourne(etat, arret.cap))
    return lire || image.clip === "marche" ? tourner(etat, arret.cap, monde) : fondre("marche");
  if (!lire) return image.clip === "attente" ? BOUCLE : fondre("attente");
  return { type: "jouer", suite: { ...image, temps: monde.clips.prendre_manga!.duree_s } };
}

/** Jusqu'où marcher, et s'il faut s'y arrêter : la zone voulue a pu changer en route. */
function marcheJusqua(etat: Etat, monde: Monde): { limite: number; geste?: Geste } {
  const marche = etat.geste as Marche;
  const { courbe, s, demis, cadence, vers } = marche;
  const arret = etat.zone === null ? undefined : monde.arrets[etat.zone]?.point;
  const voulu = etat.image.clip === "marche_manga" ? (etat.zone === ZONE_MANGA ? APPROCHE : null) : arret;
  if (voulu === vers || voulu === undefined) return { limite: courbe.longueur };
  if (voulu !== null) {
    // Un virage se finit toujours : on ne change de route que sur une ligne droite.
    const fin = courbe.finVirage(s);
    if (fin > s + PRECISION) return { limite: fin };
    const suite = marcher(etat, voulu, (demis + s * cadence) % 2, monde);
    // Devant lui : il change de route sans s'arrêter.
    if (!tourne(etat, suite.courbe.a(0).cap)) return { limite: s, geste: suite };
  }
  // Sinon, il s'arrête au premier instant où ses deux pieds sont au sol.
  return { limite: Math.min((Math.ceil(demis + s * cadence - 1e-6) - demis) / cadence, courbe.longueur) };
}

/** Fait un bout du geste en cours : au plus `delta` secondes. Rend le temps qui reste. */
function faire(etat: Etat, delta: number, monde: Monde): [Etat, number] {
  const { geste, image } = etat;
  const { duree_s } = monde.clips[image.clip]!;
  switch (geste.type) {
    case "boucle":
      return [{ ...etat, image: { ...image, temps: tempsDansClip(image.temps + delta, duree_s) } }, 0];
    case "jouer": {
      const reste = duree_s - image.temps;
      if (delta < reste) return [{ ...etat, image: { ...image, temps: image.temps + delta } }, 0];
      return [{ ...etat, image: geste.suite, geste: BOUCLE }, delta - reste];
    }
    case "fondu": {
      const ecoule = geste.ecoule + delta;
      if (ecoule < monde.fondu) return [{ ...etat, geste: { ...geste, ecoule } }, 0];
      return [{ ...etat, image: geste.vers, geste: BOUCLE }, ecoule - monde.fondu];
    }
    case "tour": {
      const { de, angle, pas, depuis, avance, duree } = geste;
      const ecoule = Math.min(geste.ecoule + delta, duree);
      const u = ecoule / duree;
      const temps = (depuis + u * pas * monde.demiCycle) % (2 * monde.demiCycle);
      const { place, proches } = avance ? avance.courbe.a(avance.metres * u) : etat;
      const cap = de + angle * u * u * (3 - 2 * u);
      const suivant = { ...etat, place, proches, cap, image: { ...image, temps } };
      if (ecoule < duree) return [{ ...suivant, geste: { ...geste, ecoule } }, 0];
      // Pose d'arrêt exacte : les fondus partent de là.
      const fin = ((Math.round(depuis / monde.demiCycle) + pas) % 2) * monde.demiCycle;
      return [
        { ...suivant, geste: BOUCLE, image: { ...image, temps: pas ? fin : depuis } },
        delta - (duree - geste.ecoule),
      ];
    }
    case "marche": {
      const { limite, geste: detour } = marcheJusqua(etat, monde);
      if (detour) return [{ ...etat, geste: detour }, delta];
      const { courbe, demis, cadence, vers } = geste;
      const s = Math.min(geste.s + delta * monde.vitesse, limite);
      const { place, cap: voulu, proches } = courbe.a(s);
      const tourMax = (ROTATION_MAX * (s - geste.s)) / monde.vitesse;
      const cap = etat.cap + Math.max(-tourMax, Math.min(tourMax, angleEntre(etat.cap, voulu)));
      const cycle = demis + s * cadence;
      const suivant: Etat = {
        ...etat,
        geste: { ...geste, s },
        image: { ...image, temps: (cycle % 2) * monde.demiCycle },
        place,
        cap,
        proches,
      };
      const reste = Math.max(0, delta - (s - geste.s) / monde.vitesse);
      if (s < limite - PRECISION) return [suivant, 0];
      const pose = Math.abs(cycle - Math.round(cycle)) < 1e-5;
      // Fin d'un virage, pas d'un pas : il continue, et la route se décide au tour suivant.
      if (!pose) return [suivant, reste];
      const tenue = { ...image, temps: (Math.round(cycle) % 2) * monde.demiCycle };
      if (s < courbe.longueur - PRECISION) return [{ ...suivant, geste: BOUCLE, image: tenue }, reste];
      const arrivee = { place: monde.graphe[vers]!.place, proches: [vers] };
      return [{ ...suivant, ...arrivee, geste: BOUCLE, image: tenue }, reste];
    }
  }
}

/** État après `delta` secondes, la zone voulue étant `zone`. `null` garde la dernière : il continue ce qu'il fait. */
export function avancer(etat: Etat, zone: string | null, delta: number, monde: Monde): Etat {
  let courant: Etat = zone === null || zone === etat.zone ? etat : { ...etat, zone };
  let reste = delta;
  for (;;) {
    // Une boucle est une pause : c'est là que se choisit le geste suivant.
    if (courant.geste.type === "boucle") courant = { ...courant, geste: prochain(courant, monde) };
    if (reste <= 0) return courant;
    [courant, reste] = faire(courant, reste, monde);
  }
}

/**
 * En pause : il finit d'aller où le visiteur l'envoie, puis se fige. Ses boucles d'attente et de lecture ne tournent plus.
 */
export function avancerEnPause(etat: Etat, zone: string | null, delta: number, monde: Monde): Etat {
  const demande = avancer(etat, zone, 0, monde);
  return estArrive(demande, monde) ? demande : avancer(demande, zone, delta, monde);
}

/** Il est où il doit être, et fait ce qu'il doit y faire. */
export function estArrive(etat: Etat, monde: Monde): boolean {
  return etat.geste.type === "boucle" && prochain(etat, monde).type === "boucle";
}

/** Le tome en main, de la bibliothèque à la lecture. */
const CLIPS_SUIVIS = ["marche_manga", "asseoir", "lire"];

/**
 * Où en est-il de son point de lecture, au sol : ce que la caméra ajoute au cadre du fauteuil pour le suivre. `null`
 * tant qu'il n'a pas pris le tome, ou pour une autre zone.
 */
export function ecartLecture(etat: Etat, { graphe }: Monde): Sol | null {
  const { geste, image, place, zone } = etat;
  const { clip } = geste.type === "fondu" ? geste.vers : image;
  if (zone !== ZONE_MANGA || !CLIPS_SUIVIS.includes(clip)) return null;
  const [x, z] = graphe[APPROCHE]!.place;
  return [place[0] - x, place[1] - z];
}

/** Mouvement réduit : la place et la pose finales, tout de suite. */
export function poserEn(etat: Etat, zone: string | null, monde: Monde): Etat {
  const voulue = zone ?? etat.zone;
  const vise = { ...etat, zone: voulue };
  if (estArrive(vise, monde)) return vise;
  const arret = voulue === null ? undefined : monde.arrets[voulue];
  if (!arret) return etatInitial(monde);
  const manga = voulue === ZONE_MANGA;
  const point = manga ? APPROCHE : arret.point;
  return {
    geste: BOUCLE,
    image: debutDe(manga ? "lire" : "attente"),
    place: monde.graphe[point]!.place,
    cap: manga ? monde.approche!.cap : arret.cap,
    proches: [point],
    zone: voulue,
  };
}

export function poseDe(etat: Etat, monde: Monde): Pose {
  const { geste, image, place, cap } = etat;
  const enFondu = geste.type === "fondu" ? geste : undefined;
  const part = enFondu ? enFondu.ecoule / monde.fondu : 0;
  return {
    position: [place[0], monde.sol, place[1]],
    rotationY: cap,
    images: enFondu
      ? [
          { ...image, poids: 1 - part },
          { ...enFondu.vers, poids: part },
        ]
      : [{ ...image, poids: 1 }],
    mangas: mangasDe(enFondu?.vers ?? image, monde),
  };
}
