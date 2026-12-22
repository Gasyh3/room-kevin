import { expect, test } from "@playwright/test";
import { CLIPS } from "../outils/reference";
import { ouvrir } from "../outils/page";

test("accueil : sept clips, aucune erreur, aucune violation de CSP, aucune requête externe", async ({
  page,
}) => {
  const { problemes, reponse } = await ouvrir(page, "/");
  // Laisse tourner l'animation : une erreur peut n'arriver qu'après la première image.
  await page.waitForTimeout(2000);
  const room = await page.evaluate(() => JSON.parse(JSON.stringify(window.__room)));
  console.log(JSON.stringify(room));
  expect([...room.clips].sort()).toEqual([...CLIPS].sort());
  expect(room).toMatchObject({ pret: true, clip: "attente", vitesse: 1 });
  expect(room.appels.sansOmbres).toBeGreaterThan(0);
  expect(room.appels.avecOmbres).toBeGreaterThan(room.appels.sansOmbres);
  expect(problemes).toEqual([]);

  expect(reponse.headers()["content-security-policy"]).toContain("frame-ancestors 'self'");
  await expect(page).toHaveTitle("Kevin's Room");
  await expect(page.locator("html")).toHaveAttribute("lang", "fr");
  await expect(page.getByText("Chargement…")).toHaveCount(0);
});

test("la vitesse change ensemble l'avancée et la cadence de la marche", async ({ page }) => {
  await ouvrir(page, "/?clip=marche&vitesse=2");
  expect(await page.evaluate(() => window.__room!.vitesse)).toBe(2);
  // Relâche le clip et compare le chemin parcouru au temps réel : 2 × 0,52 m/s.
  const [metres, secondes] = await page.evaluate(async () => {
    const room = window.__room!;
    const image = () => new Promise<number>((ok) => requestAnimationFrame(ok));
    room.figer(0);
    room.figer(null);
    await image();
    const [x0, , z0] = room.mesurer().racine.position;
    const t0 = await image();
    let t1 = t0;
    while (t1 - t0 < 2000) t1 = await image();
    const [x1, , z1] = room.mesurer().racine.position;
    return [Math.hypot(x1 - x0, z1 - z0), (t1 - t0) / 1000] as const;
  });
  console.log(`marche ×2 : ${metres.toFixed(3)} m en ${secondes.toFixed(3)} s`);
  expect(metres / secondes).toBeGreaterThan(0.9);
  expect(metres / secondes).toBeLessThan(1.2);
});

test("les modèles sont servis pour un an, immuables", async ({ page, request }) => {
  const urls: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/modeles/")) urls.push(r.url());
  });
  await ouvrir(page, "/");
  expect(urls).toHaveLength(2);
  for (const url of urls) {
    const reponse = await request.get(url);
    expect(reponse.headers()["cache-control"]).toBe("public, max-age=31536000, immutable");
  }
});

test("modèle introuvable : message clair", async ({ page }) => {
  await page.route("**/modeles/salon.*", (route) => route.fulfill({ status: 404 }));
  await page.goto("/");
  await expect(page.getByRole("alert").filter({ hasText: "Le salon n'a pas pu être chargé" })).toBeVisible();
});

test("WebGL absent : message clair", async ({ page }) => {
  await page.addInitScript(() => {
    HTMLCanvasElement.prototype.getContext = () => null;
  });
  await page.goto("/");
  await expect(page.getByRole("alert").filter({ hasText: "WebGL 2" })).toBeVisible();
});

test("page inconnue : 404 en français, sans violation de CSP", async ({ page }) => {
  const erreurs: string[] = [];
  page.on("console", (m) => {
    if (m.text().includes("Content Security Policy")) erreurs.push(m.text());
  });
  const reponse = await page.goto("/nulle-part");
  expect(reponse?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "Page introuvable" })).toBeVisible();
  expect(erreurs).toEqual([]);
});
