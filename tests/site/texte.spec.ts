import { expect as attendre, type Page, test } from "@playwright/test";
import { HOBBYS } from "../../src/lib/hobbys";
import { commandes, contrastes } from "../outils/controles";
import { surveiller } from "../outils/page";
import { PIECES, SCENES } from "../../src/lib/scenes";
import { ciblesDe, nomZone } from "../../src/lib/vues";
import { lignes, TEXTES } from "../outils/textes";

const expect = attendre.configure({ timeout: 20_000 });

/** Pièces, zones et titres, dans l'ordre de la page. */
const ATTENDU = PIECES.flatMap((piece) => [
  SCENES[piece].nom,
  ...ciblesDe(piece).flatMap((cible) => [nomZone(cible), ...(TEXTES[cible] ?? []).map(([titre]) => titre)]),
]);
const A_VENIR = "Contenu à venir.";
const TITRES = "h2:visible, h3:visible, h4:visible";
const texte3D = "Voir les pièces en 3D";

/** Tous les titres et détails sont visibles, et la page défile jusqu'au dernier. */
async function verifierTexte(page: Page) {
  const titres = page.locator(TITRES);
  await expect(titres).toHaveText(ATTENDU);
  for (const titre of Object.values(HOBBYS).flat())
    await expect(page.getByRole("heading", { name: titre.titre, exact: true })).toBeVisible();
  // Les trois zones du bureau.
  await expect(page.getByText(A_VENIR, { exact: true })).toHaveCount(ciblesDe("bureau").length);
  for (const cible of ciblesDe("salon"))
    for (const ligne of lignes(cible)) await expect(page.getByText(ligne, { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "Kevin's Room" })).toBeVisible();
  await expect(page.getByText("Chargement…")).toBeHidden();
  await expect(page.locator("canvas")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Droits et mentions" })).toHaveAttribute("href", "/mentions");
  await titres.last().scrollIntoViewIfNeeded();
  await expect(titres.last()).toBeInViewport({ ratio: 1 });
}

/** Modèles et images demandés : la version texte n'en a pas besoin. */
function lourdes(page: Page): string[] {
  const liste: string[] = [];
  page.on("request", (r) => {
    if (/\/(modeles|images)\//.test(r.url())) liste.push(r.url());
  });
  return liste;
}

test("?texte : complète, sans 3D ni image, lisible à 320 px, puis aller-retour avec la 3D", async ({
  page,
}) => {
  const demandes = lourdes(page);
  const problemes = await surveiller(page);
  await page.setViewportSize({ width: 320, height: 568 });
  await page.goto("/?texte");
  await verifierTexte(page);
  await page.waitForTimeout(1000);
  expect(demandes).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  for (const { texte, contraste } of await contrastes(page)) expect(contraste, texte).toBeGreaterThan(4.5);
  for (const c of await commandes(page))
    expect(Math.min(c.right - c.left, c.bottom - c.top), c.nom).toBeGreaterThanOrEqual(44);

  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: texte3D })).toBeFocused();
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => window.__room?.pret, null, { timeout: 60_000 });
  await expect(page.locator(TITRES)).toHaveCount(0);
  await page.getByRole("link", { name: "Version texte" }).click();
  await expect(page).toHaveURL(/\/\?texte$/);
  await verifierTexte(page);
  expect(problemes).toEqual([]);
});

test.describe("sans JavaScript", () => {
  test.use({ javaScriptEnabled: false });
  test("la version texte s'affiche seule, sans rien charger", async ({ page }) => {
    const demandes = lourdes(page);
    for (const adresse of ["/", "/?texte"]) {
      await page.goto(adresse);
      await verifierTexte(page);
      // `getByText` ne regarde pas dans `<noscript>`.
      await expect(page.locator("noscript p")).toHaveText(/^La 3D a besoin de JavaScript/);
      await expect(page.locator("noscript p")).toBeVisible();
      await expect(page.getByRole("link", { name: texte3D })).toBeHidden();
    }
    expect(demandes).toEqual([]);
  });
});

test("WebGL 2 absent : message, version texte, et la 3D n'est pas téléchargée", async ({ page }) => {
  await page.addInitScript(() => {
    const { getContext } = HTMLCanvasElement.prototype;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string, ...suite: []) {
      return type === "webgl2" ? null : getContext.call(this, type as "2d", ...suite);
    } as typeof getContext;
  });
  const demandes = lourdes(page);
  const scripts: Promise<number>[] = [];
  page.on("response", (r) => {
    if (r.request().resourceType() === "script") scripts.push(r.body().then((b) => b.length));
  });
  const problemes = await surveiller(page);
  await page.goto("/");
  await expect(page.locator("p[role=alert]")).toContainText("WebGL 2");
  await verifierTexte(page);
  await expect(page.getByRole("link", { name: texte3D })).toBeHidden();
  const octets = (await Promise.all(scripts)).reduce((s, o) => s + o, 0);
  console.log(`JavaScript sans la 3D : ${octets} o bruts`);
  expect(octets).toBeLessThan(900_000);
  expect(demandes).toEqual([]);
  expect(problemes).toEqual([]);
});

test("la 3D échoue en route : version texte aussi", async ({ page }) => {
  // Le premier contexte (contrôle) marche, celui du rendu est refusé.
  await page.addInitScript(() => {
    const { getContext } = HTMLCanvasElement.prototype;
    let demandes = 0;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string, ...suite: []) {
      if (type.startsWith("webgl") && demandes++ > 0) return null;
      return getContext.call(this, type as "2d", ...suite);
    } as typeof getContext;
  });
  await page.goto("/");
  await expect(page.locator("p[role=alert]")).toContainText("L'affichage 3D a échoué");
  await verifierTexte(page);
});

test("modèle introuvable : version texte aussi", async ({ page }) => {
  await page.route("**/modeles/salon.*", (route) => route.fulfill({ status: 404 }));
  await page.goto("/");
  await expect(page.locator("p[role=alert]")).toContainText("Le salon n'a pas pu être chargé");
  await verifierTexte(page);
});
