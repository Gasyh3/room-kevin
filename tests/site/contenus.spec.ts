import { expect as attendre, type Page, test } from "@playwright/test";
import { imagesPosees } from "../outils/faces";
import { ouvrir } from "../outils/page";
import { IMAGES, LIENS, lignes, TEXTES } from "../outils/textes";

// Rendu logiciel : une seule image peut bloquer la page plus de 5 s, le délai par défaut.
const expect = attendre.configure({ timeout: 20_000 });

const CIBLES = Object.keys(TEXTES);
const nomImage = (url: string) => /\/images\/hobbys\/(.+)\.webp$/.exec(url)?.[1];

async function preparer(page: Page, adresse: string) {
  // Relevé avant l'ouverture du site : aucune demande ne peut échapper.
  const demandes: string[] = [];
  page.on("request", (r) => {
    if (r.resourceType() === "image" && r.url().startsWith("http"))
      demandes.push(nomImage(r.url()) ?? r.url());
  });
  const { problemes, reponse } = await ouvrir(page, adresse);
  await page.evaluate(() => window.__room!.figer(0));
  return { problemes, reponse, demandes: () => demandes.filter((d) => !d.includes("icon")) };
}
const zoneDefilante = (page: Page) => page.locator("[role=dialog] > div");
const decouvrir = (page: Page) => page.getByRole("button", { name: "Découvrir", exact: true }).click();
const defilement = (page: Page) => zoneDefilante(page).evaluate((d) => d.scrollTop);
const reste = (page: Page) =>
  zoneDefilante(page).evaluate((d) => d.scrollHeight - d.clientHeight - d.scrollTop);

/** Lignes de texte affichées, dans l'ordre de la page. */
const textes = (page: Page) =>
  zoneDefilante(page).evaluate((d) => [...d.querySelectorAll("h3, p")].map((e) => e.textContent));

/** Attend que toutes les images de la zone ouverte soient lues. */
const imagesPretes = (page: Page) =>
  expect
    .poll(() =>
      zoneDefilante(page).evaluate((d) =>
        [...d.querySelectorAll("img")].every((i) => i.complete && i.naturalWidth > 0),
      ),
    )
    .toBe(true);

/** Attend la fin du glissement du panneau. */
const pose = (page: Page) =>
  page.locator("[role=dialog]").evaluate((p) => Promise.all(p.getAnimations().map((a) => a.finished)));

test("flèches : chaque zone montre ses textes, dans une vraie liste", async ({ page }) => {
  const { problemes } = await preparer(page, "/?vue=jeux_video");
  await decouvrir(page);
  for (const cible of CIBLES) {
    await expect.poll(() => textes(page)).toEqual(lignes(cible));
    await expect(page.getByRole("dialog").getByRole("listitem")).toHaveCount(TEXTES[cible]!.length);
    await page.keyboard.press("ArrowRight");
  }
  expect(problemes).toEqual([]);
});

test("liens : page officielle des titres vérifiés, dans un autre onglet, et droits sous chaque liste", async ({
  page,
}) => {
  const { problemes } = await preparer(page, "/?vue=jeux_video");
  await decouvrir(page);
  for (const cible of CIBLES) {
    await expect.poll(() => textes(page)).toEqual(lignes(cible));
    const liens = await zoneDefilante(page).evaluate((d) =>
      [...d.querySelectorAll("a")].map((a) => {
        const { width, height } = a.getBoundingClientRect();
        return {
          adresse: a.getAttribute("href"),
          onglet: a.target,
          rel: a.rel,
          texte: a.textContent,
          cote: Math.min(width, height),
        };
      }),
    );
    expect(liens.map((l) => l.adresse)).toEqual([...LIENS[cible]!, "/mentions"]);
    for (const [i, { cote, onglet, rel, texte }] of liens.entries()) {
      expect(cote, texte!).toBeGreaterThanOrEqual(44);
      if (i === liens.length - 1) continue;
      expect([onglet, rel]).toEqual(["_blank", "noopener noreferrer"]);
      expect(texte).toBe(`Page officielle de ${TEXTES[cible]![i]![0]}, dans un nouvel onglet`);
    }
    await page.keyboard.press("ArrowRight");
  }
  expect(problemes).toEqual([]);
});

