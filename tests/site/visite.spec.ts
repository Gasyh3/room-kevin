import type { Document } from "@gltf-transform/core";
import { expect as attendre, type Page, test } from "@playwright/test";
import { IMAGE_MAX } from "../../src/lib/lecteur";
import { angleEntre } from "../../src/lib/parcours";
import { avancer, estArrive, etatInitial, type Monde, poseDe } from "../../src/lib/visite";
import { imagesPosees } from "../outils/faces";
import { mondeGlb } from "../outils/monde";
import { ouvrir } from "../outils/page";
import { lireGlb, poser } from "../outils/reference";

const expect = attendre.configure({ timeout: 20_000 });

let personnage: Document;
let monde: Monde;
test.beforeAll(async () => {
  personnage = await lireGlb("personnage");
  monde = mondeGlb(await lireGlb("salon"), personnage);
});

const ecart = (a: readonly number[], b: readonly number[]) => Math.hypot(...a.map((x, i) => x - b[i]!));
const etat = (page: Page) => page.evaluate(() => window.__room!.personnage);

/** Durée calculée du départ de l'apparition à l'arrivée, en secondes. */
function dureePrevue(zone: string): number {
  let e = etatInitial(monde);
  let t = 0;
  do {
    e = avancer(e, zone, 0.01, monde);
    t += 0.01;
  } while (!estArrive(e, monde));
  return t;
}

for (const [zone, touches] of [
  ["guitare", 1],
  ["jeux_video", 2],
  ["manga", 3],
  ["musique", 4],
] as const)
  test(`${zone} : panneau ouvert tout de suite, puis le personnage arrive à son heure`, async ({ page }) => {
    const { problemes } = await ouvrir(page, "/");
    await imagesPosees(page);
    const textures = await page.evaluate(() => window.__room!.memoire.textures);
    // Tout dans la page : ni l'aller-retour avec le test, ni ses attentes ne comptent dans la mesure.
    const releve = await page.evaluate(
      async ([zone, touches, imageMax]) => {
        const room = window.__room!;
        const image = () => new Promise<number>((ok) => requestAnimationFrame(ok));
        const [suivante] = [...document.querySelectorAll("button")].filter(
          (b) => b.getAttribute("aria-label") === "Zone suivante" || b.textContent === "Zone suivante",
        );
        if (!suivante) throw new Error("bouton introuvable");
        for (let i = 0; i < touches; i++) suivante.click();
        const debut = await image();
        [...document.querySelectorAll("button")].find((b) => b.textContent?.trim() === "Découvrir")!.click();
        await image();
        const auClic = { panneau: room.panneau.zone, arrive: room.personnage.arrive };
        let t = debut;
        let images = 0;
        let perdu = 0;
        while (!(room.personnage.zone === zone && room.personnage.arrive) && t - debut < 80_000) {
          const suivant = await image();
          perdu += Math.max(0, (suivant - t) / 1000 - imageMax);
          t = suivant;
          images++;
        }
        return { auClic, duree: (t - debut) / 1000, images, perdu, clip: room.personnage.clip };
      },
      [zone, touches, IMAGE_MAX] as const,
    );
    const prevue = dureePrevue(zone);
    console.log(
      `${zone} : ${releve.duree.toFixed(2)} s du clic à ${zone === "manga" ? "la lecture" : "l'arrivée"} (calculé ${prevue.toFixed(2)} s, ${releve.images} images, ${releve.perdu.toFixed(2)} s perdues par le rendu logiciel)`,
    );
    expect(releve.auClic).toEqual({ panneau: zone, arrive: false });
    expect(releve.clip).toBe(zone === "manga" ? "lire" : "attente");
    // Une image trop longue ne compte que pour IMAGE_MAX : le personnage ne saute pas. Reste une image de marge ou deux.
    expect(Math.abs(releve.duree - releve.perdu - prevue)).toBeLessThan(1);
    expect(await page.evaluate(() => window.__room!.memoire.textures)).toBe(textures);
    expect(problemes).toEqual([]);
  });

