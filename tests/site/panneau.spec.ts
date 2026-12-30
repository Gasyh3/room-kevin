import { expect, type Page, test } from "@playwright/test";
import { ciblesDe } from "../../src/lib/vues";
import { coinsDesZones } from "../outils/reference";
import { commandes } from "../outils/controles";
import { ouvrir } from "../outils/page";
import { cadre, corpsEntier, deuxImages, hautBarre } from "../outils/places";
import { lignes } from "../outils/textes";
import { type Pixel, relever } from "../outils/visibles";

test.use({ viewport: { width: 960, height: 540 } });

const NOMS: Record<string, string> = {
  jeux_video: "Jeux vidéo",
  manga: "Manga",
  musique: "Musique",
};
const etat = (page: Page) =>
  page.evaluate(() => ({ vue: window.__room!.vue, panneau: window.__room!.panneau.zone }));
const pose = (page: Page) => page.waitForFunction(() => !window.__room!.enTransition);
const titre = (page: Page, vue: string) =>
  page.getByRole("dialog", { name: NOMS[vue] }).getByRole("heading", { name: NOMS[vue], exact: true });
const bouton = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const milieu = (pixels: readonly Pixel[]) => pixels[Math.floor(pixels.length / 2)]!;

async function ouvrirFige(page: Page, adresse = "/") {
  const releve = await ouvrir(page, adresse);
  await page.evaluate(() => window.__room!.figer(0));
  return releve;
}

test("clic sur les trois zones : vue et panneau ensemble, avant la fin du mouvement", async ({ page }) => {
  const { problemes } = await ouvrirFige(page);
  const { zones, pixelsDe } = await relever(page);
  expect(zones.map((z) => z.cible).sort()).toEqual(Object.keys(NOMS).sort());
  const places = new Map(zones.map(({ cible, noeuds }) => [cible, milieu(pixelsDe(noeuds))]));
  // Le salon se remet à vivre : le mouvement de la caméra dure son temps réel.
  await page.evaluate(() => {
    window.__room!.figer(null);
    const suivi = { clic: 0, ouvert: 0, enTransition: false, arrivee: 0 };
    Object.assign(window, { suivi });
    const dialogue = document.querySelector("[role=dialog]")!;
    // En phase de capture : avant l'application.
    const noter = () => Object.assign(suivi, { clic: performance.now(), arrivee: 0 });
    window.addEventListener("click", noter, true);
    new MutationObserver(() => {
      if (dialogue.hasAttribute("inert")) return;
      suivi.ouvert = performance.now();
      suivi.enTransition = window.__room!.enTransition && getComputedStyle(dialogue).visibility === "visible";
      const attendre = () => {
        if (window.__room!.enTransition) requestAnimationFrame(attendre);
        else suivi.arrivee = performance.now();
      };
      attendre();
    }).observe(dialogue, { attributeFilter: ["inert"] });
  });
  for (const [cible, { x, y }] of places) {
    await page.mouse.click(x, y);
    await expect(titre(page, cible)).toBeFocused();
    expect(await etat(page)).toEqual({ vue: cible, panneau: cible });
    for (const ligne of lignes(cible))
      await expect(page.getByRole("dialog").getByText(ligne, { exact: true })).toHaveCount(1);
    const suivi = await page.waitForFunction(() => {
      const { suivi } = window as unknown as {
        suivi: { clic: number; ouvert: number; enTransition: boolean; arrivee: number };
      };
      return suivi.arrivee > 0 && suivi;
    });
    const { clic, ouvert, enTransition, arrivee } = (await suivi.jsonValue()) as {
      clic: number;
      ouvert: number;
      enTransition: boolean;
      arrivee: number;
    };
    console.log(
      `${cible} : panneau ouvert à ${(ouvert - clic).toFixed(1)} ms, caméra arrivée à ${(arrivee - clic).toFixed(0)} ms`,
    );
    // Au moment où le panneau devient visible, la caméra est encore en route.
    expect(enTransition).toBe(true);
    expect(ouvert).toBeLessThan(arrivee);

    await page.keyboard.press("Escape");
    expect(await etat(page)).toEqual({ vue: cible, panneau: null });
    // Le fondu attend le rendu logiciel, lent ici.
    await expect(page.getByRole("dialog")).toHaveCount(0, { timeout: 20_000 });
    await page.keyboard.press("Escape");
    expect(await etat(page)).toEqual({ vue: "ensemble", panneau: null });
    await pose(page);
  }
  expect(problemes).toEqual([]);
});

