import { HOBBYS } from "../../src/lib/hobbys";
import type { CibleSalon } from "../../src/lib/vues";

/** Textes attendus dans chaque panneau, recopiés de la consigne P04 : titre, puis détail. */
export const TEXTES: Record<string, readonly (readonly [string, string])[]> = {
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

/** Pages officielles vérifiées, dans l'ordre des titres. */
export const LIENS: Record<string, readonly string[]> = {
  jeux_video: [
    "https://en.bandainamcoent.eu/elden-ring/elden-ring",
    "https://www.leagueoflegends.com/fr-fr/",
    "https://www.rockstargames.com/VI",
    "https://nba.2k.com/2k27/",
  ],
  manga: [],
  musique: [],
};

/** Texte du panneau, sans son titre, ses liens ni son bouton, une ligne par élément. Les mots de Kévin viennent des données. */
export function lignes(cible: string): string[] {
  const titres = TEXTES[cible];
  // Zones du bureau : leur contenu vient à P11.
  if (!titres) return ["Contenu à venir."];
  const mots = HOBBYS[cible as CibleSalon].map(({ mot }) => (mot ? [`«\u00a0${mot}\u00a0»`] : []));
  return titres.flatMap((t, i) => [...t, ...mots[i]!]);
}
