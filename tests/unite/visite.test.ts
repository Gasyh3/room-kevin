import { beforeAll, describe, expect, it } from "vitest";
import { FACTEUR_MARCHE } from "@/lib/clips";
import type { ExtrasPersonnage } from "@/lib/extras";
import { angleEntre } from "@/lib/parcours";
import {
  avancer,
  avancerEnPause,
  ecartLecture,
  estArrive,
  type Etat,
  etatInitial,
  type Monde,
  type Pose,
  poseDe,
  poserEn,
} from "@/lib/visite";
import { mondeGlb } from "../outils/monde";
import { extrasPersonnage, lireGlb, noeudGlb } from "../outils/reference";

const ZONES = ["guitare", "jeux_video", "manga", "musique"];
const IMAGE = 1 / 60;
const FERME = "personnage__manga_ferme";
const OUVERT = "personnage__manga_ouvert";

let monde: Monde;
let extras: ExtrasPersonnage;
let approche: readonly number[];
let etagere: readonly number[];
beforeAll(async () => {
  const [salon, personnage] = await Promise.all([lireGlb("salon"), lireGlb("personnage")]);
  monde = mondeGlb(salon, personnage);
  extras = extrasPersonnage(personnage);
  approche = extras.approche_fauteuil.position;
  etagere = noeudGlb(salon, "salon__wp_bibliotheque").getTranslation();
});

interface Releve {
  t: number;
  etat: Etat;
  pose: Pose;
}

/** Joue la visite image par image ; `zoneA(t)` : zone voulue. S'arrête une fois arrivé après `fin`. */
function jouer(depart: Etat, zoneA: (t: number) => string | null, fin = 0, max = 90): Releve[] {
  const releves: Releve[] = [];
  let etat = depart;
  for (let t = 0; t < max; t += IMAGE) {
    etat = avancer(etat, zoneA(t), IMAGE, monde);
    releves.push({ t: t + IMAGE, etat, pose: poseDe(etat, monde) });
    if (t >= fin && etat.zone === zoneA(t) && estArrive(etat, monde)) break;
  }
  return releves;
}
const vers = (zone: string, de?: string) =>
  jouer(de ? avancer(etatInitial(monde), de, 90, monde) : etatInitial(monde), () => zone);

/** Suite des gestes, sans répétition : « fondu marche », « jouer asseoir »… */
const gestes = (releves: readonly Releve[]) =>
  releves
    .map(
      ({ etat: { geste, image } }) =>
        `${geste.type} ${geste.type === "fondu" ? geste.vers.clip : image.clip}`,
    )
    .filter((g, i, tous) => g !== tous[i - 1]);

const ecart = (a: readonly number[], b: readonly number[]) => Math.hypot(...a.map((x, i) => x - b[i]!));
const place = (zone: string) => {
  const { point } = monde.arrets[zone]!;
  const [x, z] = monde.graphe[point]!.place;
  return [x, 0, z];
};

/** Règles vraies à tout moment, quelle que soit la suite des clics. */
function verifierRegles(releves: readonly Releve[]) {
  const fautes: string[] = [];
  releves.forEach(({ etat: { geste }, pose, t }, i) => {
    const noter = (juste: boolean, faute: string) => juste || fautes.push(`${t.toFixed(2)} s : ${faute}`);
    noter(Math.abs(pose.images.reduce((s, { poids }) => s + poids, 0) - 1) < 1e-9, "poids");
    if (geste.type === "fondu")
      for (const { clip, temps } of pose.images)
        noter(
          !clip.startsWith("marche") || extras.marche_tenue_s.includes(temps),
          `fondu à ${temps} s du cycle`,
        );
    const avant = releves[i - 1];
    if (!avant) return;
    const pas = ecart(pose.position, avant.pose.position);
    noter(pas < monde.vitesse * IMAGE + 1e-6, `saut de ${pas} m`);
    const angle = Math.abs(angleEntre(avant.pose.rotationY, pose.rotationY));
    noter(angle < 0.17, `regard qui saute de ${angle} rad`);
    if (avant.etat.geste.type === geste.type && ["fondu", "jouer", "boucle"].includes(geste.type))
      noter(pas === 0, `racine déplacée pendant ${geste.type}`);
    for (const { clip } of pose.images)
      if (["asseoir", "lire", "se_lever"].includes(clip))
        noter(ecart(pose.position, approche) < 1e-9, `${clip} hors du point d'approche`);
  });
  expect(fautes).toEqual([]);
}