test("fauteuil, canapé, mur et ciel : un clic n'ouvre rien", async ({ page }) => {
  const { problemes } = await ouvrirFige(page);
  const { pixelsDe, vuA } = await relever(page);
  const mur = pixelsDe(["salon__statique"], 40).find(({ y }) => y < 250)!;
  // Sous le bouton « Ambiance ».
  const ciel = { x: 20, y: 120 };
  expect(vuA(ciel)).toBeNull();
  for (const { x, y } of [
    milieu(pixelsDe(["salon__fauteuil"])),
    milieu(pixelsDe(["salon__canape"])),
    mur,
    ciel,
  ]) {
    await page.mouse.click(x, y);
    await page.waitForTimeout(100);
    expect(await etat(page)).toEqual({ vue: "ensemble", panneau: null });
  }
  expect(problemes).toEqual([]);
});

test("flèches : panneau fermé, il le reste ; ouvert, il suit la vue sans prendre le focus", async ({
  page,
}) => {
  const { problemes } = await ouvrirFige(page);
  await page.keyboard.press("ArrowRight");
  expect(await etat(page)).toEqual({ vue: "jeux_video", panneau: null });
  await bouton(page, "Découvrir").click();
  await expect(titre(page, "jeux_video")).toBeFocused();
  await bouton(page, "Fermer").focus();
  await page.keyboard.press("ArrowRight");
  expect(await etat(page)).toEqual({ vue: "manga", panneau: "manga" });
  await expect(titre(page, "manga")).toBeVisible();
  await expect(bouton(page, "Fermer")).toBeFocused();
  await bouton(page, "Zone précédente").click();
  await expect(titre(page, "jeux_video")).toBeVisible();
  await expect(bouton(page, "Zone précédente")).toBeFocused();
  await bouton(page, "Vue d'ensemble").click();
  expect(await etat(page)).toEqual({ vue: "ensemble", panneau: null });
  await expect(bouton(page, "Découvrir")).toHaveCount(0);
  await expect(bouton(page, "Vue d'ensemble")).toBeFocused();
  expect(problemes).toEqual([]);
});

test("« Découvrir » au clavier : focus au titre, puis retour au bouton", async ({ page }) => {
  const { problemes } = await ouvrirFige(page, "/?vue=manga");
  const decouvrir = bouton(page, "Découvrir");
  await expect(decouvrir).toHaveAttribute("aria-expanded", "false");
  for (let i = 0; i < 4; i++) await page.keyboard.press("Tab");
  await expect(decouvrir).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(titre(page, "manga")).toBeFocused();
  await expect(decouvrir).toHaveAttribute("aria-expanded", "true");
  await expect(page.getByRole("dialog")).not.toHaveAttribute("aria-modal", "true");

  await page.keyboard.press("Tab");
  await expect(bouton(page, "Fermer")).toBeFocused();
  await page.keyboard.press("Enter");
  expect(await etat(page)).toEqual({ vue: "manga", panneau: null });
  await expect(decouvrir).toBeFocused();

  // Échap maintenu : la touche se répète, mais n'a qu'un effet par pression.
  await page.keyboard.press("Enter");
  await expect(titre(page, "manga")).toBeFocused();
  await page.keyboard.down("Escape");
  await page.keyboard.down("Escape");
  await page.keyboard.up("Escape");
  expect(await etat(page)).toEqual({ vue: "manga", panneau: null });
  await expect(decouvrir).toBeFocused();
  await page.keyboard.press("Escape");
  expect(await etat(page)).toEqual({ vue: "ensemble", panneau: null });
  await expect(bouton(page, "Vue d'ensemble")).toBeFocused();
  expect(problemes).toEqual([]);
});

