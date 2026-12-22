import { expect, type Page } from "@playwright/test";

/** Ouvre une adresse du site, attend la scène, et relève erreurs, violations de CSP et requêtes externes. */
export async function ouvrir(page: Page, adresse: string) {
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
  const reponse = await page.goto(adresse);
  expect(reponse?.status()).toBe(200);
  await page.waitForFunction(() => window.__room?.pret, null, { timeout: 60_000 });
  return { problemes, reponse: reponse! };
}
