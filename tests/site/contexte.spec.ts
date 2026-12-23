import { expect as attendre, type Page, test } from "@playwright/test";
import { HOBBYS } from "../../src/lib/hobbys";
import { imagesPosees } from "../outils/faces";
import { ouvrir } from "../outils/page";
import { deuxImages } from "../outils/places";

const expect = attendre.configure({ timeout: 20_000 });

/** Coupe le contexte du salon, comme un téléphone à court de mémoire ; rend de quoi le rétablir. */
const couper = (page: Page) =>
  page.evaluate(() => {
    const perte = document.querySelector("canvas")!.getContext("webgl2")!.getExtension("WEBGL_lose_context")!;
    Object.assign(window, { perte });
    perte.loseContext();
  });
const retablir = (page: Page) =>
  page.evaluate(() => (window as unknown as { perte: WEBGL_lose_context }).perte.restoreContext());
/** Cache ou montre la page, comme en changeant d'application. */
const cacher = (page: Page, cachee: boolean) =>
  page.evaluate((cachee) => {
    Object.defineProperty(document, "hidden", { configurable: true, value: cachee });
    document.dispatchEvent(new Event("visibilitychange"));
  }, cachee);

test("contexte perdu et non rétabli : message court et version texte", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/?vue=manga");
  await page.getByRole("button", { name: "Découvrir", exact: true }).click();
  await couper(page);
  await expect(page.locator("p[role=alert]")).toHaveText(
    "L'affichage 3D s'est arrêté. Recharge la page pour le relancer. Voici la version texte.",
  );
  await expect(page.locator("canvas")).toHaveCount(0);
  await expect(page.locator("nav, [role=dialog]")).toHaveCount(0);
  for (const titre of Object.values(HOBBYS).flat())
    await expect(page.getByRole("heading", { name: titre.titre, exact: true })).toBeVisible();
  expect(problemes).toEqual([]);
});

test("contexte rétabli à temps : le même salon revient, sans message", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/");
  await imagesPosees(page);
  await page.evaluate(() => window.__room!.figer(0));
  await deuxImages(page);
  const toile = page.locator("canvas");
  const avant = await toile.screenshot();
  await couper(page);
  await page.waitForTimeout(500);
  expect((await toile.screenshot()).equals(avant)).toBe(false);
  await retablir(page);
  await expect.poll(async () => (await toile.screenshot()).equals(avant)).toBe(true);
  // Plus long que le délai : le compte à rebours est bien arrêté.
  await page.waitForTimeout(4000);
  await expect(page.locator("p[role=alert]")).toHaveCount(0);
  await expect(toile).toHaveCount(1);
  expect(problemes).toEqual([]);
});

test("page cachée : l'attente ne compte qu'au retour", async ({ page }) => {
  await ouvrir(page, "/");
  await cacher(page, true);
  await couper(page);
  await page.waitForTimeout(4000);
  await expect(page.locator("canvas")).toHaveCount(1);
  await cacher(page, false);
  await expect(page.locator("p[role=alert]")).toContainText("L'affichage 3D s'est arrêté");
});
