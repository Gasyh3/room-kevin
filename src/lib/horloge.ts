import { create } from "zustand";
import { AMBIANCES, type NomAmbiance, NOMS_AMBIANCES } from "./ambiance";

/** Ambiance de l'heure locale. Avant la première borne de la journée, c'est encore la dernière : la nuit. */
export function ambianceA(date: Date): NomAmbiance {
  // « HH:MM » sur 24 h : l'ordre du texte est celui de l'heure.
  const heure = date.toTimeString().slice(0, 5);
  return NOMS_AMBIANCES.findLast((nom) => AMBIANCES[nom].debut <= heure) ?? NOMS_AMBIANCES.at(-1)!;
}

export type Choix = "auto" | NomAmbiance;

interface Horloge {
  /** Choix du visiteur, oublié au rechargement. */
  choix: Choix;
  /** Ambiance de l'heure, suivie même pendant un choix manuel. */
  heure: NomAmbiance;
  choisir: (choix: Choix) => void;
  /** Relit l'heure. */
  verifier: () => void;
}

export const useHorloge = create<Horloge>()((set, get) => ({
  choix: "auto",
  heure: ambianceA(new Date()),
  choisir: (choix) => set({ choix }),
  verifier: () => {
    const heure = ambianceA(new Date());
    if (heure !== get().heure) set({ heure });
  },
}));

/** Ambiance à afficher. */
export const ambianceVoulue = ({ choix, heure }: Pick<Horloge, "choix" | "heure">): NomAmbiance =>
  choix === "auto" ? heure : choix;

/** Colore la page autour de la 3D, l'écran de chargement et la barre du navigateur sur téléphone. */
export function teinterPage(nom: NomAmbiance) {
  const { fond, texte } = AMBIANCES[nom];
  const { style } = document.documentElement;
  style.setProperty("--color-ciel", fond);
  style.setProperty("--color-sur-ciel", texte);
  document.querySelector("meta[name=theme-color]")?.setAttribute("content", fond);
}
