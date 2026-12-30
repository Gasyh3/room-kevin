import { Box3, type DirectionalLight, Mesh, Object3D, PlaneGeometry, ShaderChunk, Vector3 } from "three";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { scriptAmorce } from "@/app/amorce";
import { AMBIANCES, DUREE_TRANSITION, OMBRES, type NomAmbiance, NOMS_AMBIANCES } from "@/lib/ambiance";
import { Atmosphere, type Decor } from "@/lib/atmosphere";
import { ambianceA, ambianceVoulue, useHorloge } from "@/lib/horloge";
import type { Point } from "@/lib/extras";
import { limiterPortee } from "@/lib/portee";
import { PIECES } from "@/lib/scenes";
import { lireGlb } from "../outils/reference";

const a = (heure: string) => new Date(`2026-12-23T${heure}:00`);

const BORNES: [string, NomAmbiance][] = [
  ["00:00", "nuit"],
  ["06:59", "nuit"],
  ["07:00", "jour"],
  ["17:59", "jour"],
  ["18:00", "crepuscule"],
  ["20:29", "crepuscule"],
  ["20:30", "nuit"],
  ["23:59", "nuit"],
];

describe("ambiance selon l'heure", () => {
  it.each(BORNES)("%s : %s", (heure, nom) => {
    expect(ambianceA(a(heure))).toBe(nom);
  });
  it("la dernière seconde avant une borne reste dans l'ambiance d'avant", () => {
    expect(ambianceA(new Date("2026-12-23T17:59:59.999"))).toBe("jour");
  });

  describe("script d'amorce de la page", () => {
    afterEach(() => {
      vi.useRealTimers();
      vi.unstubAllGlobals();
    });
    it.each(BORNES)("%s : couleurs de l'ambiance %s", (heure, nom) => {
      vi.useFakeTimers({ now: a(heure) });
      const pose = new Map<string, string>();
      const style = { setProperty: (cle: string, v: string) => pose.set(cle, v) };
      const dataset: Record<string, string> = {};
      vi.stubGlobal("document", { documentElement: { style, dataset } });
      vi.stubGlobal("location", { search: "" });
      new Function(scriptAmorce())();
      expect(dataset.mode).toBe("salon");
      expect(Object.fromEntries(pose)).toEqual({
        "--color-ciel": AMBIANCES[nom].fond,
        "--color-sur-ciel": AMBIANCES[nom].texte,
      });
    });
  });
});

describe("choix du visiteur", () => {
  const { choisir, verifier } = useHorloge.getState();
  const voulue = () => ambianceVoulue(useHorloge.getState());
  beforeEach(() => {
    vi.useFakeTimers({ now: a("17:59") });
    choisir("auto");
    verifier();
  });
  afterEach(() => vi.useRealTimers());

  it("Auto suit l'heure quand elle passe une borne", () => {
    expect(voulue()).toBe("jour");
    vi.setSystemTime(a("18:00"));
    verifier();
    expect(voulue()).toBe("crepuscule");
  });
  it("un choix manuel tient malgré l'heure ; le retour à Auto donne l'heure du moment", () => {
    choisir("jour");
    vi.setSystemTime(a("20:30"));
    verifier();
    expect(voulue()).toBe("jour");
    choisir("auto");
    expect(voulue()).toBe("nuit");
  });
});

describe("script d'amorce : salon ou version texte", () => {
  it.each([
    ["", "salon"],
    ["?vue=manga", "salon"],
    ["?vue=texte", "salon"],
    ["?texte", "texte"],
    ["?texte=", "texte"],
    ["?vue=manga&texte=1", "texte"],
  ])("« %s » : %s", (search, mode) => {
    const dataset: Record<string, string> = {};
    vi.stubGlobal("document", { documentElement: { style: { setProperty: () => {} }, dataset } });
    vi.stubGlobal("location", { search });
    new Function(scriptAmorce())();
    expect(dataset.mode).toBe(mode);
  });
});