test("la scène montre la pose calculée : place, regard, corps et mangas, à chaque étape de la zone manga", async ({
  page,
}) => {
  const { problemes } = await ouvrir(page, "/?vue=manga");
  const vus = new Set<string>();
  for (const t of [0, 3, 6.3, 8.5, 12, 17.6, 19, 21.5, 24]) {
    const mesures = await page.evaluate((instant) => {
      window.__room!.figer(instant);
      return window.__room!.mesurer();
    }, t);
    const pose = poseDe(avancer(etatInitial(monde), "manga", t, monde), monde);
    expect(ecart(mesures.racine.position, pose.position), `place à ${t} s`).toBeLessThan(1e-4);
    const regard = (mesures.racine.rotationYDeg * Math.PI) / 180;
    expect(angleEntre(regard, pose.rotationY), `regard à ${t} s`).toBeCloseTo(0, 3);
    expect(Object.keys(mesures.mangas).filter((n) => mesures.mangas[n])).toEqual(pose.mangas);
    const [image] = pose.images;
    vus.add(image!.clip);
    if (pose.images.length > 1) continue;
    const attendu = poser(personnage, image!.clip, image!.temps, pose.mangas);
    expect(ecart(mesures.boite.min, attendu.boite.min), `corps à ${t} s`).toBeLessThan(1e-3);
    expect(ecart(mesures.boite.max, attendu.boite.max), `corps à ${t} s`).toBeLessThan(1e-3);
  }
  expect([...vus].sort()).toEqual(["asseoir", "attente", "lire", "marche", "marche_manga", "prendre_manga"]);
  // Manga visible compris, debout et assis, dans la vue d'ensemble : les mêmes conditions que les relevés d'affichage.
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !window.__room!.enTransition);
  for (const t of [12, 24]) {
    await page.evaluate((instant) => window.__room!.figer(instant), t);
    console.log(`${t} s :`, JSON.stringify(await page.evaluate(() => window.__room!.compter())));
  }
  expect(problemes).toEqual([]);
});

/** Le corps entier est-il dans la place que laissent la barre et le panneau ? Sinon, dit où il est. */
const horsCadre = () => {
  const room = window.__room!;
  const { racine, boite } = room.mesurer();
  const [x, y, z] = racine.position;
  const { ouvert, reserve } = room.panneau;
  const barre = document.querySelector("nav")!.getBoundingClientRect().top;
  const [droite, bas] = ouvert
    ? [innerWidth - reserve.droite, innerHeight - reserve.bas]
    : [innerWidth, barre];
  const points = [boite.min[1], boite.max[1]].map((h) => {
    const [u, v] = room.projeter([x, y + h, z]);
    return [((u + 1) / 2) * innerWidth, ((1 - v) / 2) * innerHeight] as const;
  });
  const dedans = points.every(([a, b]) => a > 0 && a < droite && b > 0 && b < Math.min(bas, barre));
  return dedans ? null : { points, droite, bas, barre, ...room.personnage };
};

for (const [width, height] of [
  [1280, 720],
  [1024, 768],
  [390, 844],
] as const)
  test(`vue Manga, ${width} × ${height} : la caméra le garde à l'image jusqu'à la lecture`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height });
    const { problemes } = await ouvrir(page, "/?vue=manga");
    const image = () =>
      page.evaluate(() => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok))));
    for (const panneau of [false, true]) {
      if (panneau) await page.getByRole("button", { name: "Découvrir", exact: true }).click();
      await page.waitForFunction(() => !window.__room!.enTransition);
      for (const t of [7.5, 10, 13, 16.5, 18.5, 25]) {
        await page.evaluate((instant) => window.__room!.figer(instant), t);
        await image();
        expect(await page.evaluate(horsCadre), `${t} s, panneau ${panneau ? "ouvert" : "fermé"}`).toBeNull();
      }
    }
    expect(problemes).toEqual([]);
  });