test("flèches ignorées dans un champ, une liste ou une zone modifiable", async ({ page }) => {
  const { problemes } = await ouvrirFige(page, "/?vue=jeux_video");
  await bouton(page, "Découvrir").click();
  await page.evaluate(() => {
    const zone = document.querySelector("[role=dialog] > div")!;
    zone.innerHTML =
      '<input id="i"><textarea id="t"></textarea><select id="s"><option>1<option>2</select>' +
      '<div id="c" contenteditable>texte</div><div id="l" role="listbox" tabindex="0">liste</div>';
  });
  for (const id of ["i", "t", "s", "c", "l"]) {
    await page.locator(`#${id}`).focus();
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("ArrowLeft");
    await page.keyboard.press("ArrowRight");
    expect(await etat(page), id).toEqual({ vue: "jeux_video", panneau: "jeux_video" });
  }
  await page.locator("#i").focus();
  await page.keyboard.press("Escape");
  expect(await etat(page)).toEqual({ vue: "jeux_video", panneau: null });
  expect(problemes).toEqual([]);
});

test("le panneau s'ouvre sous un pointeur immobile : la zone derrière lui s'éteint", async ({ page }) => {
  // Panneau en bas : il recouvre la place où était le bas de la bibliothèque.
  await page.setViewportSize({ width: 390, height: 844 });
  const { problemes } = await ouvrirFige(page, "/?vue=manga");
  const { pixelsDe } = await relever(page);
  const { x, y } = pixelsDe(["salon__bibliotheque"], 4).reduce((a, b) => (b.y > a.y ? b : a));
  await page.mouse.move(x, y);
  const survol = () => page.evaluate(() => window.__room!.survol);
  await expect.poll(survol).toBe("manga");
  // Au clavier : le pointeur ne bouge plus.
  await bouton(page, "Découvrir").focus();
  await page.keyboard.press("Enter");
  await expect(titre(page, "manga")).toBeFocused();
  await pose(page);
  expect((await page.getByRole("dialog").boundingBox())!.y).toBeLessThan(y);
  await expect.poll(survol).toBeNull();
  expect(problemes).toEqual([]);
});

test.describe("mouvement réduit", () => {
  test.use({ contextOptions: { reducedMotion: "reduce" } });
  test("ouvrir et fermer recadre en une image, sans transition", async ({ page }) => {
    const { problemes } = await ouvrirFige(page, "/?vue=jeux_video");
    const coin = (await coinsDesZones()).jeux_video![0]!;
    for (const nom of ["Découvrir", "Fermer"]) {
      const places = await page.evaluate(
        async ([point, texte]) => {
          const room = window.__room!;
          const liste = [room.projeter(point)[0]];
          [...document.querySelectorAll("button")].find((b) => b.textContent === texte)!.click();
          do {
            await new Promise((ok) => requestAnimationFrame(ok));
            liste.push(room.projeter(point)[0]);
          } while (room.enTransition);
          return liste;
        },
        [coin, nom] as const,
      );
      expect(new Set(places.map((x) => x.toFixed(6))).size, nom).toBe(2);
    }
    const transition = await page
      .locator("[role=dialog]")
      .evaluate((p) => getComputedStyle(p).transitionProperty);
    expect(transition).toBe("none");
    expect(problemes).toEqual([]);
  });
});