describe("transition", () => {
  const monter = (depart: NomAmbiance) => {
    const maillage = new Mesh(new PlaneGeometry());
    maillage.morphTargetInfluences = [0.5];
    const forces: number[] = [];
    const decor: Decor = {
      leds: [
        { facteurs: { jour: 0.1, crepuscule: 0.6, nuit: 1 }, regler: (f, gain) => forces.push(f, gain) },
      ],
      rideaux: { maillage, forme: 0 },
      boite: new Box3(new Vector3(-3, 0, -3), new Vector3(3, 3, 3)),
      cible: new Object3D(),
      appoint: [0, 2, 0],
    };
    const atmosphere = new Atmosphere(decor, depart);
    const soleil = atmosphere.lumieres.children[0] as DirectionalLight;
    const releve = () => ({
      rideaux: maillage.morphTargetInfluences![0]!,
      led: forces.at(-2)!,
      gain: forces.at(-1)!,
      soleil: soleil.intensity,
      fond: `#${atmosphere.fond.getHexString()}`.toUpperCase(),
    });
    return { atmosphere, decor, soleil, releve };
  };
  const finale = (nom: NomAmbiance) => ({
    rideaux: AMBIANCES[nom].rideaux,
    led: { jour: 0.1, crepuscule: 0.6, nuit: 1 }[nom],
    gain: AMBIANCES[nom].gainLed,
    soleil: AMBIANCES[nom].soleil.intensite,
    fond: AMBIANCES[nom].fond,
  });

  it.each(NOMS_AMBIANCES)("premier affichage : %s est posée tout de suite", (nom) => {
    const { atmosphere, releve } = monter(nom);
    expect(atmosphere.enTransition).toBe(false);
    expect(releve()).toEqual(finale(nom));
    expect(atmosphere.avancer(nom, 1, false)).toBe(false);
  });
  it("carte d'ombres : 3072 sur ordinateur, 2048 si le téléphone la demande", () => {
    expect(monter("jour").soleil.shadow.mapSize.toArray()).toEqual([3072, 3072]);
    const { decor } = monter("jour");
    const telephone = new Atmosphere(decor, "jour", OMBRES.tailleTelephone);
    expect((telephone.lumieres.children[0] as DirectionalLight).shadow.mapSize.toArray()).toEqual([
      2048, 2048,
    ]);
  });
  it("rideaux ouverts le jour et au crépuscule, fermés la nuit", () => {
    expect(NOMS_AMBIANCES.map((n) => AMBIANCES[n].rideaux)).toEqual([0, 0, 1]);
  });
  it("1,5 s, lumières et rideaux ensemble", () => {
    expect(DUREE_TRANSITION).toBe(1.5);
    const { atmosphere, releve } = monter("jour");
    const [depart, but] = [finale("jour"), finale("nuit")];
    // Le temps passé avant la demande ne compte pas.
    atmosphere.avancer("nuit", 60, false);
    expect(releve()).toEqual(depart);
    atmosphere.avancer("nuit", 0.75, false);
    const milieu = releve();
    for (const cle of ["rideaux", "led", "gain", "soleil"] as const)
      expect(milieu[cle], cle).toBeCloseTo((depart[cle] + but[cle]) / 2, 6);
    atmosphere.avancer("nuit", 0.74, false);
    expect(atmosphere.enTransition).toBe(true);
    expect(atmosphere.rideaux).toBeLessThan(1);
    atmosphere.avancer("nuit", 0.01, false);
    expect(atmosphere.enTransition).toBe(false);
    expect(releve()).toEqual(but);
  });
  it("mouvement réduit : tout change d'un coup", () => {
    const { atmosphere, releve } = monter("jour");
    expect(atmosphere.avancer("nuit", 0, true)).toBe(true);
    expect(atmosphere.enTransition).toBe(false);
    expect(releve()).toEqual(finale("nuit"));
  });
  it("interrompue : repart de l'état du moment, sans saut", () => {
    const { atmosphere, releve } = monter("jour");
    atmosphere.avancer("nuit", 0, false);
    atmosphere.avancer("nuit", 0.75, false);
    const milieu = releve();
    atmosphere.avancer("crepuscule", 0.016, false);
    expect(releve()).toEqual(milieu);
    atmosphere.avancer("crepuscule", 1.5, false);
    expect(releve()).toEqual(finale("crepuscule"));
  });
  it("la carte d'ombres couvre toute la pièce dans les trois ambiances", () => {
    for (const nom of NOMS_AMBIANCES) {
      const { camera } = monter(nom).soleil.shadow;
      for (const x of [-3, 3])
        for (const y of [0, 3])
          for (const z of [-3, 3])
            for (const c of new Vector3(x, y, z).project(camera).toArray())
              expect(Math.abs(c)).toBeLessThan(1);
    }
  });
});

