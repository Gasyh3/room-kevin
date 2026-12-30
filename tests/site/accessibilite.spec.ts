import { expect as attendre, type Page, test } from "@playwright/test";
import { contrastes } from "../outils/controles";
import { imagesPosees, JEUX } from "../outils/faces";
import { ouvrir } from "../outils/page";

const expect = attendre.configure({ timeout: 20_000 });

const jeu = (page: Page) => page.evaluate(() => window.__room!.images.jeu);
const pause = (page: Page) => page.getByRole("button", { name: "Mettre les animations en pause" });
const relance = (page: Page) => page.getByRole("button", { name: "Relancer les animations" });
/** Poses différentes du personnage vues en `duree` ms. */
const poses = (page: Page, duree: number) =>
  page.evaluate(async (duree) => {
    const vues = new Set<string>();
    const debut = performance.now();
    while (performance.now() - debut < duree) {
      vues.add(JSON.stringify(window.__room!.mesurer().os));
      await new Promise((ok) => requestAnimationFrame(ok));
    }
    return vues.size;
  }, duree);
const annonce = (page: Page) => page.locator("p[role=status]");

test("pause au clavier : le jeu en cours reste à la télé, puis reprend", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/");
  await imagesPosees(page);
  const { textures } = await page.evaluate(() => window.__room!.memoire);
  // Pas le premier jeu : la pause ne doit pas y revenir.
  await expect.poll(() => jeu(page)).toBe(JEUX[1]);
  await pause(page).focus();
  await page.keyboard.press("Enter");
  await expect(relance(page)).toBeFocused();
  // Plus long que la durée d'un jeu, en changeant de vue.
  const vus = await page.evaluate(async () => {
    const vus = new Set<string | null>();
    const debut = performance.now();
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight" }));
    while (performance.now() - debut < 7000) {
      vus.add(window.__room!.images.jeu);
      await new Promise((ok) => requestAnimationFrame(ok));
    }
    return [...vus];
  });
  expect(vus).toEqual([JEUX[1]]);
  await page.keyboard.press("Enter");
  await expect(pause(page)).toBeFocused();
  await expect.poll(() => jeu(page)).toBe(JEUX[2]);
  expect(await page.evaluate(() => window.__room!.memoire.textures)).toBe(textures);
  expect(problemes).toEqual([]);
});

test("pause : l'attente se fige, une marche demandée se termine puis se fige, tout reprend", async ({
  page,
}) => {
  const { problemes } = await ouvrir(page, "/");
  await imagesPosees(page);
  await expect(pause(page)).toHaveText("Animations");
  expect(await poses(page, 1500)).toBeGreaterThan(3);
  await pause(page).click();
  expect(await poses(page, 1500)).toBe(1);
  // En pause, le visiteur choisit une zone : il y va.
  await page.keyboard.press("ArrowRight");
  await page.waitForFunction(() => window.__room!.personnage.geste === "marche");
  await page.waitForFunction(() => window.__room!.personnage.arrive, null, { timeout: 60_000 });
  await expect(annonce(page)).toHaveText("Le personnage est devant la télé.");
  expect(await poses(page, 1500)).toBe(1);
  await relance(page).click();
  expect(await poses(page, 1500)).toBeGreaterThan(3);
  expect(problemes).toEqual([]);
});

test("pause : la lecture se fige, puis reprend dans la même pose", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/?vue=manga");
  await imagesPosees(page);
  await page.evaluate(() => window.__room!.figer(25));
  await pause(page).click();
  const lecture = () => page.evaluate(() => window.__room!.personnage);
  const avant = await lecture();
  expect(avant).toMatchObject({ clip: "lire", arrive: true });
  await page.evaluate(() => window.__room!.figer(null));
  expect(await poses(page, 1500)).toBe(1);
  expect(await lecture()).toEqual(avant);
  await relance(page).click();
  await expect.poll(async () => (await lecture()).temps).not.toBe(avant.temps);
  expect((await lecture()).clip).toBe("lire");
  expect(problemes).toEqual([]);
});

