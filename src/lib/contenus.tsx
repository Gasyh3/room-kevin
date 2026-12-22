import type { ComponentType } from "react";
import type { Cible } from "./vues";

function AVenir() {
  return <p>Contenu à venir.</p>;
}

/** Contenu du panneau de chaque zone. Une `cible` oubliée est une erreur de type : le panneau ne change pas. */
export const CONTENUS: Record<Cible, ComponentType> = {
  guitare: AVenir,
  jeux_video: AVenir,
  manga: AVenir,
  musique: AVenir,
};
