"use client";

import { useNavigation } from "@/lib/navigation";
import { PIECES, SCENES } from "@/lib/scenes";
import { BOUTON_HAUT, PASTILLE } from "./Ambiance";

/** Une pièce par bouton ; celle qu'on a demandée est enfoncée. */
export function ChoixPiece() {
  const piece = useNavigation((s) => s.piece);
  const changer = useNavigation((s) => s.changerPiece);
  return (
    <div role="group" aria-label="Pièce" className={`${PASTILLE} flex`}>
      {PIECES.map((nom) => (
        <button
          key={nom}
          type="button"
          aria-pressed={nom === piece}
          className={`${BOUTON_HAUT} aria-pressed:bg-encre aria-pressed:text-white`}
          onClick={() => changer(nom)}
        >
          {SCENES[nom].nom}
        </button>
      ))}
    </div>
  );
}
