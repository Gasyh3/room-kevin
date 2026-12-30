import { createHash } from "node:crypto";
import { expect, test } from "@playwright/test";

test("partage : titre, description, icônes et image d'aperçu", async ({ page, request }) => {
  await page.goto("/?texte");
  const meta = (nom: string) =>
    page.locator(`meta[property="${nom}"], meta[name="${nom}"]`).getAttribute("content");
  await expect(page).toHaveTitle("Kevin's Room");
  const description = await meta("description");
  expect(description).toContain("Le salon et le bureau de Kévin en 3D");
  expect(description).toContain("les jeux vidéo, les mangas et la musique");
  expect(description).not.toContain("guitare");
  for (const reseau of ["og", "twitter"]) {
    expect(await meta(`${reseau}:title`)).toBe("Kevin's Room");
    expect(await meta(`${reseau}:description`)).toBe(description);
  }
  expect(await meta("twitter:card")).toBe("summary_large_image");
  expect([await meta("og:image:width"), await meta("og:image:height")]).toEqual(["1200", "630"]);
  expect(await meta("og:image:alt")).toContain("salon de Kévin");

  const adresses = [(await meta("og:image"))!, (await meta("twitter:image"))!];
  for (const rel of ["icon", "apple-touch-icon"])
    adresses.push((await page.locator(`link[rel="${rel}"]`).getAttribute("href"))!);
  for (const adresse of adresses) {
    // En production, l'adresse est complète : seul le chemin se vérifie ici.
    const { pathname, search } = new URL(adresse, "http://localhost");
    const reponse = await request.get(pathname + search);
    expect(reponse.status(), adresse).toBe(200);
    expect(reponse.headers()["content-type"], adresse).toMatch(/^image\//);
    // Au-delà, certaines messageries n'affichent pas l'aperçu.
    expect((await reponse.body()).length, adresse).toBeLessThan(300_000);
  }
});

test("CSP sur chaque réponse, sans 'unsafe-eval'", async ({ request }) => {
  for (const adresse of ["/", "/?texte", "/mentions", "/nulle-part", "/icon.svg"]) {
    const csp = (await request.get(adresse)).headers()["content-security-policy"]!;
    expect(csp, adresse).toContain("default-src 'self'");
    expect(csp, adresse).not.toContain("'unsafe-eval'");
  }
});

test("modèles : le nom porte l'empreinte du contenu servi, la page est revalidée", async ({
  page,
  request,
}) => {
  const urls: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/modeles/")) urls.push(r.url());
  });
  await page.goto("/");
  await expect.poll(() => urls.length, { timeout: 30_000 }).toBe(2);
  for (const url of urls) {
    const sha = createHash("sha256")
      .update(await (await request.get(url)).body())
      .digest("hex");
    expect(url).toContain(`.${sha.slice(0, 8)}.glb`);
  }
  // Le navigateur ne doit pas garder la page sans la redemander : c'est elle qui mène aux nouveaux noms.
  expect((await request.get("/")).headers()["cache-control"]).not.toMatch(/(^|[ ,])max-age=[1-9]|immutable/);
});
