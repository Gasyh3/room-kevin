import type { CibleSalon } from "./vues";

export interface Image {
  /** Adresse dans `public/`. */
  src: string;
  /** Taille du fichier, en pixels : elle réserve la place avant le chargement. */
  largeur: number;
  hauteur: number;
}

export interface Titre {
  titre: string;
  detail: string;
  /** Phrase de Kévin, sans guillemets. Absente : rien ne s'affiche à sa place. */
  mot?: string;
  /** Carte dessinée par `npm run cartes`. Pour la retirer : supprimer cette ligne et le fichier. La fiche reste correcte. */
  image?: Image;
  /** Page officielle du titre, ouverte et vérifiée à la main. Absente : pas de lien. */
  lien?: string;
}

/** Titres de chaque zone du salon, dans l'ordre d'affichage. Une `cible` oubliée est une erreur de type. */
export const HOBBYS: Record<CibleSalon, readonly Titre[]> = {
  jeux_video: [
    {
      titre: "Elden Ring",
      detail: "FromSoftware · 2022",
      image: { src: "/images/hobbys/elden-ring.webp", largeur: 720, hauteur: 405 },
      lien: "https://en.bandainamcoent.eu/elden-ring/elden-ring",
    },
    {
      titre: "League of Legends",
      detail: "Riot Games · 2009",
      image: { src: "/images/hobbys/league-of-legends.webp", largeur: 720, hauteur: 405 },
      lien: "https://www.leagueoflegends.com/fr-fr/",
    },
    {
      titre: "Grand Theft Auto VI",
      detail: "Rockstar Games · 2026",
      image: { src: "/images/hobbys/gta-vi.webp", largeur: 720, hauteur: 405 },
      lien: "https://www.rockstargames.com/VI",
    },
    {
      titre: "NBA 2K27",
      detail: "Visual Concepts · 2026",
      image: { src: "/images/hobbys/nba-2k27.webp", largeur: 720, hauteur: 405 },
      lien: "https://nba.2k.com/2k27/",
    },
  ],
  manga: [
    {
      titre: "Moi, quand je me réincarne en Slime",
      detail: "Fuse et Taiki Kawakami · Kurokawa",
      image: { src: "/images/hobbys/slime.webp", largeur: 360, hauteur: 540 },
    },
    {
      titre: "Kingdom",
      detail: "Yasuhisa Hara · Meian",
      image: { src: "/images/hobbys/kingdom.webp", largeur: 360, hauteur: 540 },
    },
    {
      titre: "Ao Ashi",
      detail: "Yûgo Kobayashi · Mangetsu",
      image: { src: "/images/hobbys/ao-ashi.webp", largeur: 360, hauteur: 540 },
    },
  ],
  musique: [
    {
      titre: "Luv(sic) Part 2",
      detail: "Nujabes et Shing02 · 2002",
      image: { src: "/images/hobbys/luv-sic-part-2.webp", largeur: 360, hauteur: 360 },
    },
    {
      titre: "Starboy",
      detail: "The Weeknd, avec Daft Punk · 2016",
      image: { src: "/images/hobbys/starboy.webp", largeur: 360, hauteur: 360 },
    },
    {
      titre: "LIVE.LOVE.A$AP",
      detail: "A$AP Rocky · 2011",
      image: { src: "/images/hobbys/live-love-asap.webp", largeur: 300, hauteur: 300 },
    },
  ],
};
