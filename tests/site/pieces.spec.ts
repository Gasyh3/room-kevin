// Le bureau, et le passage d'une pièce à l'autre.
import { expect as attendre, type Page, test } from "@playwright/test";
import type { SceneDisponible } from "../../src/lib/scenes";
import { SCENES } from "../../src/lib/scenes";
import { ciblesDe, nomZone } from "../../src/lib/vues";
import { imagesPosees } from "../outils/faces";
import { ouvrir } from "../outils/page";
import { lireGlb, noeudGlb } from "../outils/reference";
import { couleurs, PERSONNAGE, type Pixel, relever, zonesGlb } from "../outils/visibles";

const expect = attendre.configure({ timeout: 20_000 });

const bouton = (page: Page, piece: SceneDisponible) =>
  page.getByRole("group", { name: "Pièce" }).getByRole("button", { name: SCENES[piece].nom, exact: true });
const affichee = (page: Page) => page.evaluate(() => window.__room!.piece);
const memoire = (page: Page) => page.evaluate(() => window.__room!.memoire);
const etat = (page: Page) =>
  page.evaluate(() => {
    const { piece, vue, panneau, cibles } = window.__room!;
    return { piece, vue, zone: panneau.zone, cibles };
  });
const avis = (page: Page) => page.locator("div[role=status]");
const annonce = (page: Page) => page.locator("p[role=status]");
const toile = (page: Page) => page.locator("canvas").locator("xpath=ancestor::*[@role='img']");
const milieu = (pixels: readonly Pixel[]) => pixels[Math.floor(pixels.length / 2)]!;

async function attendrePiece(page: Page, piece: SceneDisponible) {
  await page.waitForFunction((p) => window.__room!.piece === p, piece, { timeout: 30_000 });
  // Fondu fini : la pièce répond de nouveau.
  await expect(toile(page)).not.toHaveAttribute("inert");
  await imagesPosees(page);
}
async function passer(page: Page, piece: SceneDisponible) {
  await bouton(page, piece).click();
  await attendrePiece(page, piece);
}
/** Noms des GLB et des images demandés, dans l'ordre. */
function telecharges(page: Page): string[] {
  const liste: string[] = [];
  page.on("request", (r) => {
    const nom = /\/(?:modeles|images\/hobbys)\/([\w-]+)\./.exec(r.url());
    if (nom) liste.push(nom[1]!);
  });
  return liste;
}
/** Retient le GLB du bureau jusqu'à l'appel de la fonction rendue. */
async function retenir(page: Page): Promise<() => void> {
  let liberer = () => {};
  const attente = new Promise<void>((ok) => (liberer = ok));
  await page.route("**/modeles/bureau.*", async (route) => {
    await attente;
    await route.continue();
  });
  return liberer;
}

test("le bureau ne se télécharge qu'à la demande, sans aucun jeu ni pochette ; dix allers-retours ne laissent rien", async ({
  page,
}) => {
  test.setTimeout(180_000);
  const demandes = telecharges(page);
  const { problemes } = await ouvrir(page, "/");
  await imagesPosees(page);
  await page.waitForTimeout(1000);
  expect(demandes).not.toContain("bureau");
  const salon = await memoire(page);
  expect(salon.textures).toBe(36);
  await expect(bouton(page, "salon")).toHaveAttribute("aria-pressed", "true");

  const avant = demandes.length;
  await passer(page, "bureau");
  expect(demandes.slice(avant)).toEqual(["bureau"]);
  const bureau = await memoire(page);
  console.log("mémoire :", JSON.stringify({ salon, bureau }));
  // Le décompte du bureau est plus petit : rien du salon ne reste derrière.
  expect(bureau.textures).toBeLessThan(salon.textures);
  await passer(page, "salon");
  expect(await memoire(page)).toEqual(salon);
  for (let i = 2; i <= 10; i++) {
    await passer(page, "bureau");
    expect(await memoire(page), `bureau, passage ${i}`).toEqual(bureau);
    await passer(page, "salon");
    expect(await memoire(page), `salon, retour ${i}`).toEqual(salon);
  }
  // Le personnage n'est demandé qu'une fois.
  expect(demandes.filter((n) => n === "personnage")).toHaveLength(1);
  expect(problemes).toEqual([]);
});

