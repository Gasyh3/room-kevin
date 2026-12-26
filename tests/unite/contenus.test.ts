import { readdirSync, readFileSync } from "node:fs";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { Contenu, Fiche } from "@/lib/contenus";
import { HOBBYS, type Titre } from "@/lib/hobbys";
import { type Cible, CIBLES, nomZone } from "@/lib/vues";
import { VersionTexte } from "@/components/VersionTexte";
import { zonesGlb } from "../outils/visibles";
import { lireGlb } from "../outils/reference";
import { LIENS, lignes, TEXTES } from "../outils/textes";

const cibles = Object.keys(HOBBYS) as Cible[];
const tous: Titre[] = cibles.flatMap((c) => [...HOBBYS[c]]);
const fiche = (titre: Titre) =>
  renderToStaticMarkup(createElement(Fiche, { titre, presentation: "vignette" }));

/** Largeur et hauteur écrites dans un WebP avec pertes. */
function tailleWebp(octets: Buffer) {
  expect(octets.toString("latin1", 8, 16)).toBe("WEBPVP8 ");
  return { largeur: octets.readUInt16LE(26) & 0x3fff, hauteur: octets.readUInt16LE(28) & 0x3fff };
}

describe("contenu des panneaux", () => {
  it("chaque cible du salon a son contenu", async () => {
    const zones = zonesGlb(await lireGlb("salon")).map((z) => z.cible);
    expect([...cibles].sort()).toEqual(zones.sort());
    for (const cible of cibles) {
      const html = renderToStaticMarkup(createElement(Contenu, { cible }));
      for (const ligne of lignes(cible)) expect(html).toContain(`>${ligne}<`);
      const liens = [...html.matchAll(/<a href="([^"]*)"/g)].map((m) => m[1]);
      expect(liens).toEqual([...LIENS[cible]!, "/mentions"]);
      expect(html).not.toContain("ayants droit");
      expect(html).not.toContain("style=");
    }
  });
  it("version texte : toutes les zones dans l'ordre de la navigation, tous les titres, aucune image", () => {
    const html = renderToStaticMarkup(createElement(VersionTexte));
    const attendu = CIBLES.flatMap((c) => [nomZone(c), ...lignes(c)]);
    const textes = [...html.matchAll(/<(?:h2|h3|p)[^>]*>([^<]*)</g)].map((m) => m[1]);
    expect(textes.slice(1)).toEqual(attendu);
    expect(tous.every((t) => textes.includes(t.titre))).toBe(true);
    expect(html).not.toMatch(/<img|style=|images\/|https:|uitare/);
    expect(html).toContain('href="/mentions"');
  });
  it("textes exacts, dans l'ordre, aucun titre, détail ni mot vide", () => {
    for (const cible of cibles) expect(HOBBYS[cible].map((t) => [t.titre, t.detail])).toEqual(TEXTES[cible]);
    for (const { titre, detail, mot } of tous) {
      expect(titre.trim()).not.toBe("");
      expect(detail.trim()).not.toBe("");
      expect(mot?.trim()).not.toBe("");
    }
  });
  it("chaque image existe, à la taille annoncée, et le dossier n'en contient pas d'autre", () => {
    const images = tous.flatMap((t) => (t.image ? [t.image] : []));
    for (const { src, largeur, hauteur } of images)
      expect(tailleWebp(readFileSync(`public${src}`)), src).toEqual({ largeur, hauteur });
    const fichiers = readdirSync("public/images/hobbys").map((f) => `/images/hobbys/${f}`);
    expect(images.map((i) => i.src).sort()).toEqual(fichiers.sort());
  });
  it("une fiche sans image ni mot s'affiche, sans rien à leur place", () => {
    const html = fiche({ titre: "Titre", detail: "Détail" });
    expect(html).toContain("Titre</h3>");
    expect(html).toContain("Détail</p>");
    expect(html).not.toContain("<img");
    expect(html).not.toContain("<a");
    expect(html).not.toContain("«");
    expect(html.match(/<p/g)).toHaveLength(1);
  });
  it("un mot de Kévin s'affiche entre guillemets", () => {
    expect(fiche({ titre: "Titre", detail: "Détail", mot: "Essai" })).toContain("«\u00a0Essai\u00a0»");
  });
});
