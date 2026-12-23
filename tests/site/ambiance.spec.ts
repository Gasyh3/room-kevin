import { expect as attendre, type Page, test } from "@playwright/test";
import { AMBIANCES, type NomAmbiance } from "../../src/lib/ambiance";
import { imagesPosees } from "../outils/faces";
import { luminances } from "../outils/lisibilite";
import { ouvrir, reglerHeure } from "../outils/page";

// Rendu logiciel : une seule image peut bloquer la page plus de 5 s, le délai par défaut.
const expect = attendre.configure({ timeout: 20_000 });

const etat = (page: Page) => page.evaluate(() => window.__room!.ambiance);
const vue = (page: Page) => page.evaluate(() => window.__room!.vue);
const bouton = (page: Page) => page.getByRole("button", { name: "Ambiance", exact: true });
const choix = (page: Page, nom: string) => page.getByRole("radio", { name: nom, exact: true });
/** La case elle-même est cachée : le visiteur appuie sur son nom. */
const appuyer = (page: Page, nom: string) => page.locator("fieldset label", { hasText: nom }).click();
const fondPage = (page: Page) =>
  page.evaluate(() =>
    getComputedStyle(document.documentElement).getPropertyValue("--color-ciel").trim().toUpperCase(),
  );
const posee = (choix: string, nom: NomAmbiance) => ({
  choix,
  nom,
  enTransition: false,
  rideaux: AMBIANCES[nom].rideaux,
});

for (const [heure, nom] of [
  ["12:00", "jour"],
  ["19:00", "crepuscule"],
  ["23:00", "nuit"],
] as const)
  test(`${heure} : ${nom} dès le premier affichage, sans transition ni texture en plus`, async ({ page }) => {
    // Fond de l'écran de chargement, avant même l'application.
    await page.route("**/modeles/*", async (route) => {
      await new Promise((ok) => setTimeout(ok, 500));
      await route.continue();
    });
    await page.addInitScript(() => {
      const vus = new Set<string>();
      Object.assign(window, { vus });
      const relever = () => {
        const { ambiance } = window.__room ?? {};
        if (ambiance) vus.add(JSON.stringify(ambiance));
        if (document.body) vus.add(getComputedStyle(document.body).backgroundColor);
        requestAnimationFrame(relever);
      };
      relever();
    });
    const { problemes } = await ouvrir(page, "/", heure);
    await imagesPosees(page);
    const [r, v, b] = [1, 3, 5].map((i) => parseInt(AMBIANCES[nom].fond.slice(i, i + 2), 16));
    const vus = await page.evaluate(() => [...(window as unknown as { vus: Set<string> }).vus]);
    expect(vus.sort()).toEqual([JSON.stringify(posee("auto", nom)), `rgb(${r}, ${v}, ${b})`].sort());
    const { memoire, appels, triangles } = await page.evaluate(() => {
      const { memoire, appels, triangles } = window.__room!;
      return { memoire, appels, triangles };
    });
    console.log(nom, JSON.stringify({ memoire, appels, triangles }));
    expect(memoire.textures).toBe(36);
    expect(problemes).toEqual([]);
  });

test("l'heure passe une borne pendant la visite : l'ambiance change seule", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/", "17:59:40");
  await imagesPosees(page);
  await reglerHeure(page, "17:59:57");
  expect(await etat(page)).toEqual(posee("auto", "jour"));
  await expect.poll(() => etat(page)).toEqual(posee("auto", "crepuscule"));
  await reglerHeure(page, "20:29:58");
  await expect.poll(() => etat(page)).toEqual(posee("auto", "nuit"));
  await reglerHeure(page, "06:59:58");
  await expect.poll(() => etat(page)).toEqual(posee("auto", "jour"));
  expect(await fondPage(page)).toBe(AMBIANCES.jour.fond);
  expect(await page.evaluate(() => window.__room!.memoire.textures)).toBe(36);
  expect(problemes).toEqual([]);
});

test("choix manuel : tient malgré l'heure, retour à Auto, oublié au rechargement", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/", "12:00");
  await expect(bouton(page)).toHaveAttribute("aria-expanded", "false");
  await expect(choix(page, "Auto")).toHaveCount(0);
  await bouton(page).click();
  await expect(choix(page, "Auto")).toBeChecked();
  await appuyer(page, "Nuit");
  await expect.poll(() => etat(page)).toEqual(posee("nuit", "nuit"));
  await reglerHeure(page, "19:00");
  await page.waitForTimeout(2500);
  expect(await etat(page)).toEqual(posee("nuit", "nuit"));
  await appuyer(page, "Auto");
  await expect.poll(() => etat(page)).toEqual(posee("auto", "crepuscule"));
  await appuyer(page, "Nuit");
  await page.reload();
  await page.waitForFunction(() => window.__room?.pret, null, { timeout: 60_000 });
  expect(await etat(page)).toEqual(posee("auto", "jour"));
  expect(problemes).toEqual([]);
});