test("passage : ensemble, panneau fermé, personnage à l'apparition ; flèches et Échap dans la nouvelle pièce", async ({
  page,
}) => {
  const { problemes } = await ouvrir(page, "/?vue=manga");
  await page.getByRole("button", { name: "Découvrir", exact: true }).click();
  await passer(page, "bureau");
  expect(await etat(page)).toEqual({
    piece: "bureau",
    vue: "ensemble",
    zone: null,
    cibles: ciblesDe("bureau"),
  });
  await expect(bouton(page, "bureau")).toHaveAttribute("aria-pressed", "true");
  await expect(bouton(page, "salon")).toHaveAttribute("aria-pressed", "false");
  await expect(toile(page)).toHaveAccessibleName("Le bureau de Kévin, avec son personnage");
  const [x, , z] = noeudGlb(await lireGlb("bureau"), "bureau__wp_apparition").getWorldTranslation();
  const { position } = await page.evaluate(() => window.__room!.mesurer().racine);
  expect(position[0]).toBeCloseTo(x, 4);
  expect(position[2]).toBeCloseTo(z, 4);

  const vue = async () => (await etat(page)).vue;
  for (const attendue of [...ciblesDe("bureau"), "projets"]) {
    await page.keyboard.press("ArrowRight");
    expect(await vue()).toBe(attendue);
  }
  await page.keyboard.press("ArrowLeft");
  expect(await vue()).toBe("competences");
  await page.getByRole("button", { name: "Découvrir", exact: true }).click();
  expect((await etat(page)).zone).toBe("competences");
  await page.keyboard.press("Escape");
  expect(await etat(page)).toMatchObject({ vue: "competences", zone: null });
  await page.keyboard.press("Escape");
  expect(await vue()).toBe("ensemble");

  await passer(page, "salon");
  expect(await etat(page)).toMatchObject({ vue: "ensemble", zone: null, cibles: ciblesDe("salon") });
  expect(problemes).toEqual([]);
});

test("fondu : la 3D s'efface vers le ciel de la page, jamais vers du blanc, et l'ancienne pièce reste jusque-là", async ({
  page,
}) => {
  const { problemes } = await ouvrir(page, "/", "23:00");
  await imagesPosees(page);
  const liberer = await retenir(page);
  await bouton(page, "bureau").click();
  // Pendant le chargement, le salon reste là, entier et utilisable.
  await expect(avis(page)).toHaveText("Chargement du bureau…");
  await page.waitForTimeout(500);
  await expect(toile(page)).toHaveCSS("opacity", "1");
  expect(await affichee(page)).toBe("salon");
  await page.evaluate(() => {
    const releves: { opacite: number; piece: string }[] = [];
    Object.assign(window, { releves });
    const image = document.querySelector("canvas")!.closest("[role=img]")!;
    const relever = () => {
      releves.push({ opacite: Number(getComputedStyle(image).opacity), piece: window.__room!.piece });
      requestAnimationFrame(relever);
    };
    relever();
  });
  liberer();
  await attendrePiece(page, "bureau");
  await expect(toile(page)).toHaveCSS("opacity", "1");
  await expect(avis(page)).toBeEmpty();
  const releves = await page.evaluate(
    () => (window as unknown as { releves: { opacite: number; piece: string }[] }).releves,
  );
  // Le changement se fait une fois la 3D effacée.
  const passage = releves.findIndex((r) => r.piece === "bureau");
  expect(passage).toBeGreaterThan(0);
  expect(releves[passage - 1]!.opacite).toBeLessThan(0.05);
  // Derrière la 3D : le ciel de la nuit.
  const fond = await page.evaluate(() => {
    const image = document.querySelector("canvas")!.closest("[role=img]")!;
    for (let e = image.parentElement; e; e = e.parentElement) {
      const { backgroundColor } = getComputedStyle(e);
      if (backgroundColor !== "rgba(0, 0, 0, 0)") return backgroundColor;
    }
    return "aucun";
  });
  const [r, v, b] = /(\d+), (\d+), (\d+)/.exec(fond)!.slice(1).map(Number) as [number, number, number];
  expect(Math.max(r, v, b), fond).toBeLessThan(80);
  expect(problemes).toEqual([]);
});