const PARTIR = ["fondu marche", "tour marche", "marche marche"];
const PRENDRE = ["fondu prendre_manga", "tour prendre_manga", "jouer prendre_manga"];
const LIRE = [
  "fondu marche_manga",
  "tour marche_manga",
  "marche marche_manga",
  "fondu asseoir",
  "tour asseoir",
  "jouer asseoir",
  "boucle lire",
];

describe("enchaînements", () => {
  it.each(["guitare", "jeux_video", "musique"])("%s : marche jusqu'au point proche, puis attente", (zone) => {
    const releves = vers(zone);
    expect(gestes(releves)).toEqual([...PARTIR, "tour marche", "fondu attente", "boucle attente"]);
    const { pose } = releves.at(-1)!;
    expect(ecart(pose.position, place(zone))).toBeLessThan(1e-9);
    expect(angleEntre(pose.rotationY, monde.arrets[zone]!.cap)).toBeCloseTo(0, 6);
    expect(pose.mangas).toEqual([]);
    verifierRegles(releves);
  });

  it("manga : bibliothèque, tome, fauteuil, assise, lecture", () => {
    const releves = vers("manga");
    expect(gestes(releves)).toEqual([...PARTIR, ...PRENDRE, ...LIRE]);
    for (const { etat, pose } of releves)
      if (etat.image.clip === "prendre_manga") expect(ecart(pose.position, etagere)).toBeLessThan(1e-9);
    const { pose } = releves.at(-1)!;
    expect(ecart(pose.position, approche)).toBeLessThan(1e-9);
    const regard = (extras.approche_fauteuil.rotation_y_deg * Math.PI) / 180;
    expect(angleEntre(pose.rotationY, regard)).toBeCloseTo(0, 9);
    verifierRegles(releves);
  });

  it.each(["guitare", "jeux_video", "musique"])("de la lecture vers %s : se lève, puis part", (zone) => {
    const releves = vers(zone, "manga");
    expect(gestes(releves)).toEqual([
      "fondu se_lever",
      "jouer se_lever",
      "fondu marche",
      "marche marche",
      "tour marche",
      "fondu attente",
      "boucle attente",
    ]);
    verifierRegles(releves);
  });

  it("guitare vers musique : même point, il se tourne seulement", () => {
    const releves = vers("musique", "guitare");
    expect(gestes(releves)).toEqual(["fondu marche", "tour marche", "fondu attente", "boucle attente"]);
    for (const { pose } of releves) expect(ecart(pose.position, place("musique"))).toBeLessThan(1e-9);
  });

  it("demi-tour au fauteuil : par la gauche, d'un demi-tour", () => {
    const releves = vers("manga").filter(
      ({ etat }) => etat.geste.type === "tour" && etat.image.clip === "asseoir",
    );
    const caps = releves.map(({ pose }) => pose.rotationY);
    expect(caps).toEqual(caps.toSorted((a, b) => a - b));
    const { geste } = releves[0]!.etat;
    expect(geste.type === "tour" && geste.angle).toBeCloseTo(Math.PI, 6);
  });

  it("sans demande, il reste à l'apparition, tourné vers la caméra", () => {
    const etat = avancer(etatInitial(monde), null, 30, monde);
    expect(estArrive(etat, monde)).toBe(true);
    expect(poseDe(etat, monde)).toMatchObject({ position: [0, 0, 0], rotationY: Math.PI / 4, mangas: [] });
  });
});

describe("mangas : instants des extras", () => {
  it("fermé dès la prise, ouvert pendant l'assise, refermé puis disparu au lever", () => {
    // Instant du clip où la liste des mangas visibles change, relevé au millième.
    const changements = (depart: Etat, zone: string) => {
      const liste: string[] = [];
      let etat = depart;
      let avant = poseDe(etat, monde).mangas.join();
      for (let i = 0; i < 40_000; i++) {
        etat = avancer(etat, zone, 0.001, monde);
        const vus = poseDe(etat, monde).mangas.join();
        if (vus !== avant) liste.push(`${etat.image.clip} ${etat.image.temps.toFixed(2)} ${vus || "aucun"}`);
        avant = vus;
        if (estArrive(etat, monde)) break;
      }
      return liste;
    };
    const { prendre_manga, asseoir, se_lever } = extras.animations;
    const borne = (clip: typeof asseoir, nom: string, k: 0 | 1) => clip!.manga![nom]![k].toFixed(2);
    expect(changements(etatInitial(monde), "manga")).toEqual([
      `prendre_manga ${borne(prendre_manga, FERME, 0)} ${FERME}`,
      `asseoir ${borne(asseoir, OUVERT, 0)} ${OUVERT}`,
    ]);
    expect(changements(avancer(etatInitial(monde), "manga", 60, monde), "guitare")).toEqual([
      `se_lever ${borne(se_lever, FERME, 0)} ${FERME}`,
      `se_lever ${borne(se_lever, FERME, 1)} aucun`,
    ]);
  });
});