test("clavier : choix aux flèches sans changer de vue, Échap garde son effet", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/?vue=manga");
  await page.evaluate(() => window.__room!.figer(0));
  await bouton(page).focus();
  await page.keyboard.press("Enter");
  await page.keyboard.press("Tab");
  await expect(choix(page, "Auto")).toBeFocused();
  const contour = page.locator("fieldset label", { hasText: "Auto" });
  expect(await contour.evaluate((e) => getComputedStyle(e).outlineStyle)).toBe("solid");
  for (const nom of ["jour", "crepuscule", "nuit"] as const) {
    await page.keyboard.press("ArrowRight");
    await expect(choix(page, AMBIANCES[nom].nom)).toBeChecked();
    expect((await etat(page)).nom).toBe(nom);
  }
  expect(await vue(page)).toBe("manga");
  await page.keyboard.press("Escape");
  expect(await vue(page)).toBe("ensemble");
  expect((await etat(page)).choix).toBe("nuit");
  // Quitter les choix les referme.
  await page.getByRole("button", { name: "Zone suivante" }).focus();
  await expect(bouton(page)).toHaveAttribute("aria-expanded", "false");
  expect(problemes).toEqual([]);
});

/** Appuie sur « Nuit » et relève les rideaux à chaque image, jusqu'à leur fermeture. */
const fermer = (page: Page) =>
  page.evaluate(async () => {
    const image = () => new Promise<number>((ok) => requestAnimationFrame(ok));
    const room = window.__room!;
    const debut = await image();
    document.querySelector<HTMLInputElement>("input[value=nuit]")!.click();
    const releves: { t: number; rideaux: number }[] = [];
    do {
      const t = ((await image()) - debut) / 1000;
      releves.push({ t, rideaux: room.ambiance.rideaux });
    } while (releves.at(-1)!.rideaux < 1 && releves.at(-1)!.t < 20);
    return releves;
  });

test("transition : environ 1,5 s, rideaux en mouvement continu", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/");
  await imagesPosees(page);
  await bouton(page).click();
  // Machine chargée par les autres tests : attend dix images fluides de suite, sinon c'est elle qu'on mesure.
  await page.evaluate(async () => {
    const image = () => new Promise<number>((ok) => requestAnimationFrame(ok));
    let avant = await image();
    for (let fluides = 0; fluides < 10;) {
      const t = await image();
      fluides = t - avant < 250 ? fluides + 1 : 0;
      avant = t;
    }
  });
  const releves = await fermer(page);
  const { t } = releves.at(-1)!;
  console.log(`transition : ${t.toFixed(2)} s, ${releves.length} images`);
  expect(t).toBeGreaterThan(1.4);
  expect(t).toBeLessThan(2.2);
  const poids = releves.map((r) => r.rideaux);
  expect(poids).toEqual(poids.toSorted((a, b) => a - b));
  expect(new Set(poids).size).toBeGreaterThan(4);
  expect(problemes).toEqual([]);
});

test.describe("mouvement réduit", () => {
  test.use({ contextOptions: { reducedMotion: "reduce" } });
  test("l'ambiance change en une fois", async ({ page }) => {
    const { problemes } = await ouvrir(page, "/");
    await imagesPosees(page);
    await bouton(page).click();
    const vus = new Set((await fermer(page)).map((r) => r.rideaux));
    vus.delete(0);
    expect([...vus]).toEqual([1]);
    expect(problemes).toEqual([]);
  });
});

test("nuit lisible : canapé, guitare, visage, verres et vêtements noirs se distinguent", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  const { problemes } = await ouvrir(page, "/", "23:00");
  await page.evaluate(() => window.__room!.figer(0));
  await imagesPosees(page);
  const l = await luminances(page);
  console.log("nuit :", JSON.stringify(l));
  // Contraste au sens des règles d'accessibilité : 1 = confondus.
  const contraste = (a: number, b: number) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
  expect(l.canape).toBeGreaterThan(0.03);
  expect(l.fauteuil).toBeGreaterThan(0.03);
  expect(l.guitare).toBeGreaterThan(0.02);
  expect(l.visage).toBeGreaterThan(0.03);
  expect(contraste(l.verres, l.visage)).toBeGreaterThan(1.5);
  expect(contraste(l.sweat, l.sol)).toBeGreaterThan(1.8);
  expect(contraste(l.short, l.sol)).toBeGreaterThan(1.8);
  expect(problemes).toEqual([]);
});

for (const [width, height] of [
  [1920, 1080],
  [390, 844],
  [320, 568],
] as const)
  test(`${width} × ${height} : les choix ne cachent ni la barre ni le panneau`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const { problemes } = await ouvrir(page, "/?vue=musique");
    await page.evaluate(() => window.__room!.figer(0));
    await page.getByRole("button", { name: "Découvrir", exact: true }).click();
    await bouton(page).click();
    await page
      .locator("[role=dialog]")
      .evaluate((p) => Promise.all(p.getAnimations().map((a) => a.finished)));
    const boite = async (selecteur: string) => (await page.locator(selecteur).boundingBox())!;
    const [groupe, panneau, barre] = await Promise.all(
      ["fieldset", "[role=dialog]", "nav > div"].map(boite) as [
        ReturnType<typeof boite>,
        ReturnType<typeof boite>,
        ReturnType<typeof boite>,
      ],
    );
    expect(groupe.x).toBeGreaterThanOrEqual(0);
    expect(groupe.x + groupe.width).toBeLessThanOrEqual(width);
    const separes = (a: typeof groupe, b: typeof groupe) =>
      a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y;
    expect(separes(groupe, panneau)).toBe(true);
    expect(separes(groupe, barre)).toBe(true);
    for (const cible of [bouton(page), ...(await page.locator("fieldset label").all())]) {
      const b = (await cible.boundingBox())!;
      expect(Math.min(b.width, b.height)).toBeGreaterThanOrEqual(44);
    }
    // Un appui ailleurs referme les choix.
    await page.getByRole("heading", { name: "Musique" }).click();
    await expect(page.locator("fieldset")).toBeHidden();
    expect(problemes).toEqual([]);
  });
