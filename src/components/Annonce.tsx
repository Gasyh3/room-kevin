"use client";

import { useNavigation } from "@/lib/navigation";
import { type Cible, estCible } from "@/lib/vues";

const PHRASES: Record<Cible, string> = {
  jeux_video: "Le personnage est devant la télé.",
  manga: "Le personnage lit un manga dans le fauteuil.",
  musique: "Le personnage est près des vinyles.",
  projets: "Le personnage est devant les écrans.",
  diplomes: "Le personnage est devant les diplômes.",
  competences: "Le personnage est devant le panneau des compétences.",
};

/** Pour les lecteurs d'écran : une phrase quand le personnage arrive, rien pendant ses gestes. */
export function Annonce() {
  const arrivee = useNavigation((s) => s.arrivee);
  return (
    <p role="status" className="sr-only">
      {arrivee !== null && estCible(arrivee) && PHRASES[arrivee]}
    </p>
  );
}
