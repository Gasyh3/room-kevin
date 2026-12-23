"use client";

import { useEffect, useRef, useState } from "react";
import { AMBIANCES, NOMS_AMBIANCES } from "@/lib/ambiance";
import { type Choix, useHorloge } from "@/lib/horloge";

const CHOIX: readonly { valeur: Choix; nom: string }[] = [
  { valeur: "auto", nom: "Auto" },
  ...NOMS_AMBIANCES.map((valeur) => ({ valeur, nom: AMBIANCES[valeur].nom })),
];
const ID_CHOIX = "choix-ambiance";
const PASTILLE = "w-fit rounded-full bg-white/90 p-1 shadow-md";

/**
 * Bouton « Ambiance », en haut à gauche : loin de la barre et du panneau. Les choix tiennent sur une ligne, pour
 * rester au-dessus du panneau d'un petit téléphone. Échap garde son effet sur le panneau et la vue.
 */
export function Ambiance() {
  const cadre = useRef<HTMLDivElement>(null);
  const [ouvert, setOuvert] = useState(false);
  const choix = useHorloge((s) => s.choix);
  const choisir = useHorloge((s) => s.choisir);

  // Un appui ou le focus ailleurs referme les choix.
  useEffect(() => {
    if (!ouvert) return;
    const quitter = (e: Event) => {
      if (!cadre.current?.contains(e.target as Node)) setOuvert(false);
    };
    window.addEventListener("pointerdown", quitter);
    window.addEventListener("focusin", quitter);
    return () => {
      window.removeEventListener("pointerdown", quitter);
      window.removeEventListener("focusin", quitter);
    };
  }, [ouvert]);

  return (
    <div
      ref={cadre}
      className="pointer-events-none absolute top-2 left-2 min-[768px]:top-4 min-[768px]:left-4"
    >
      <div className={`${PASTILLE} pointer-events-auto`}>
        <button
          type="button"
          aria-expanded={ouvert}
          aria-controls={ID_CHOIX}
          className="hover:bg-encre/10 h-11 cursor-pointer rounded-full px-4 text-sm font-semibold focus-visible:outline-3 focus-visible:outline-offset-1 focus-visible:outline-sky-700"
          onClick={() => setOuvert(!ouvert)}
        >
          Ambiance
        </button>
      </div>
      <fieldset id={ID_CHOIX} hidden={!ouvert} className={`${PASTILLE} pointer-events-auto mt-2`}>
        <legend className="sr-only">Ambiance du salon</legend>
        <div className="flex">
          {CHOIX.map(({ valeur, nom }) => (
            <label
              key={valeur}
              className="hover:bg-encre/10 has-checked:bg-encre flex h-11 min-w-11 cursor-pointer items-center justify-center rounded-full px-3 text-sm has-checked:text-white has-focus-visible:outline-3 has-focus-visible:outline-offset-1 has-focus-visible:outline-sky-700"
            >
              <input
                type="radio"
                name="ambiance"
                value={valeur}
                checked={choix === valeur}
                className="sr-only"
                onChange={() => choisir(valeur)}
              />
              {nom}
            </label>
          ))}
        </div>
      </fieldset>
    </div>
  );
}