test("clics rapides : seul le dernier choix s'affiche", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/");
  await imagesPosees(page);
  const avant = await memoire(page);
  // Bureau puis salon, avant que le bureau n'arrive : on ne quitte jamais le salon.
  const liberer = await retenir(page);
  await bouton(page, "bureau").click();
  await expect(avis(page)).toHaveText("Chargement du bureau…");
  await bouton(page, "salon").click();
  await expect(bouton(page, "salon")).toHaveAttribute("aria-pressed", "true");
  await expect(avis(page)).toBeEmpty();
  await page.evaluate(() => {
    const vues = new Set<string>();
    Object.assign(window, { vues });
    const relever = () => {
      vues.add(window.__room!.piece);
      requestAnimationFrame(relever);
    };
    relever();
  });
  liberer();
  await page.waitForTimeout(3000);
  expect(await page.evaluate(() => [...(window as unknown as { vues: Set<string> }).vues])).toEqual([
    "salon",
  ]);
  await expect(toile(page)).toHaveCSS("opacity", "1");
  expect(await memoire(page)).toEqual(avant);

  // Cinq clics d'affilée, dans la même image : le dernier gagne.
  await page.evaluate(() => {
    const [salon, bureau] = document.querySelectorAll<HTMLElement>("[aria-label='Pièce'] button");
    for (const b of [bureau, salon, bureau, salon, bureau]) b!.click();
  });
  await attendrePiece(page, "bureau");
  await expect(bouton(page, "bureau")).toHaveAttribute("aria-pressed", "true");

  // Un choix pendant le fondu, puis un autre après : toujours le dernier.
  await bouton(page, "salon").click();
  await page.waitForTimeout(400);
  await bouton(page, "bureau").click();
  await page.waitForTimeout(150);
  await bouton(page, "salon").click();
  await attendrePiece(page, "salon");
  await page.waitForTimeout(1000);
  expect(await affichee(page)).toBe("salon");
  await expect(toile(page)).toHaveCSS("opacity", "1");
  expect(await memoire(page)).toEqual(avant);
  expect(problemes).toEqual([]);
});

test("GLB en échec : on reste au salon, avec un message court ; un nouvel essai réussit", async ({
  page,
}) => {
  const { problemes } = await ouvrir(page, "/?vue=musique");
  await imagesPosees(page);
  const avant = await memoire(page);
  await page.route("**/modeles/bureau.*", (route) => route.fulfill({ status: 404 }));
  await bouton(page, "bureau").click();
  await expect(avis(page)).toHaveText("Le bureau n'a pas pu être chargé.");
  await expect(bouton(page, "salon")).toHaveAttribute("aria-pressed", "true");
  await expect(toile(page)).toHaveCSS("opacity", "1");
  expect(await etat(page)).toMatchObject({ piece: "salon", vue: "musique" });
  expect(await memoire(page)).toEqual(avant);
  // Le salon répond toujours.
  await page.keyboard.press("ArrowRight");
  expect((await etat(page)).vue).toBe("jeux_video");
  // Seules erreurs : celles du fichier refusé.
  expect(problemes.length).toBeGreaterThan(0);
  expect(problemes.filter((p) => !/404|bureau/.test(p))).toEqual([]);

  await page.unroute("**/modeles/bureau.*");
  await passer(page, "bureau");
  await expect(avis(page)).toBeEmpty();
});

test.describe("mouvement réduit", () => {
  test.use({ contextOptions: { reducedMotion: "reduce" } });
  test("changement instantané : jamais de voile, personnage déjà à sa place", async ({ page }) => {
    const { problemes } = await ouvrir(page, "/");
    await imagesPosees(page);
    await page.evaluate(() => {
      const opacites = new Set<string>();
      Object.assign(window, { opacites });
      const image = document.querySelector("canvas")!.closest("[role=img]")!;
      const relever = () => {
        opacites.add(getComputedStyle(image).opacity);
        requestAnimationFrame(relever);
      };
      relever();
    });
    await passer(page, "bureau");
    await page.keyboard.press("ArrowRight");
    await expect(annonce(page)).toHaveText("Le personnage est devant les écrans.");
    await passer(page, "salon");
    expect(await page.evaluate(() => [...(window as unknown as { opacites: Set<string> }).opacites])).toEqual(
      ["1"],
    );
    expect(problemes).toEqual([]);
  });
});

