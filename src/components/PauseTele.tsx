"use client";

import { useNavigation } from "@/lib/navigation";
import { BOUTON_HAUT, PASTILLE } from "./Ambiance";

/** Arrête le défilement des jeux à la télé (WCAG 2.2.2). Avec « mouvement réduit », rien ne défile : pas de bouton. */
export function PauseTele() {
  const pause = useNavigation((s) => s.telePause);
  const basculer = useNavigation((s) => s.basculerTele);
  return (
    <div className={`${PASTILLE} motion-reduce:hidden`}>
      <button
        type="button"
        aria-label={pause ? "Relancer la télé" : "Mettre la télé en pause"}
        className={BOUTON_HAUT}
        onClick={basculer}
      >
        <svg aria-hidden="true" viewBox="0 0 16 16" className="size-4 fill-current">
          <path d={pause ? "M4 2v12l10-6z" : "M3 2h4v12H3zM9 2h4v12H9z"} />
        </svg>
        Télé
      </button>
    </div>
  );
}