describe("marche", () => {
  it("allure de P02, moins de 10 mm de glissement par pas (seuil d'A08), arrêt au fauteuil à l'instant des extras", () => {
    expect(monde.vitesse).toBeCloseTo(extras.animations.marche!.vitesse_m_s! * FACTEUR_MARCHE, 12);
    for (const de of [undefined, ...ZONES])
      for (const zone of ZONES.filter((z) => z !== de)) {
        const releves = vers(zone, de);
        for (const { etat } of releves)
          if (etat.geste.type === "marche")
            expect(Math.abs(1 / etat.geste.cadence - monde.demiPas), `${de} → ${zone}`).toBeLessThan(0.01);
        if (zone !== "manga") continue;
        const fondu = releves.find(
          ({ etat }) => etat.geste.type === "fondu" && etat.geste.vers.clip === "asseoir",
        )!;
        expect(fondu.etat.image.temps).toBe(extras.approche_fauteuil.arret_marche_s);
      }
  });

  it("le résultat ne dépend pas du nombre d'images par seconde", () => {
    for (const zone of ZONES) {
      let lent = etatInitial(monde);
      for (let i = 0; i < 24; i++) lent = avancer(lent, zone, 0.5, monde);
      let vif = etatInitial(monde);
      for (let i = 0; i < 1200; i++) vif = avancer(vif, zone, 0.01, monde);
      const [a, b] = [poseDe(lent, monde), poseDe(vif, monde)];
      expect(ecart(a.position, b.position)).toBeLessThan(1e-6);
      expect(a.images[0]!.clip).toBe(b.images[0]!.clip);
      expect(a.images[0]!.temps).toBeCloseTo(b.images[0]!.temps, 6);
    }
  });
});