for (const [adresse, piece, vue, clip] of [
  ["/?piece=bureau", "bureau", "ensemble", "attente"],
  ["/?piece=bureau&vue=diplomes", "bureau", "diplomes", "attente"],
  // Une zone du salon n'existe pas au bureau, ni l'inverse.
  ["/?piece=bureau&vue=manga", "bureau", "ensemble", "attente"],
  ["/?vue=projets", "salon", "ensemble", "attente"],
  ["/?piece=grenier&vue=manga", "salon", "manga", "attente"],
  ["/?piece=bureau&clip=lire", "salon", "ensemble", "lire"],
] as const)
  test(`adresse ${adresse}`, async ({ page }) => {
    const demandes = telecharges(page);
    const { problemes } = await ouvrir(page, adresse);
    expect(await etat(page)).toMatchObject({ piece, vue, cibles: ciblesDe(piece) });
    expect(await page.evaluate(() => window.__room!.clip)).toBe(clip);
    await expect(bouton(page, piece)).toHaveAttribute("aria-pressed", "true");
    // L'autre pièce n'est pas téléchargée.
    expect(demandes).not.toContain(piece === "salon" ? "bureau" : "salon");
    expect(problemes).toEqual([]);
  });

test("zones du bureau : un clic ouvre « Contenu à venir. », il marche au point et s'y tourne", async ({
  page,
}) => {
  await page.setViewportSize({ width: 960, height: 540 });
  const { problemes } = await ouvrir(page, "/?piece=bureau");
  await page.evaluate(() => window.__room!.figer(0));
  const { zones, pixelsDe } = await relever(page, "bureau");
  const glb = await lireGlb("bureau");
  expect(zones.map((z) => z.cible).sort()).toEqual([...ciblesDe("bureau")].sort());
  for (const [cible, point, phrase] of [
    ["projets", "bureau", "Le personnage est devant les écrans."],
    ["diplomes", "diplomes", "Le personnage est devant les diplômes."],
    ["competences", "competences", "Le personnage est devant le panneau des compétences."],
  ] as const) {
    await page.waitForFunction(() => window.__room!.vue === "ensemble" && !window.__room!.enTransition);
    const { x, y } = milieu(pixelsDe(zones.find((z) => z.cible === cible)!.noeuds, 4, 1));
    await page.mouse.click(x, y);
    // Tout de suite : le personnage est encore figé à l'apparition.
    expect(await etat(page)).toMatchObject({ vue: cible, zone: cible });
    const panneau = page.getByRole("dialog", { name: nomZone(cible as never) });
    await expect(panneau).toBeVisible();
    await expect(panneau).toContainText("Contenu à venir.");
    await page.evaluate(() => window.__room!.figer(25));
    const wp = noeudGlb(glb, `bureau__wp_${point}`);
    const { position, rotationYDeg } = await page.evaluate(() => window.__room!.mesurer().racine);
    const [px, , pz] = wp.getWorldTranslation();
    expect(Math.hypot(position[0] - px, position[2] - pz), cible).toBeLessThan(0.001);
    const ecart = (rotationYDeg - (wp.getExtras().rotation_y_deg as number)) * (Math.PI / 180);
    expect(Math.cos(ecart), cible).toBeGreaterThan(0.99999);
    expect(await page.evaluate(() => window.__room!.personnage)).toMatchObject({
      zone: cible,
      clip: "attente",
      arrive: true,
    });
    await page.evaluate(() => window.__room!.figer(null));
    await expect(annonce(page)).toHaveText(phrase);
    await page.evaluate(() => window.__room!.figer(0));
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
    await page.mouse.move(3, 200);
  }
  expect(problemes).toEqual([]);
});

