import { expect, test } from "@playwright/test";
import { FACTEUR_MARCHE } from "../../src/lib/clips";
import { CLIPS, extrasPersonnage, lireGlb, noeudGlb, poser } from "../outils/reference";
import { imagesPosees } from "../outils/faces";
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
  // La pose des images peut bloquer le rendu logiciel un instant : elle fausserait la mesure.
  await imagesPosees(page);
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

for (const clip of ["marche", "marche_manga"]) {
  test(`${clip} : 1,3 fois la vitesse des extras par défaut, pieds sans glissement`, async ({ page }) => {
    const [personnage, salon] = await Promise.all([lireGlb("personnage"), lireGlb("salon")]);
    const { vitesse_m_s, duree_s, manga } = extrasPersonnage(personnage).animations[clip]!;
    const depart = noeudGlb(salon, "salon__wp_apparition").getTranslation();
    const { problemes } = await ouvrir(page, `/?clip=${clip}`);
    // La pose des images peut bloquer le rendu logiciel un instant : elle fausserait la mesure.
    await imagesPosees(page);
    expect(await page.evaluate(() => window.__room!.vitesse)).toBe(FACTEUR_MARCHE);

    // Relevés pendant la marche en direct : instant réel, place et pieds.
    const releves = await page.evaluate(async () => {
      const room = window.__room!;
      const image = () => new Promise<number>((ok) => requestAnimationFrame(ok));
      room.figer(0);
      room.figer(null);
      await image();
      const liste = [];
      const debut = await image();
      let t = debut;
      while (t - debut < 2500) {
        const { racine, os } = room.mesurer();
        liste.push({ t: t / 1000, position: racine.position, pieds: [os.os_pied_L!, os.os_pied_R!] });
        t = await image();
      }
      return liste;
    });
    const parcouru = (r: (typeof releves)[number]) =>
      Math.hypot(r.position[0] - depart[0], r.position[2] - depart[2]);
    const [premier, dernier] = [releves[0]!, releves.at(-1)!];
    const vitesse = (parcouru(dernier) - parcouru(premier)) / (dernier.t - premier.t);

    // La pose affichée est celle du GLB à l'instant « distance / vitesse des extras » : le pied d'appui recule donc
    // autant que le personnage avance, à n'importe quelle allure (contrôle de glissement d'A08).
    let pire = 0;
    for (const r of releves.filter((_, i) => i % 5 === 0)) {
      const instant = (parcouru(r) / vitesse_m_s!) % duree_s;
      const { os } = poser(personnage, clip, instant, Object.keys(manga ?? {}));
      [os.os_pied_L!, os.os_pied_R!].forEach((attendu, i) => {
        pire = Math.max(pire, Math.hypot(...attendu.map((x, k) => x - r.pieds[i]![k]!)));
      });
    }
    console.log(
      `${clip} : ${vitesse.toFixed(3)} m/s, soit ${(vitesse / vitesse_m_s!).toFixed(3)} fois les extras · ${releves.length} relevés · écart des pieds ${(pire * 1000).toFixed(4)} mm`,
    );
    expect(vitesse / vitesse_m_s!).toBeGreaterThan(1.2);
    expect(vitesse / vitesse_m_s!).toBeLessThan(1.4);
    expect(pire).toBeLessThan(1e-4);
    expect(problemes).toEqual([]);
  });
}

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