describe("changement de zone", () => {
  /** Dernier instant de chaque phase, puis un instant au milieu. */
  const milieux = (releves: readonly Releve[]) => {
    const phases = new Map<string, number[]>();
    let rang = 0;
    releves.forEach(({ etat: { geste, image }, t }, i) => {
      const cle = `${geste.type} ${geste.type === "fondu" ? geste.vers.clip : image.clip}`;
      if (i === 0 || cle !== [...phases.keys()].at(-1)!.split(" · ")[1]) phases.set(`${++rang} · ${cle}`, []);
      [...phases.values()].at(-1)!.push(t);
    });
    return [...phases].map(([nom, ts]) => [nom, ts[ts.length >> 1]!] as const);
  };

  it("à chaque phase, vers chaque autre zone : geste fini proprement, puis arrivée à la dernière zone", () => {
    let essais = 0;
    for (const [de, premiere] of [
      [undefined, "manga"],
      [undefined, "guitare"],
      ["manga", "jeux_video"],
    ] as const)
      for (const [nom, instant] of milieux(vers(premiere, de)))
        for (const derniere of ZONES.filter((z) => z !== premiere)) {
          const depart = de ? avancer(etatInitial(monde), de, 90, monde) : etatInitial(monde);
          const releves = jouer(depart, (t) => (t < instant ? premiere : derniere), instant);
          verifierRegles(releves);
          const { etat, pose } = releves.at(-1)!;
          expect(estArrive(etat, monde), `${nom} → ${derniere}`).toBe(true);
          expect(ecart(pose.position, derniere === "manga" ? approche : place(derniere)), nom).toBeLessThan(
            1e-9,
          );
          essais++;
        }
    expect(essais).toBeGreaterThan(60);
  });

  const apres = (clip: string, zone: string, part = 0.5) => {
    const releves = vers("manga");
    const phase = releves.filter(({ etat }) => etat.geste.type === "jouer" && etat.image.clip === clip);
    const { etat } = phase[Math.floor(phase.length * part)]!;
    return jouer(etat, () => zone);
  };

  it("pendant la prise : finit le geste, le tome disparaît, puis il part les mains vides", () => {
    const releves = apres("prendre_manga", "guitare");
    expect(gestes(releves).slice(0, 4)).toEqual(["jouer prendre_manga", ...PARTIR]);
    const marche = releves.filter(({ etat }) => etat.image.clip === "marche");
    for (const { pose } of marche) expect(pose.mangas).toEqual([]);
  });

  it("pendant l'assise : finit de s'asseoir, se lève, puis part", () => {
    expect(gestes(apres("asseoir", "guitare")).slice(0, 5)).toEqual([
      "jouer asseoir",
      "fondu se_lever",
      "jouer se_lever",
      "fondu marche",
      "marche marche",
    ]);
  });

  it("pendant le lever, retour à la zone manga : il finit de se lever, puis retourne prendre un tome", () => {
    const assis = avancer(etatInitial(monde), "manga", 60, monde);
    const leve = avancer(assis, "guitare", 2, monde);
    expect(leve.image.clip).toBe("se_lever");
    expect(gestes(jouer(leve, () => "manga"))).toEqual([
      "jouer se_lever",
      "fondu marche",
      "marche marche",
      ...PRENDRE,
      ...LIRE,
    ]);
  });

  it("en marche, zone devant lui : il change de route sans s'arrêter ; zone derrière : il s'arrête pieds au sol", () => {
    // Vers la bibliothèque depuis la guitare, puis vers les jeux vidéo : même route jusqu'à l'apparition.
    const depart = avancer(etatInitial(monde), "guitare", 60, monde);
    const enRoute = avancer(depart, "jeux_video", 2, monde);
    expect(gestes(jouer(enRoute, () => "manga")).slice(0, 2)).toEqual(["marche marche", PRENDRE[0]]);
    const retour = jouer(enRoute, () => "guitare");
    expect(gestes(retour).slice(0, 3)).toEqual(["marche marche", "tour marche", "marche marche"]);
    // Il s'arrête en moins d'un demi-cycle.
    expect(retour.findIndex(({ etat }) => etat.geste.type === "tour") * IMAGE).toBeLessThan(0.33);
  });

  it("clics rapides : seul le dernier compte", () => {
    const direct = vers("jeux_video").at(-1)!;
    const clics = ["guitare", "manga", "musique", "manga", "jeux_video"];
    const releves = jouer(etatInitial(monde), (t) => clics[Math.min(Math.floor(t / 0.1), 4)]!, 0.5);
    expect(releves.at(-1)!.pose.position).toEqual(direct.pose.position);
    expect(releves.every(({ etat }) => !etat.image.clip.includes("manga"))).toBe(true);
    verifierRegles(releves);
  });

  it("deux cents suites de clics au hasard : règles tenues, toujours arrivé à la dernière zone", () => {
    let pireCadence = 0;
    let graine = 6;
    const hasard = () => (graine = (graine * 48271) % 2147483647) / 2147483647;
    for (let n = 0; n < 200; n++) {
      const clics = Array.from({ length: 4 }, () => ({
        t: hasard() * 25,
        zone: ZONES[Math.floor(hasard() * 4)]!,
      }));
      clics.sort((a, b) => a.t - b.t);
      const zoneA = (t: number) => clics.findLast((c) => c.t <= t)?.zone ?? null;
      const releves = jouer(etatInitial(monde), zoneA, clics.at(-1)!.t);
      verifierRegles(releves);
      for (const { etat } of releves)
        if (etat.geste.type === "marche")
          // Glissement cumulé des pieds sur toute la marche, en mètres.
          pireCadence = Math.max(
            pireCadence,
            Math.abs(etat.geste.cadence * monde.demiPas - 1) * etat.geste.courbe.longueur,
          );
      const { etat, pose } = releves.at(-1)!;
      const zone = clics.at(-1)!.zone;
      expect(estArrive(etat, monde)).toBe(true);
      expect(ecart(pose.position, zone === "manga" ? approche : place(zone))).toBeLessThan(1e-9);
    }
    console.log(`glissement ajouté par la cadence : ${pireCadence.toFixed(3)} m au plus par marche`);
    // Un demi-pas au plus, réparti sur toute la marche (un pas entier au fauteuil, où un seul instant convient).
    expect(pireCadence).toBeLessThan(monde.demiPas + 1e-6);
  });

  it("vue d'ensemble (zone nulle) : il continue ; même zone redemandée : rien ne recommence", () => {
    let seul = etatInitial(monde);
    let ensemble = etatInitial(monde);
    for (let i = 0; i < 60 * 40; i++) {
      seul = avancer(seul, "manga", IMAGE, monde);
      ensemble = avancer(ensemble, i % 120 < 60 ? "manga" : null, IMAGE, monde);
      expect(poseDe(ensemble, monde)).toEqual(poseDe(seul, monde));
    }
    expect(seul.image.clip).toBe("lire");
  });
});