test("vue Manga en direct : fixe pendant la prise, puis elle le suit ; Échap et retour", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/?vue=manga");
  await imagesPosees(page);
  await page.evaluate(`window.horsCadre = ${horsCadre.toString()}`);
  const { pertes, prise, suivi } = await page.evaluate(async () => {
    const room = window.__room!;
    const verifier = (window as unknown as { horsCadre: () => unknown }).horsCadre;
    const pertes: unknown[] = [];
    const prise = new Set<string>();
    let suivi = 0;
    const fin = performance.now() + 80_000;
    while (!(room.personnage.zone === "manga" && room.personnage.arrive) && performance.now() < fin) {
      await new Promise((ok) => requestAnimationFrame(ok));
      const { clip, geste } = room.personnage;
      if (clip === "prendre_manga" && geste === "jouer") prise.add(room.projeter([0, 0, 0]).join());
      if (clip !== "marche_manga" && clip !== "asseoir") continue;
      suivi++;
      const perte = verifier();
      if (perte) pertes.push(perte);
    }
    return { pertes, prise: prise.size, suivi };
  });
  expect(prise).toBe(1);
  expect(suivi).toBeGreaterThan(10);
  expect(pertes).toEqual([]);
  // La vue d'ensemble reste celle de tout le salon ; le retour à la zone va droit au fauteuil.
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !window.__room!.enTransition);
  await page.evaluate(() => window.__room!.figer(25));
  const loin = await page.evaluate(() => window.__room!.mesurer().ecran);
  for (let i = 0; i < 3; i++) await page.keyboard.press("ArrowRight");
  await page.waitForFunction(() => window.__room!.vue === "manga" && !window.__room!.enTransition);
  expect(await page.evaluate(horsCadre)).toBeNull();
  expect(await page.evaluate(() => window.__room!.mesurer().ecran)).not.toEqual(loin);
  expect(problemes).toEqual([]);
});

test("?vue= : même visite qu'un clic ; Échap ne l'arrête pas, une autre zone la change", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/?vue=manga");
  await expect.poll(async () => (await etat(page)).geste).toBe("marche");
  expect((await etat(page)).zone).toBe("manga");
  await page.keyboard.press("Escape");
  expect(await page.evaluate(() => window.__room!.vue)).toBe("ensemble");
  await page.waitForTimeout(500);
  expect(await etat(page)).toMatchObject({ zone: "manga", arrive: false });
  // Clics rapides : seul le dernier compte.
  for (let i = 0; i < 4; i++) await page.keyboard.press("ArrowRight");
  await expect
    .poll(() => etat(page), { timeout: 40_000 })
    .toMatchObject({ zone: "musique", arrive: true, clip: "attente" });
  expect(problemes).toEqual([]);
});

test("page d'essai ?clip= : le personnage ne suit pas les zones", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/?clip=attente&vue=guitare");
  await page.waitForTimeout(2500);
  const { racine } = await page.evaluate(() => window.__room!.mesurer());
  expect(ecart(racine.position, [0, 0, 0])).toBeLessThan(1e-4);
  expect(problemes).toEqual([]);
});

test.describe("mouvement réduit", () => {
  test.use({ contextOptions: { reducedMotion: "reduce" } });
  test("posé directement à la place finale, sans marche", async ({ page }) => {
    const { problemes } = await ouvrir(page, "/");
    for (const zone of ["guitare", "jeux_video", "manga", "musique"]) {
      const places = await page.evaluate(async () => {
        const room = window.__room!;
        const place = () => room.mesurer().racine.position.join();
        const liste = [place()];
        window.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight" }));
        for (let i = 0; i < 4; i++) {
          await new Promise((ok) => requestAnimationFrame(ok));
          liste.push(place());
        }
        return [...new Set(liste)];
      });
      // Deux places au plus : celle de départ et celle d'arrivée.
      expect(places.length, zone).toBeLessThanOrEqual(2);
      expect(await etat(page)).toMatchObject({
        zone,
        arrive: true,
        geste: "boucle",
        clip: zone === "manga" ? "lire" : "attente",
      });
    }
    expect(problemes).toEqual([]);
  });
});