test("vue Projets : debout devant le bureau, il laisse voir les écrans", async ({ page }) => {
  await page.setViewportSize({ width: 960, height: 540 });
  const { problemes } = await ouvrir(page, "/?piece=bureau&vue=projets");
  const ECRANS = zonesGlb(await lireGlb("bureau"))
    .find((z) => z.cible === "projets")!
    .noeuds.filter((n) => n.includes("ecran"));
  expect(ECRANS.length).toBeGreaterThan(0);
  await page.evaluate(() => window.__room!.figer(25));
  for (const panneau of [false, true]) {
    if (panneau) await page.getByRole("button", { name: "Découvrir", exact: true }).click();
    await page.waitForFunction(() => !window.__room!.enTransition);
    const { vuA } = await relever(page, "bureau");
    const [vus, caches] = [[] as Pixel[], [] as Pixel[]];
    for (let y = 1.5; y < 540; y += 3)
      for (let x = 1.5; x < 960; x += 3) {
        if (!ECRANS.includes(vuA({ x, y }, [PERSONNAGE]) ?? "")) continue;
        // Sa boîte englobante, plus grande que lui : la part mesurée est un maximum.
        (vuA({ x, y }) === PERSONNAGE ? caches : vus).push({ x, y });
      }
    const part = caches.length / (vus.length + caches.length);
    console.log(
      `écrans cachés, panneau ${panneau ? "ouvert" : "fermé"} : ${(100 * part).toFixed(1)} % au plus (${vus.length + caches.length} points)`,
    );
    expect(vus.length + caches.length).toBeGreaterThan(200);
    expect(part).toBeLessThan(0.25);
  }
  expect(problemes).toEqual([]);
});

/** Nœuds qui émettent de la lumière dans le modèle, parmi ceux des zones. */
async function allumes(noeuds: readonly string[]) {
  const glb = await lireGlb("bureau");
  return noeuds.filter((nom) =>
    noeudGlb(glb, nom)
      .getMesh()!
      .listPrimitives()
      .some((p) =>
        p
          .getMaterial()!
          .getEmissiveFactor()
          .some((c) => c > 0),
      ),
  );
}

for (const [ambiance, heure] of [
  ["jour", "12:00"],
  ["nuit", "23:00"],
] as const)
  test(`survol au bureau, ${ambiance} : la zone s'éclaire, écrans et tour gardent leur lumière, aucun jeu à l'écran`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 720 });
    const demandes = telecharges(page);
    const { problemes } = await ouvrir(page, "/?piece=bureau", heure);
    await page.evaluate(() => window.__room!.figer(0));
    await imagesPosees(page);
    const { zones, pixelsDe } = await relever(page, "bureau");
    const brillants = await allumes(zones.flatMap((z) => z.noeuds));
    // Le contrôle n'est pas vide : les deux écrans au moins.
    expect(brillants.filter((n) => n.includes("ecran")).length).toBeGreaterThanOrEqual(2);
    const releves = zones.flatMap(({ cible, noeuds }) =>
      noeuds
        .map((noeud) => ({ cible, noeud, pixels: pixelsDe([noeud], 3, 1) }))
        .filter(({ pixels }) => pixels.length > 0),
    );
    const points = releves.flatMap((r) => r.pixels);
    const poser = async (survol: string | null) => {
      await page.waitForFunction((s) => window.__room!.survol === s, survol);
      // Transition de 0,18 s, puis deux captures identiques.
      await page.waitForTimeout(400);
      let avant = await couleurs(page, points);
      for (let i = 0; i < 20; i++) {
        const apres = await couleurs(page, points);
        if (JSON.stringify(apres) === JSON.stringify(avant)) return apres;
        avant = apres;
      }
      throw new Error("L'image ne se stabilise pas");
    };
    await page.mouse.move(3, 300);
    const repos = await poser(null);
    const clair = (c: number[]) => c[0]! + c[1]! + c[2]!;
    for (const { cible } of zones) {
      const vise = releves
        .filter((r) => r.cible === cible)
        .sort((a, b) => b.pixels.length - a.pixels.length)[0]!;
      const { x, y } = milieu(vise.pixels);
      await page.mouse.move(x, y);
      const eclaire = await poser(cible);
      let i = 0;
      for (const r of releves) {
        const ecarts = r.pixels.map(() => clair(eclaire[i]!) - clair(repos[i++]!)).sort((a, b) => a - b);
        const [min, mediane, max] = [ecarts[0]!, ecarts[ecarts.length >> 1]!, ecarts.at(-1)!];
        if (r.cible !== cible) {
          expect(Math.max(-min, max), `${r.noeud} pendant ${cible}`).toBe(0);
          continue;
        }
        const brille = brillants.includes(r.noeud);
        console.log(
          `${ambiance} · ${cible} · ${r.noeud}${brille ? " (allumé)" : ""} : ${min} / ${mediane} / ${max}`,
        );
        // Rien ne s'éteint ; ce qui ne brille pas s'éclaire.
        expect(min, r.noeud).toBeGreaterThanOrEqual(-3);
        if (!brille) expect(mediane, r.noeud).toBeGreaterThan(15);
      }
    }
    await page.mouse.move(3, 300);
    expect(await poser(null)).toEqual(repos);

    // Plus long que la durée d'un jeu à la télé du salon : les moniteurs gardent leur image.
    await page.evaluate(() => window.__room!.figer(null));
    await page.waitForTimeout(5000);
    await page.evaluate(() => window.__room!.figer(0));
    expect(await poser(null)).toEqual(repos);
    expect(await page.evaluate(() => window.__room!.images)).toEqual({
      pretes: true,
      pochettes: {},
      jeu: null,
    });
    expect(demandes.sort()).toEqual(["bureau", "personnage"]);
    expect(problemes).toEqual([]);
  });

