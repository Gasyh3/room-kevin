import { expect, type Page, test } from "@playwright/test";
import { FACES, imagesPosees } from "../outils/faces";
import { ouvrir } from "../outils/page";
import { couleurs, PERSONNAGE, type Pixel, relever } from "../outils/visibles";

test.use({ viewport: { width: 960, height: 540 } });

const etat = (page: Page) =>
  page.evaluate(() => ({
    survol: window.__room!.survol,
    curseur: getComputedStyle(document.querySelector("canvas")!).cursor,
  }));
const RIEN = { survol: null, curseur: "auto" };
const GUITARE = ["salon__guitare", "salon__support_guitare"];
const milieu = (pixels: readonly Pixel[]) => pixels[Math.floor(pixels.length / 2)]!;

async function survoler(page: Page, { x, y }: Pixel, survol: string | null) {
  await page.mouse.move(x, y);
  await expect.poll(() => etat(page)).toEqual(survol ? { survol, curseur: "pointer" } : RIEN);
}

/** Attend que deux captures de suite soient identiques : la transition est finie. */
async function couleursPosees(page: Page, pixels: readonly Pixel[]) {
  let avant = await couleurs(page, pixels);
  for (let i = 0; i < 20; i++) {
    const apres = await couleurs(page, pixels);
    if (JSON.stringify(apres) === JSON.stringify(avant)) return apres;
    avant = apres;
  }
  throw new Error("L'image ne se stabilise pas");
}

for (const [ambiance, heure] of [
  ["jour", "12:00"],
  ["crepuscule", "19:00"],
  ["nuit", "23:00"],
] as const)
  test(`survol, ${ambiance} : chaque zone s'éclaire seule, objets et meuble ensemble`, async ({ page }) => {
    // Assez grand pour voir chaque nœud, même les plus petits.
    await page.setViewportSize({ width: 1280, height: 720 });
    const { problemes } = await ouvrir(page, "/", heure);
    expect(await page.evaluate(() => window.__room!.ambiance.nom)).toBe(ambiance);
    await page.evaluate(() => window.__room!.figer(0));
    await imagesPosees(page);
    const { zones, pixelsDe } = await relever(page);
    // Un relevé par nœud : un objet oublié dans l'éclairage ne se cache pas derrière les autres.
    const releves = [...zones, { cible: "decor", noeuds: GUITARE }].flatMap(({ cible, noeuds }) =>
      noeuds
        .map((noeud) => ({ cible, noeud, pixels: pixelsDe([noeud], 3, 1) }))
        .filter(({ pixels }) => pixels.length > 0),
    );
    // Les quatre faces imagées sont bien relevées : leur contrôle ci-dessous n'est pas vide.
    expect(releves.filter((r) => FACES.includes(r.noeud))).toHaveLength(FACES.length);
    // Simple décor : elle ne s'éclaire avec aucune zone.
    expect(releves.some((r) => r.noeud === GUITARE[0])).toBe(true);
    const points = releves.flatMap((r) => r.pixels);
    await page.mouse.move(3, 3);
    const repos = await couleursPosees(page, points);

    for (const { cible } of zones) {
      const vise = releves
        .filter((r) => r.cible === cible && !FACES.includes(r.noeud))
        .sort((a, b) => b.pixels.length - a.pixels.length)[0]!;
      await survoler(page, milieu(vise.pixels), cible);
      const eclaire = await couleursPosees(page, points);
      let i = 0;
      for (const r of releves) {
        const ecarts = r.pixels.map(() => {
          const [avant, apres] = [repos[i]!, eclaire[i]!];
          i++;
          return Math.max(...apres.map((c, k) => Math.abs(c - avant[k]!)));
        });
        const tri = ecarts.toSorted((a, b) => a - b);
        const [min, mediane, max] = [tri[0]!, tri[tri.length >> 1]!, tri.at(-1)!];
        if (r.cible === cible && !FACES.includes(r.noeud)) {
          console.log(`${cible} · ${r.noeud} : ${min} / ${mediane} / ${max} (${tri.length} pixels)`);
          expect(mediane, r.noeud).toBeGreaterThan(15);
        } else expect(max, `${r.noeud} pendant le survol de ${cible}`).toBe(0);
      }
      const plusClair = Math.max(...eclaire.flat());
      console.log(`${cible} · canal le plus clair : ${plusClair} (au repos ${Math.max(...repos.flat())})`);
      // Rien n'est brûlé.
      expect(plusClair).toBeLessThan(245);
    }
    await page.mouse.move(3, 3);
    expect(await couleursPosees(page, points)).toEqual(repos);
    expect(await page.evaluate(() => window.__room!.memoire.textures)).toBe(36);
    expect(problemes).toEqual([]);
  });