describe("ce que suit la caméra", () => {
  it("zone manga : rien jusqu'à la prise, puis lui, sans saut, jusqu'à la lecture", () => {
    const releves = vers("manga");
    const ecarts = releves.map(({ etat }) => ecartLecture(etat, monde));
    const debut = ecarts.findIndex((e) => e !== null);
    expect(gestes(releves.slice(0, debut)).at(-1)).toBe("jouer prendre_manga");
    expect(ecarts.slice(debut)).not.toContain(null);
    const suivis = ecarts.slice(debut) as (readonly [number, number])[];
    for (let i = 1; i < suivis.length; i++)
      expect(ecart(suivis[i]!, suivis[i - 1]!)).toBeLessThan(1.01 * monde.vitesse * IMAGE);
    expect(ecart(suivis.at(-1)!, [0, 0])).toBeLessThan(1e-9);
  });
  it("autres zones, ou départ de la lecture vers l'une d'elles : la caméra reste sur la zone", () => {
    for (const zone of ZONES.filter((z) => z !== "manga"))
      for (const { etat } of [...vers(zone), ...vers(zone, "manga")])
        expect(ecartLecture(etat, monde)).toBeNull();
  });
});

describe("mouvement réduit", () => {
  it.each(ZONES)("%s : posé tout de suite à la place finale", (zone) => {
    const etat = poserEn(etatInitial(monde), zone, monde);
    const attendu = vers(zone).at(-1)!.pose;
    expect(estArrive(etat, monde)).toBe(true);
    const pose = poseDe(etat, monde);
    expect(ecart(pose.position, attendu.position)).toBeLessThan(1e-9);
    expect(angleEntre(pose.rotationY, attendu.rotationY)).toBeCloseTo(0, 9);
    expect(pose.images.map((i) => i.clip)).toEqual(attendu.images.map((i) => i.clip));
    expect(pose.mangas).toEqual(attendu.mangas);
  });

  it("activé en pleine marche : posé à l'arrivée ; une fois arrivé, plus rien ne bouge", () => {
    const enMarche = avancer(etatInitial(monde), "manga", 3, monde);
    const etat = poserEn(enMarche, null, monde);
    expect(etat.image.clip).toBe("lire");
    expect(poserEn(etat, "manga", monde)).toEqual(etat);
    expect(poserEn(etatInitial(monde), null, monde)).toEqual(etatInitial(monde));
  });

  it.each(ZONES)("%s : temps arrêté, la boucle garde la même image", (zone) => {
    const pose = poserEn(etatInitial(monde), zone, monde);
    let etat = pose;
    for (let i = 0; i < 100; i++) etat = avancer(poserEn(etat, zone, monde), zone, 0, monde);
    expect(etat).toEqual(pose);
  });
});

describe("animations en pause", () => {
  /** Suit la visite image par image jusqu'à l'arrivée, puis cinq secondes de plus : les états relevés après elle. */
  const suivre = (depart: Etat, zone: string | null) => {
    let etat = depart;
    let images = 0;
    do {
      etat = avancerEnPause(etat, zone, IMAGE, monde);
      expect(++images).toBeLessThan(60 / IMAGE);
    } while (!estArrive(etat, monde));
    const apres = [etat];
    for (let i = 0; i < 5 / IMAGE; i++) apres.push(avancerEnPause(apres.at(-1)!, zone, IMAGE, monde));
    return apres;
  };

  it("sans zone demandée : l'attente se fige sur l'image en cours", () => {
    const etat = avancer(etatInitial(monde), null, 1.3, monde);
    expect(etat.image.temps).toBeGreaterThan(0);
    for (const e of suivre(etat, null)) expect(e).toEqual(etat);
  });

  it.each(ZONES)(
    "%s : la marche demandée va au bout, puis il se fige ; la reprise relance la boucle",
    (zone) => {
      const attendu = poseDe(poserEn(etatInitial(monde), zone, monde), monde);
      const enRoute = avancer(etatInitial(monde), zone, 2, monde);
      // Demandée en pause, ou commencée avant.
      for (const depart of [etatInitial(monde), enRoute]) {
        const [arrive, ...apres] = suivre(depart, zone);
        const pose = poseDe(arrive!, monde);
        expect(ecart(pose.position, attendu.position)).toBeLessThan(1e-9);
        expect(pose.images.map((i) => i.clip)).toEqual(attendu.images.map((i) => i.clip));
        for (const e of apres) expect(e).toEqual(arrive);
        const reprise = avancer(arrive!, zone, IMAGE, monde);
        expect(reprise.image.temps - arrive!.image.temps).toBeCloseTo(IMAGE, 9);
      }
    },
  );

  it("figé dans une zone, il repart vers la suivante si on la demande", () => {
    const fige = suivre(etatInitial(monde), "guitare").at(-1)!;
    const arrive = suivre(fige, "jeux_video").at(-1)!;
    expect(arrive.place).toEqual(poserEn(etatInitial(monde), "jeux_video", monde).place);
  });
});