test("images : celles des faces à l'affichage, puis seulement celles de la zone ouverte", async ({
  page,
}) => {
  const { problemes, reponse, demandes } = await preparer(page, "/?vue=manga");
  expect(await reponse.text()).not.toMatch(/<[^>]+\sstyle=|images\/hobbys/);
  // Toutes les vues, panneau fermé : il reste dans la page, mais ne demande rien.
  for (let i = 0; i < CIBLES.length; i++) {
    await page.keyboard.press("ArrowRight");
    await page.waitForTimeout(200);
  }
  expect(await page.evaluate(() => window.__room!.vue)).toBe("manga");
  await expect(page.locator("img")).toHaveCount(0);
  // Les trois pochettes et les quatre jeux de la télé, une fois chacun ; aucun manga.
  await imagesPosees(page);
  const attendues = [...IMAGES.musique!, ...IMAGES.jeux_video!];
  expect(demandes().sort()).toEqual([...attendues].sort());

  await decouvrir(page);
  for (const cible of ["manga", "musique", "jeux_video"]) {
    await expect.poll(() => textes(page)).toEqual(lignes(cible));
    await expect(page.locator("img")).toHaveCount(IMAGES[cible]!.length);
    await imagesPretes(page);
    await page.waitForTimeout(300);
    attendues.push(...IMAGES[cible]!);
    // Sans les doublons : le navigateur peut redemander, ou non, une image déjà posée sur une face.
    expect([...new Set(demandes())].sort()).toEqual([...new Set(attendues)].sort());
    await page.keyboard.press("ArrowRight");
  }
  expect(problemes).toEqual([]);
});

test("images en retard : leur place est réservée, rien ne bouge à leur arrivée", async ({ page }) => {
  let liberer = () => {};
  const attente = new Promise<void>((ok) => (liberer = ok));
  await page.route("**/images/hobbys/*", async (route) => {
    await attente;
    await route.continue();
  });
  const { problemes } = await preparer(page, "/?vue=manga");
  await decouvrir(page);
  await pose(page);
  const places = () =>
    zoneDefilante(page).evaluate((d) =>
      [...d.querySelectorAll("img, h3, p")].map((e) => {
        const { x, y, width, height } = e.getBoundingClientRect();
        return [x, y, width, height].map((v) => Math.round(v * 10) / 10);
      }),
    );
  const avant = await places();
  expect(
    await page
      .locator("img")
      .first()
      .evaluate((i: HTMLImageElement) => i.naturalWidth),
  ).toBe(0);
  liberer();
  await imagesPretes(page);
  expect(await places()).toEqual(avant);
  expect(problemes).toEqual([]);
});

test.describe("390 × 844, au doigt", () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });

  test("défilement jusqu'à la dernière fiche au doigt, à la molette et au clavier", async ({ page }) => {
    const { problemes } = await preparer(page, "/?vue=jeux_video");
    await decouvrir(page);
    await imagesPretes(page);
    await pose(page);
    const boite = (await zoneDefilante(page).boundingBox())!;
    const [x, y] = [boite.x + boite.width / 2, boite.y + boite.height / 2];
    const cdp = await page.context().newCDPSession(page);
    const toucher = (type: "touchStart" | "touchMove" | "touchEnd", hauteur?: number) =>
      cdp.send("Input.dispatchTouchEvent", {
        type,
        touchPoints: hauteur === undefined ? [] : [{ x, y: hauteur }],
      });
    const moyens: Record<string, () => Promise<unknown>> = {
      // Trois balayages vers le haut, le doigt suivi point par point.
      doigt: async () => {
        for (let n = 0; n < 3; n++) {
          await toucher("touchStart", boite.y + boite.height - 20);
          for (let dy = 40; dy < boite.height; dy += 20)
            await toucher("touchMove", boite.y + boite.height - dy);
          await toucher("touchEnd");
          await page.waitForTimeout(300);
        }
      },
      molette: async () => {
        await page.mouse.move(x, y);
        await page.mouse.wheel(0, 2000);
      },
      clavier: async () => {
        // Du titre : « Fermer », puis la liste.
        await page.locator("[role=dialog] h2").focus();
        await page.keyboard.press("Tab");
        await page.keyboard.press("Tab");
        await expect(zoneDefilante(page)).toBeFocused();
        await page.keyboard.press("End");
      },
    };
    for (const [nom, defiler] of Object.entries(moyens)) {
      await zoneDefilante(page).evaluate((d) => (d.scrollTop = 0));
      expect(await reste(page), nom).toBeGreaterThan(100);
      await defiler();
      await expect.poll(() => reste(page), { message: nom }).toBeLessThan(2);
      await expect(page.getByRole("heading", { name: "NBA 2K27" })).toBeInViewport({ ratio: 1 });
    }
    expect(problemes).toEqual([]);
  });

  test("changer de zone, panneau ouvert, remet en haut et garde le focus de la liste", async ({ page }) => {
    const { problemes } = await preparer(page, "/?vue=jeux_video");
    await decouvrir(page);
    await zoneDefilante(page).focus();
    for (const cible of ["manga", "musique"]) {
      await zoneDefilante(page).evaluate((d) => (d.scrollTop = 120));
      expect(await defilement(page)).toBe(120);
      await page.keyboard.press("ArrowRight");
      await expect.poll(() => textes(page)).toEqual(lignes(cible));
      expect(await defilement(page)).toBe(0);
      await expect(zoneDefilante(page)).toBeFocused();
    }
    expect(problemes).toEqual([]);
  });
});