test("décor, barre et sortie de l'écran : rien n'est éclairé", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/");
  await page.evaluate(() => window.__room!.figer(0));
  const { pixelsDe } = await relever(page);
  const manga = milieu(pixelsDe(["salon__bibliotheque"]));
  const decor = ["fauteuil", "canape", "tapis", "plante", "affiche_nord_image", "meuble_tele", "guitare"];
  for (const nom of [...decor.map((n) => `salon__${n}`), PERSONNAGE]) {
    await survoler(page, manga, "manga");
    await survoler(page, milieu(pixelsDe([nom])), null);
  }
  await survoler(page, manga, "manga");
  const barre = (await page.getByRole("button", { name: "Zone suivante" }).boundingBox())!;
  await page.mouse.move(barre.x + 20, barre.y + 20);
  await expect.poll(() => etat(page)).toEqual(RIEN);
  await survoler(page, manga, "manga");
  await page.evaluate(() =>
    document
      .querySelector("canvas")!
      .dispatchEvent(new PointerEvent("pointerleave", { pointerType: "mouse" })),
  );
  await expect.poll(() => etat(page)).toEqual(RIEN);
  expect(problemes).toEqual([]);
});

test("guitare, simple décor : ni survol ni clic ; le meuble vinyle reste à la musique, jusqu'à son bord", async ({
  page,
}) => {
  const { problemes } = await ouvrir(page, "/");
  await page.evaluate(() => window.__room!.figer(0));
  const { pixelsDe, vuA } = await relever(page);
  const corps = pixelsDe(["salon__guitare"], 1, 1);
  const devant = corps.filter((p) => vuA(p, GUITARE) === "salon__meuble_vinyle");
  expect(devant.length).toBeGreaterThan(0);
  for (const point of [milieu(devant), corps.at(-1)!, milieu(pixelsDe(["salon__support_guitare"], 1, 0))]) {
    await survoler(page, milieu(pixelsDe(["salon__meuble_vinyle"])), "musique");
    await survoler(page, point, null);
    await page.mouse.click(point.x, point.y);
    expect(await page.evaluate(() => [window.__room!.vue, window.__room!.panneau.ouvert])).toEqual([
      "ensemble",
      false,
    ]);
  }
  // Tout ce que l'on voit du meuble, même contre la guitare, reste à la musique.
  const bord = pixelsDe(["salon__meuble_vinyle"], 1, 0).filter(({ x, y }) =>
    [-2, 2].some((dx) => GUITARE.includes(vuA({ x: x + dx, y }) ?? "")),
  );
  expect(bord.length).toBeGreaterThan(0);
  await survoler(page, milieu(bord), "musique");
  await page.mouse.click(milieu(bord).x, milieu(bord).y);
  expect(await page.evaluate(() => window.__room!.panneau.zone)).toBe("musique");
  expect(problemes).toEqual([]);
});

test("personnage devant la bibliothèque : le pointeur ne la traverse pas", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/?clip=prendre_manga");
  await page.evaluate(() => window.__room!.figer(0));
  const { vuA, pixelsDe } = await relever(page);
  // Tête du personnage à l'écran, posée par ses os : c'est bien le corps animé qui arrête le rayon.
  const tete = await page.evaluate(() => {
    const room = window.__room!;
    const { racine, boite } = room.mesurer();
    const [x, y, z] = racine.position;
    const [px, py] = room.projeter([x, y + boite.max[1] - 0.2, z]);
    return { x: ((px + 1) / 2) * innerWidth, y: ((1 - py) / 2) * innerHeight };
  });
  expect(vuA(tete)).toBe(PERSONNAGE);
  console.log("derrière la tête :", vuA(tete, [PERSONNAGE]));
  expect(["salon__bibliotheque", "salon__mangas"]).toContain(vuA(tete, [PERSONNAGE]));
  await survoler(page, milieu(pixelsDe(["salon__bibliotheque"])), "manga");
  await survoler(page, tete, null);
  await page.mouse.click(tete.x, tete.y);
  expect(await page.evaluate(() => window.__room!.panneau.ouvert)).toBe(false);
  expect(problemes).toEqual([]);
});

test.describe("au doigt", () => {
  test.use({ hasTouch: true, isMobile: true, viewport: { width: 390, height: 844 } });
  test("un appui ouvre le panneau et ne laisse aucune zone éclairée", async ({ page }) => {
    const { problemes } = await ouvrir(page, "/");
    await page.evaluate(() => window.__room!.figer(0));
    const { pixelsDe } = await relever(page);
    const { x, y } = milieu(pixelsDe(["salon__bibliotheque"], 2, 1));
    await page.evaluate(() => {
      const vus: (string | null)[] = [];
      Object.assign(window, { vus });
      const relever = () => {
        vus.push(window.__room!.survol);
        requestAnimationFrame(relever);
      };
      relever();
    });
    await page.touchscreen.tap(x, y);
    await expect(page.getByRole("dialog", { name: "Manga" })).toBeVisible();
    await page.waitForFunction(() => !window.__room!.enTransition);
    // À aucune image, du doigt posé à la fin du mouvement.
    const vus = await page.evaluate(() => (window as unknown as { vus: (string | null)[] }).vus);
    expect(vus.length).toBeGreaterThan(1);
    expect(new Set(vus)).toEqual(new Set([null]));
    expect(problemes).toEqual([]);
  });
});
