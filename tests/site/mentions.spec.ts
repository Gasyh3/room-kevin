import { expect as attendre, type Page, test } from "@playwright/test";
import { commandes, contrastes } from "../outils/controles";
import { ouvrir, reglerHeure, surveiller } from "../outils/page";
import { relever } from "../outils/visibles";

const expect = attendre.configure({ timeout: 20_000 });

const PARTIES = ["Titres et marques", "Demander un retrait", "Éditeur et hébergeur", "Données"];

async function verifierPage(page: Page) {
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Mentions");
  await expect(page.getByRole("heading", { level: 2 })).toHaveText(PARTIES);
  await expect(page.getByRole("link", { name: "Revenir au salon" })).toBeVisible();
  await expect(page.locator("main")).toContainText("Vercel Inc., 440 N Barranca Ave #4133");
  // Rien n'est présenté comme autorisé ou couvert ; aucune adresse e-mail ; rien à compléter.
  await expect(page.locator("main")).not.toContainText(/autoris|licence|exception|fair use|@|compléter/i);
}

test("page des droits : lisible à 320 px, sans 3D ni image, liens et textes conformes", async ({ page }) => {
  const problemes = await surveiller(page);
  const lourdes: string[] = [];
  page.on("request", (r) => {
    if (/\/(modeles|images)\//.test(r.url())) lourdes.push(r.url());
  });
  await page.setViewportSize({ width: 320, height: 568 });
  const reponse = await page.goto("/mentions");
  expect(reponse?.status()).toBe(200);
  await verifierPage(page);
  await expect(page).toHaveTitle("Mentions · Kevin's Room");
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  for (const { texte, contraste } of await contrastes(page)) expect(contraste, texte).toBeGreaterThan(4.5);
  await expect(page.getByRole("link", { name: "github.com/Gasyh3/room-kevin/issues" })).toHaveAttribute(
    "href",
    "https://github.com/Gasyh3/room-kevin/issues",
  );
  await page.waitForTimeout(500);
  expect(lourdes).toEqual([]);
  expect(problemes).toEqual([]);
});

test.describe("sans JavaScript", () => {
  test.use({ javaScriptEnabled: false });
  test("la page se lit, avec l'aller-retour depuis la version texte", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: "Droits et mentions" }).click();
    await expect(page).toHaveURL(/\/mentions$/);
    await verifierPage(page);
    await page.getByRole("link", { name: "Revenir au salon" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Kevin's Room" })).toBeVisible();
  });
});

for (const [width, height] of [
  [1920, 1080],
  [1024, 768],
  [768, 1024],
  [390, 844],
  [320, 568],
  [844, 390],
  [568, 320],
] as const)
  test(`${width} × ${height} : lien dans le ciel du salon, qui ne cache rien, absent des zones`, async ({
    page,
  }) => {
    const { problemes } = await ouvrir(page, "/");
    await page.evaluate(() => window.__room!.figer(0));
    await page.setViewportSize({ width, height });
    await page.waitForFunction((l) => document.querySelector("canvas")!.width === l, width);
    const liste = await commandes(page);
    const lien = liste.find((c) => c.nom === "Mentions")!;
    expect(Math.min(lien.right - lien.left, lien.bottom - lien.top)).toBeGreaterThanOrEqual(44);
    expect(Math.min(lien.left, lien.top, width - lien.right, height - lien.bottom)).toBeGreaterThanOrEqual(0);
    for (const c of liste.filter((c) => c !== lien))
      expect(
        lien.right <= c.left || c.right <= lien.left || lien.bottom <= c.top || c.bottom <= lien.top,
        c.nom,
      ).toBe(true);
    const { vuA } = await relever(page);
    for (let x = lien.left; x <= lien.right; x += 4)
      for (let y = lien.top; y <= lien.bottom; y += 4) expect(vuA({ x, y }), `${x}, ${y}`).toBeNull();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByRole("link", { name: "Mentions", exact: true })).toHaveCount(0);
    expect(problemes).toEqual([]);
  });

test("salon : le lien reste contrasté aux trois ambiances, mène à la page, et le retour rouvre la 3D", async ({
  page,
}) => {
  const { problemes } = await ouvrir(page, "/");
  await page.evaluate(() => window.__room!.figer(0));
  for (const heure of ["12:00", "19:00", "23:00"]) {
    await reglerHeure(page, heure);
    await page.waitForTimeout(1500);
    const { contraste } = (await contrastes(page)).find((c) => c.texte === "Mentions")!;
    console.log(`${heure} : ${contraste.toFixed(2)}`);
    expect(contraste).toBeGreaterThan(4.5);
  }
  await page.getByRole("link", { name: "Mentions", exact: true }).click();
  await verifierPage(page);
  await page.getByRole("link", { name: "Revenir au salon" }).click();
  await page.waitForFunction(() => window.__room?.pret, null, { timeout: 60_000 });
  expect(problemes).toEqual([]);
});

test("données : ni cookie ni stockage, et aucune requête hors du site, sur toutes les pages", async ({
  page,
  context,
}) => {
  const entetes: string[] = [];
  const envois: string[] = [];
  page.on("response", async (r) => {
    if ((await r.allHeaders())["set-cookie"]) entetes.push(r.url());
  });
  page.on("request", (r) => {
    if (r.method() !== "GET") envois.push(`${r.method()} ${r.url()}`);
  });
  const { problemes } = await ouvrir(page, "/?vue=musique");
  await page.getByRole("button", { name: "Découvrir", exact: true }).click();
  const stockage = () =>
    page.evaluate(async () => ({
      cookie: document.cookie,
      local: Object.keys(localStorage),
      session: Object.keys(sessionStorage),
      bases: (await indexedDB.databases()).length,
      caches: (await caches.keys()).length,
      ouvriers: (await navigator.serviceWorker.getRegistrations()).length,
    }));
  const vide = { cookie: "", local: [], session: [], bases: 0, caches: 0, ouvriers: 0 };
  expect(await stockage()).toEqual(vide);
  for (const adresse of ["/?texte", "/mentions"]) {
    await page.goto(adresse);
    expect(await stockage(), adresse).toEqual(vide);
  }
  expect(await context.cookies()).toEqual([]);
  expect(entetes).toEqual([]);
  expect(envois).toEqual([]);
  expect(problemes).toEqual([]);
});
