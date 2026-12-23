"use client";

import { useNavigation } from "@/lib/navigation";
import { BOUTON_HAUT, PASTILLE } from "./Ambiance";

/**
 * Arrête tout ce qui bouge sans fin (WCAG 2.2.2) : les jeux à la télé, l'attente et la lecture du personnage. Avec
 * « mouvement réduit », rien ne tourne en boucle : pas de bouton.
 */
export function PauseAnimations() {
  const pause = useNavigation((s) => s.pause);
  const basculer = useNavigation((s) => s.basculerPause);
  return (
    <div className={`${PASTILLE} motion-reduce:hidden`}>
      <button
        type="button"
        aria-label={pause ? "Relancer les animations" : "Mettre les animations en pause"}
        className={BOUTON_HAUT}
        onClick={basculer}
      >
        <svg aria-hidden="true" viewBox="0 0 16 16" className="size-4 fill-current">
          <path d={pause ? "M4 2v12l10-6z" : "M3 2h4v12H3zM9 2h4v12H9z"} />
        </svg>
        Animations
      </button>
    </div>
  );
}