test("clavier : le sélecteur vient avant Ambiance, garde le focus, et l'état s'annonce", async ({ page }) => {
  const { problemes } = await ouvrir(page, "/");
  await imagesPosees(page);
  const liberer = await retenir(page);
  await bouton(page, "salon").focus();
  await page.keyboard.press("Tab");
  await expect(bouton(page, "bureau")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(avis(page)).toHaveText("Chargement du bureau…");
  // Le bouton dit déjà le choix ; le message dit que la pièce arrive.
  await expect(bouton(page, "bureau")).toHaveAttribute("aria-pressed", "true");
  liberer();
  await attendrePiece(page, "bureau");
  await expect(bouton(page, "bureau")).toBeFocused();
  await expect(avis(page)).toBeEmpty();
  await expect(page.locator("nav p[aria-live=polite]")).toHaveText("Bureau, vue d'ensemble");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Ambiance", exact: true })).toBeFocused();
  expect(problemes).toEqual([]);
});

test("ambiance changée au salon pendant le chargement : le bureau arrive dans la bonne lumière", async ({
  page,
}) => {
  const { problemes } = await ouvrir(page, "/");
  await imagesPosees(page);
  await page.getByRole("button", { name: "Ambiance", exact: true }).click();
  const liberer = await retenir(page);
  await bouton(page, "bureau").click();
  await page.locator("fieldset label", { hasText: "Nuit" }).click();
  liberer();
  await attendrePiece(page, "bureau");
  await expect
    .poll(() => page.evaluate(() => window.__room!.ambiance))
    .toMatchObject({ nom: "nuit", enTransition: false, rideaux: 1 });
  expect(problemes).toEqual([]);
});

test("barre étroite : le nom de chaque zone ne touche aucun bouton", async ({ page }) => {
  for (const piece of ["salon", "bureau"] as const) {
    await page.setViewportSize({ width: 480, height: 270 });
    const { problemes } = piece === "salon" ? await ouvrir(page, "/") : { problemes: [] as string[] };
    if (piece === "bureau") await passer(page, "bureau");
    await page.evaluate(() => window.__room!.figer(0));
    for (const cible of ciblesDe(piece)) {
      await page.keyboard.press("ArrowRight");
      for (const width of [320, 360, 375, 390, 480, 640]) {
        await page.setViewportSize({ width, height: 400 });
        const { ecart, deborde } = await page.evaluate(() => {
          const nav = document.querySelector("nav")!;
          const zone = document.createRange();
          zone.selectNodeContents(nav.querySelector("p")!);
          const nom = zone.getBoundingClientRect();
          // Les flèches : le dessin, pas la surface de 44 px autour.
          const ecarts = [...nav.querySelectorAll("button > span[aria-hidden]")].map((s) => {
            const f = s.getBoundingClientRect();
            return Math.max(f.left - nom.right, nom.left - f.right);
          });
          const places = [...nav.querySelectorAll("button")].map((b) => b.getBoundingClientRect());
          return {
            ecart: Math.min(...ecarts),
            deborde: places.some((p) => p.left < 0 || p.right > innerWidth || p.bottom > innerHeight),
          };
        });
        expect(ecart, `${cible} à ${width} px`).toBeGreaterThanOrEqual(3);
        expect(deborde, `${cible} à ${width} px`).toBe(false);
      }
    }
    expect(problemes).toEqual([]);
  }
});