test("annonce : une seule phrase, à l'arrivée du personnage", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/");
  await imagesPosees(page);
  await expect(annonce(page)).toBeEmpty();
  await page.evaluate(() => {
    const phrases: string[] = [];
    Object.assign(window, { phrases });
    const p = document.querySelector("p[role=status]")!;
    new MutationObserver(() => {
      if (p.textContent) phrases.push(p.textContent);
    }).observe(p, { childList: true, characterData: true, subtree: true });
  });
  await page.keyboard.press("ArrowRight");
  await page.waitForFunction(() => window.__room!.personnage.arrive, null, { timeout: 60_000 });
  await expect(annonce(page)).toHaveText("Le personnage est devant la télé.");
  // Il repart : la phrase s'efface, sans rien dire de ses gestes.
  await page.keyboard.press("ArrowRight");
  await expect(annonce(page)).toBeEmpty();
  await page.waitForTimeout(1500);
  expect(await page.evaluate(() => (window as unknown as { phrases: string[] }).phrases)).toEqual([
    "Le personnage est devant la télé.",
  ]);
  expect(problemes).toEqual([]);
});

test.describe("mouvement réduit", () => {
  test.use({ contextOptions: { reducedMotion: "reduce" } });
  test("attente et lecture figées, une phrase par zone, pas de bouton pause ; le mouvement revient avec le réglage", async ({
    page,
  }) => {
    const { problemes } = await ouvrir(page, "/");
    await imagesPosees(page);
    await expect(pause(page)).toHaveCount(0);
    expect(await poses(page, 1500)).toBe(1);
    for (const phrase of [
      "Le personnage est devant la télé.",
      "Le personnage lit un manga dans le fauteuil.",
      "Le personnage est près des vinyles.",
    ]) {
      await page.keyboard.press("ArrowRight");
      await expect(annonce(page)).toHaveText(phrase);
      expect(await poses(page, 1000), phrase).toBe(1);
    }
    await page.emulateMedia({ reducedMotion: "no-preference" });
    expect(await poses(page, 1500)).toBeGreaterThan(3);
    await expect(pause(page)).toBeVisible();
    expect(problemes).toEqual([]);
  });
});

test("clavier : toutes les commandes dans l'ordre, contour visible, textes contrastés de jour et de nuit", async ({
  page,
}) => {
  await page.setViewportSize({ width: 960, height: 540 });
  const { problemes } = await ouvrir(page, "/?vue=musique");
  await page.evaluate(() => window.__room!.figer(0));
  await page.getByRole("button", { name: "Découvrir", exact: true }).click();
  await page.locator("[role=dialog]").evaluate((p) => Promise.all(p.getAnimations().map((a) => a.finished)));
  const suite: string[] = [];
  for (let i = 0; i < 12; i++) {
    await page.keyboard.press("Tab");
    const { nom, contour } = await page.evaluate(() => {
      const e = document.activeElement!;
      const { outlineStyle, outlineWidth } = getComputedStyle(e);
      return {
        nom: e.getAttribute("aria-label") ?? (e.tagName === "DIV" ? "liste" : e.textContent!.trim()),
        contour: `${outlineStyle} ${outlineWidth}`,
      };
    });
    expect(contour, nom).toBe("solid 3px");
    suite.push(nom);
  }
  expect(suite).toEqual([
    "Fermer",
    "liste",
    "Droits et mentions",
    "Zone précédente",
    "Zone suivante",
    "Vue d'ensemble",
    "Découvrir",
    "Salon",
    "Bureau",
    "Ambiance",
    "Mettre les animations en pause",
    "Version texte",
  ]);
  await page.getByRole("button", { name: "Ambiance", exact: true }).click();
  for (const ambiance of ["Jour", "Crépuscule", "Nuit"]) {
    await page.locator("fieldset label", { hasText: ambiance }).click();
    // Les teintes de survol passent en fondu.
    await page.waitForTimeout(300);
    const liste = await contrastes(page);
    expect(liste.length).toBeGreaterThan(15);
    const pire = liste.reduce((a, b) => (b.contraste < a.contraste ? b : a));
    console.log(`${ambiance} : pire contraste ${pire.contraste.toFixed(2)} (« ${pire.texte} »)`);
    expect(pire.contraste, pire.texte).toBeGreaterThan(4.5);
  }
  expect(problemes).toEqual([]);
});
