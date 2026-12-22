import { HOBBYS } from "../../src/lib/hobbys";
import type { Cible } from "../../src/lib/vues";

/** Textes attendus dans chaque panneau, recopiés de la consigne P04 : titre, puis détail. */
export const TEXTES: Record<string, readonly (readonly [string, string])[]> = {
  guitare: [],
  jeux_video: [
    ["Elden Ring", "FromSoftware · 2022"],
    ["League of Legends", "Riot Games · 2009"],
    ["Grand Theft Auto VI", "Rockstar Games · 2026"],
    ["NBA 2K27", "Visual Concepts · 2026"],
  ],
  manga: [
    ["Moi, quand je me réincarne en Slime", "Fuse et Taiki Kawakami · Kurokawa"],
    ["Kingdom", "Yasuhisa Hara · Meian"],
    ["Ao Ashi", "Yûgo Kobayashi · Mangetsu"],
  ],
  musique: [
    ["Luv(sic) Part 2", "Nujabes et Shing02 · 2002"],
    ["Starboy", "The Weeknd, avec Daft Punk · 2016"],
    ["LIVE.LOVE.A$AP", "A$AP Rocky · 2011"],
  ],
};

/** Noms des images de chaque zone, lus dans les données : retirer une image ne demande rien aux tests. */
export const IMAGES: Record<string, readonly string[]> = Object.fromEntries(
  Object.entries(HOBBYS).map(([cible, titres]) => [
    cible,
    titres.flatMap(({ image }) => (image ? [/([^/]+)\.webp$/.exec(image.src)![1]!] : [])),
  ]),
);

export const DROITS = "Images : © leurs ayants droit respectifs.";

/** Texte du panneau, sans son titre ni son bouton, une ligne par élément. Les mots de Kévin viennent des données. */
export function lignes(cible: string): string[] {
  const titres = TEXTES[cible]!;
  if (titres.length === 0) return ["Contenu à venir."];
  const mots = HOBBYS[cible as Cible].map(({ mot }) => (mot ? [`«\u00a0${mot}\u00a0»`] : []));
  return [...titres.flatMap((t, i) => [...t, ...mots[i]!]), ...(IMAGES[cible]!.length > 0 ? [DROITS] : [])];
}
