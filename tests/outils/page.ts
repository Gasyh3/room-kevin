import { expect, type Page } from "@playwright/test";

/**
 * Règle l'horloge de la page : elle marque `heure` (« HH:MM » ou « HH:MM:SS »), puis avance normalement. Avant
 * l'ouverture, ou pendant la visite. Seule `Date` change : durées, minuteries et animations restent réelles.
 */
export async function reglerHeure(page: Page, heure: string) {
  const regler = (heure: string) => {
    type Horloge = Window & { vraieDate?: DateConstructor };
    const VraieDate = ((window as Horloge).vraieDate ??= Date);
    const [h, m, s = 0] = heure.split(":").map(Number);
    const decalage = new VraieDate().setHours(h!, m, s, 0) - VraieDate.now();
    window.Date = class extends VraieDate {
      constructor(...valeurs: [] | [number]) {
        super(...((valeurs.length > 0 ? valeurs : [VraieDate.now() + decalage]) as [number]));
      }
      static override now() {
        return VraieDate.now() + decalage;
      }
    } as DateConstructor;
  };
  if (page.url() === "about:blank") await page.addInitScript(regler, heure);
  else await page.evaluate(regler, heure);
}

/** Relève erreurs, violations de CSP et requêtes externes. À appeler avant l'ouverture. */
export async function surveiller(page: Page): Promise<string[]> {
  const problemes: string[] = [];
  page.on("pageerror", (e) => problemes.push(`exception : ${e.message}`));
  page.on("console", (m) => {
    if (m.type() === "error") problemes.push(`console : ${m.text()}`);
  });
  page.on("request", (r) => {
    const url = new URL(r.url());
    // « blob: » et « data: » ne sortent pas du navigateur.
    if (url.protocol.startsWith("http") && url.hostname !== "localhost")
      problemes.push(`requête externe : ${url}`);
  });
  await page.exposeFunction("signalerCsp", (texte: string) => problemes.push(`CSP : ${texte}`));
  await page.addInitScript(() => {
    document.addEventListener("securitypolicyviolation", (e) => {
      const signaler = (window as unknown as { signalerCsp: (t: string) => void }).signalerCsp;
      signaler(`${e.violatedDirective} ${e.blockedURI}`);
    });
  });
  return problemes;
}

/** Ouvre une adresse du site à cette heure (midi sauf demande), surveille la page et attend la scène. */
export async function ouvrir(page: Page, adresse: string, heure = "12:00") {
  const problemes = await surveiller(page);
  await reglerHeure(page, heure);
  const reponse = await page.goto(adresse);
  expect(reponse?.status()).toBe(200);
  await page.waitForFunction(() => window.__room?.pret, null, { timeout: 60_000 });
  return { problemes, reponse: reponse! };
}
