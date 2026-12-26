// Boutons, liens et textes visibles : taille, place et contraste.
import type { Page } from "@playwright/test";

/**
 * Boutons, liens et choix visibles, avec leur place à l'écran. Sans ceux qu'une liste qui défile cache, même en partie :
 * leur place dépend du défilement.
 */
export const commandes = (page: Page) =>
  page.evaluate(() =>
    [...document.querySelectorAll("button, a, label")]
      .filter((e) => e.checkVisibility({ visibilityProperty: true, opacityProperty: true }))
      .filter((e) => {
        const liste = e.closest("[role=dialog] > div")?.getBoundingClientRect();
        const { top, bottom } = e.getBoundingClientRect();
        return !liste || (top >= liste.top && bottom <= liste.bottom);
      })
      .map((e) => {
        const { left, top, right, bottom } = e.getBoundingClientRect();
        return { nom: e.getAttribute("aria-label") ?? e.textContent!.trim(), left, top, right, bottom };
      }),
  );

/**
 * Pire contraste (WCAG) de chaque texte visible sur son fond. Un fond translucide laisse voir la 3D : on prend le pire
 * entre du noir et du blanc derrière lui.
 */
export const contrastes = (page: Page) =>
  page.evaluate(() => {
    const pinceau = new OffscreenCanvas(1, 1).getContext("2d", { willReadFrequently: true })!;
    /** Couleur obtenue en posant ces couches l'une sur l'autre. */
    const poser = (couches: string[]) => {
      pinceau.clearRect(0, 0, 1, 1);
      for (const c of couches) {
        pinceau.fillStyle = c;
        pinceau.fillRect(0, 0, 1, 1);
      }
      return [...pinceau.getImageData(0, 0, 1, 1).data].slice(0, 3);
    };
    const luminance = (rvb: number[]) => {
      const [r, v, b] = rvb.map((c) =>
        c / 255 <= 0.04045 ? c / 255 / 12.92 : ((c / 255 + 0.055) / 1.055) ** 2.4,
      );
      return 0.2126 * r! + 0.7152 * v! + 0.0722 * b!;
    };
    const textes = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const liste: { texte: string; contraste: number }[] = [];
    while (textes.nextNode()) {
      const e = textes.currentNode.parentElement!;
      const texte = textes.currentNode.textContent!.trim();
      if (!texte || !e.checkVisibility({ visibilityProperty: true, opacityProperty: true })) continue;
      // Réservé aux lecteurs d'écran : un pixel.
      if (e.closest("script, noscript") || e.getBoundingClientRect().width <= 1) continue;
      const fonds: string[] = [];
      for (let p: Element | null = e; p; p = p.parentElement)
        fonds.unshift(getComputedStyle(p).backgroundColor);
      const pire = ["#000", "#fff"].map((derriere) => {
        const [a, b] = [
          luminance(poser([derriere, ...fonds, getComputedStyle(e).color])),
          luminance(poser([derriere, ...fonds])),
        ];
        return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      });
      liste.push({ texte, contraste: Math.min(...pire) });
    }
    return liste;
  });
