import { beforeEach, describe, expect, it } from "vitest";
import { useNavigation } from "@/lib/navigation";
import { ENSEMBLE } from "@/lib/vues";

const CIBLES = ["guitare", "jeux_video", "manga", "musique"];
const nav = () => useNavigation.getState();
const etat = () => ({ vue: nav().vue, panneau: nav().panneau });

beforeEach(() => nav().ouvrir(CIBLES, ENSEMBLE));

describe("ouverture et fermeture du panneau", () => {
  it("découvrir : la vue change et le panneau s'ouvre dans le même état, pendant le mouvement", () => {
    const etats: unknown[] = [];
    const finir = useNavigation.subscribe((s) => etats.push([s.vue, s.panneau, s.enTransition]));
    nav().decouvrir("manga");
    finir();
    expect(etats).toEqual([["manga", true, true]]);
  });
  it("découvrir une zone inconnue ou la vue d'ensemble : rien", () => {
    nav().decouvrir("piano");
    nav().decouvrir(ENSEMBLE);
    expect(etat()).toEqual({ vue: ENSEMBLE, panneau: false });
  });
  it("changer de vue n'ouvre pas le panneau, et ne le ferme pas d'une zone à l'autre", () => {
    nav().avancer(1);
    expect(etat()).toEqual({ vue: "guitare", panneau: false });
    nav().decouvrir("guitare");
    nav().avancer(1);
    expect(etat()).toEqual({ vue: "jeux_video", panneau: true });
  });
  it("vue d'ensemble : ferme aussi le panneau", () => {
    nav().decouvrir("musique");
    nav().aller(ENSEMBLE);
    expect(etat()).toEqual({ vue: ENSEMBLE, panneau: false });
  });
  it("fermer : reste sur la zone, et la caméra se recadre", () => {
    nav().decouvrir("musique");
    nav().arriver();
    nav().fermerPanneau();
    expect({ ...etat(), t: nav().enTransition }).toEqual({ vue: "musique", panneau: false, t: true });
  });
  it("Échap : le panneau d'abord, la vue d'ensemble ensuite", () => {
    nav().decouvrir("guitare");
    nav().echapper();
    expect(etat()).toEqual({ vue: "guitare", panneau: false });
    nav().echapper();
    expect(etat()).toEqual({ vue: ENSEMBLE, panneau: false });
  });
  it("découvrir la zone déjà ouverte : redemande le focus, sans mouvement", () => {
    nav().decouvrir("guitare");
    nav().arriver();
    const { ouvertures } = nav();
    nav().decouvrir("guitare");
    expect(nav().ouvertures).toBe(ouvertures + 1);
    expect(nav().enTransition).toBe(false);
  });

  it("dernière zone demandée : suit clics, flèches et ?vue=, et reste la même dans la vue d'ensemble", () => {
    const { ouvrir, decouvrir, avancer, echapper, aller } = useNavigation.getState();
    const visite = () => useNavigation.getState().visite;
    ouvrir(["guitare", "manga"], "ensemble");
    expect(visite()).toBeNull();
    decouvrir("manga");
    expect(visite()).toBe("manga");
    echapper();
    echapper();
    expect(useNavigation.getState().vue).toBe("ensemble");
    expect(visite()).toBe("manga");
    avancer(1);
    expect(visite()).toBe("guitare");
    aller("ensemble");
    expect(visite()).toBe("guitare");
    ouvrir(["guitare", "manga"], "manga");
    expect(visite()).toBe("manga");
  });
});

describe("télé et arrivée du personnage", () => {
  it("la pause bascule, et tient d'une vue à l'autre", () => {
    expect(nav().telePause).toBe(false);
    nav().basculerTele();
    nav().aller("manga");
    expect(nav().telePause).toBe(true);
    nav().basculerTele();
    expect(nav().telePause).toBe(false);
  });
  it("l'arrivée ne prévient qu'une fois, même répétée à chaque image", () => {
    const vues: (string | null)[] = [];
    const finir = useNavigation.subscribe((s) => vues.push(s.arrivee));
    for (const zone of [null, null, "manga", "manga", "manga", null, null]) nav().signalerArrivee(zone);
    finir();
    expect(vues).toEqual(["manga", null]);
  });
});