for (const [width, height] of [
  [1920, 1080],
  [1024, 768],
  [768, 1024],
  [390, 844],
] as const) {
  test(`${width} × ${height} : panneau ouvert, zones entières, hors du panneau et de la barre`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height });
    const { problemes } = await ouvrirFige(page, "/?vue=jeux_video");
    await bouton(page, "Découvrir").click();
    const zones = await coinsDesZones();
    const boite = async (nom: string) => (await bouton(page, nom).boundingBox())!;
    for (const vue of Object.keys(NOMS)) {
      await expect(titre(page, vue)).toBeVisible();
      await pose(page);
      // Fin du glissement du panneau, avant de lire sa place.
      await page
        .locator("[role=dialog]")
        .evaluate((p) => Promise.all(p.getAnimations().map((a) => a.finished)));
      const panneau = (await page.getByRole("dialog").boundingBox())!;
      const boutons = await Promise.all(
        ["Zone précédente", "Zone suivante", "Vue d'ensemble", "Découvrir", "Fermer"].map(boite),
      );
      const barre = boutons.slice(0, 4);
      const hautBarre = Math.min(...barre.map((b) => b.y));
      const points = await page.evaluate((c) => c.map((p) => window.__room!.projeter(p)), zones[vue]!);
      const xs = points.map(([x]) => ((x + 1) / 2) * width);
      const ys = points.map(([, y]) => ((1 - y) / 2) * height);
      const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
      const aDroite = width >= 768;
      console.log(
        `${width}x${height} ${vue} : x ${x0.toFixed(0)}–${x1.toFixed(0)}, y ${y0.toFixed(0)}–${y1.toFixed(0)}, panneau x ${panneau.x.toFixed(0)} y ${panneau.y.toFixed(0)} h ${panneau.height.toFixed(0)}, barre y ${hautBarre.toFixed(0)}`,
      );
      expect(x0).toBeGreaterThan(0);
      expect(y0).toBeGreaterThan(0);
      expect(y1).toBeLessThan(aDroite ? hautBarre : panneau.y);
      expect(x1).toBeLessThan(aDroite ? panneau.x : width);
      if (!aDroite) expect(panneau.height).toBeLessThanOrEqual(height / 2);
      // Le panneau et la barre tiennent à l'écran, sans se toucher.
      expect(panneau.y + panneau.height).toBeLessThanOrEqual(hautBarre);
      for (const b of [...boutons, panneau]) {
        expect(b.x).toBeGreaterThanOrEqual(0);
        expect(b.x + b.width).toBeLessThanOrEqual(width);
        expect(b.y + b.height).toBeLessThanOrEqual(height);
        expect(Math.min(b.width, b.height)).toBeGreaterThanOrEqual(44);
      }
      await page.keyboard.press("ArrowRight");
    }
    expect(problemes).toEqual([]);
  });
}

for (const [width, height, vue, piece] of [
  [1024, 768, "musique", "salon"],
  [1280, 720, "musique", "salon"],
  [1920, 1080, "musique", "salon"],
  ...ciblesDe("bureau").map((vue) => [1280, 720, vue, "bureau"] as const),
] as const)
  test(`vue ${vue}, panneau ouvert, ${width} × ${height} : personnage et zone entiers, hors du panneau`, async ({
    page,
  }) => {
    const { problemes } = await ouvrir(page, `/?piece=${piece}&vue=${vue}`);
    await page.evaluate(() => window.__room!.figer(25));
    await page.setViewportSize({ width, height });
    await bouton(page, "Découvrir").click();
    await pose(page);
    await page.waitForFunction((l) => document.querySelector("canvas")!.width === l, width);
    await deuxImages(page);
    expect(await page.evaluate(() => window.__room!.personnage)).toMatchObject({
      zone: vue,
      arrive: true,
    });
    const barre = await hautBarre(page);
    const panneau = await page.evaluate(() => innerWidth - window.__room!.panneau.reserve.droite);
    const boutons = (await commandes(page)).filter((c) => c.bottom < barre && c.right < panneau);
    expect(boutons).toHaveLength(5);
    for (const [qui, place] of [
      ["personnage", await corpsEntier(page)],
      [vue, await cadre(page, (await coinsDesZones(piece))[vue]!)],
    ] as const) {
      console.log(`${width}x${height} ${qui} :`, JSON.stringify(place), "panneau", panneau, "barre", barre);
      expect(place.left, qui).toBeGreaterThan(0);
      expect(place.right, qui).toBeLessThan(panneau);
      expect(place.top, qui).toBeGreaterThan(Math.max(...boutons.map((c) => c.bottom)));
      expect(place.bottom, qui).toBeLessThan(barre);
    }
    expect(problemes).toEqual([]);
  });