for (const [width, height] of [
  [1920, 1080],
  [1024, 768],
  [768, 1024],
  [390, 844],
  [375, 667],
  [320, 568],
] as const) {
  test(`${width} × ${height} : rien ne déborde, images entières, premier titre lisible sans défiler`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height });
    const { problemes } = await preparer(page, "/?vue=jeux_video");
    await decouvrir(page);
    for (const cible of CIBLES) {
      await expect.poll(() => textes(page)).toEqual(lignes(cible));
      await imagesPretes(page);
      await pose(page);
      const releve = await zoneDefilante(page).evaluate((d) => {
        const place = (e: Element) => {
          const { left, right, top, bottom } = e.getBoundingClientRect();
          return { left, right, top, bottom };
        };
        return {
          page: document.documentElement.scrollWidth - window.innerWidth,
          large: d.scrollWidth - d.clientWidth,
          cadre: place(d),
          elements: [...d.querySelectorAll("img, h3, p")].map((e) => ({
            ...place(e),
            coupe: e.scrollWidth - e.clientWidth,
          })),
          fiches: [...d.querySelectorAll("li")].map((li) => ({
            ...place(li),
            texte: place(li.querySelector("div")!),
          })),
          images: [...d.querySelectorAll("img")].map((i) => ({
            largeur: i.clientWidth,
            hauteur: i.clientHeight,
            naturelle: [i.naturalWidth, i.naturalHeight] as const,
          })),
        };
      });
      const { cadre, fiches, images } = releve;
      expect(releve.page).toBeLessThanOrEqual(0);
      expect(releve.large).toBe(0);
      for (const e of releve.elements) {
        expect(e.left).toBeGreaterThanOrEqual(cadre.left);
        expect(e.right).toBeLessThanOrEqual(cadre.right);
        expect(e.coupe).toBeLessThanOrEqual(0);
      }
      for (const { largeur, hauteur, naturelle } of images) {
        expect(largeur).toBeLessThanOrEqual(naturelle[0]);
        // Un pixel d'arrondi au plus.
        expect(Math.abs(hauteur - (largeur * naturelle[1]) / naturelle[0])).toBeLessThanOrEqual(1);
      }
      if (fiches.length > 0) {
        const suivante = cadre.bottom - fiches[1]!.top;
        console.log(
          `${width}x${height} ${cible} : images ${images.map((i) => `${i.largeur}×${i.hauteur}`).join(" ")}, texte 1 à ${(cadre.bottom - fiches[0]!.texte.bottom).toFixed(0)} px du bas, fiche 2 visible sur ${suivante.toFixed(0)} px`,
        );
        expect(fiches[0]!.texte.bottom).toBeLessThanOrEqual(cadre.bottom);
        expect(suivante).toBeGreaterThan(8);
      }
      await page.keyboard.press("ArrowRight");
    }
    expect(problemes).toEqual([]);
  });
}