describe("d'une pièce à l'autre", () => {
  const decorDe = (cote: number, x: number, appoint: Point, leds: Decor["leds"] = []): Decor => {
    const cible = new Object3D();
    cible.position.set(x, 1, 0);
    cible.updateMatrixWorld();
    const boite = new Box3(new Vector3(x - cote, 0, -cote), new Vector3(x + cote, 3, cote));
    return { leds, boite, cible, appoint };
  };
  it("mêmes lumières, lampe d'appoint à la place de la pièce, ombres sur toute la pièce, sans transition", () => {
    const forces: number[] = [];
    const led = { facteurs: { jour: 0, crepuscule: 0.5, nuit: 0.8 }, regler: (f: number) => forces.push(f) };
    const atmosphere = new Atmosphere(decorDe(3, 0, [0, 2, 0]), "jour");
    const avant = [...atmosphere.lumieres.children];
    atmosphere.avancer("nuit", 0, false);
    atmosphere.avancer("nuit", 0.3, false);
    // Changement de pièce au milieu d'un changement d'ambiance.
    atmosphere.entrer(decorDe(4, 1, [0.9, 1.6, 1.6], [led]));
    expect(atmosphere.enTransition).toBe(false);
    expect(forces.at(-1)).toBe(0.8);
    expect(atmosphere.lumieres.children).toEqual(avant);
    expect(atmosphere.lumieres.children[2]!.position.toArray()).toEqual([0.9, 1.6, 1.6]);
    const { camera } = (atmosphere.lumieres.children[0] as DirectionalLight).shadow;
    for (const x of [-3, 5])
      for (const y of [0, 3])
        for (const z of [-4, 4])
          for (const c of new Vector3(x, y, z).project(camera).toArray()) expect(Math.abs(c)).toBeLessThan(1);
  });
  it("rideaux : 1 la nuit même sans rideaux dans la pièce, sans erreur", () => {
    const atmosphere = new Atmosphere(decorDe(3, 0, [0, 2, 0]), "nuit");
    expect(atmosphere.rideaux).toBe(1);
  });
  it.each(PIECES)(
    "%s : une LED au moins par ambiance, et la même portée que les autres pièces",
    async (piece) => {
      const lumieres = (await lireGlb(piece))
        .getRoot()
        .listNodes()
        .filter((n) => n.getName().startsWith(`${piece}__lumiere_`))
        .map((n) => n.getExtras() as { portee_m: number; led_intensite: Record<string, number> });
      expect(lumieres.length).toBeGreaterThan(0);
      // La portée entre dans le programme des matériaux, gardé d'une pièce à l'autre.
      for (const { portee_m, led_intensite } of lumieres) {
        expect(portee_m).toBe(6);
        expect(Object.keys(led_intensite).sort()).toEqual([...NOMS_AMBIANCES].sort());
      }
    },
  );
});

describe("portée des LED", () => {
  it("entre dans le calcul des lumières rectangulaires, une seule fois", () => {
    limiterPortee(6);
    limiterPortee(4.5);
    const code = ShaderChunk.lights_physical_pars_fragment;
    expect(code).toContain("length( versPoint ) / 4.500");
    expect(code.match(/versPoint \)/g)).toHaveLength(1);
  });
});
