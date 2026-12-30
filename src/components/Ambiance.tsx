"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";
import { AMBIANCES, NOMS_AMBIANCES } from "@/lib/ambiance";
import { type Choix, useHorloge } from "@/lib/horloge";

const CHOIX: readonly { valeur: Choix; nom: string }[] = [
  { valeur: "auto", nom: "Auto" },
  ...NOMS_AMBIANCES.map((valeur) => ({ valeur, nom: AMBIANCES[valeur].nom })),
];
const ID_CHOIX = "choix-ambiance";
export const PASTILLE = "pointer-events-auto w-fit rounded-full bg-white/90 p-1 shadow-md";
export const BOUTON_HAUT =
  "hover:bg-encre/10 flex h-11 cursor-pointer items-center gap-2 rounded-full px-4 text-sm font-semibold max-[850px]:gap-1.5 max-[850px]:px-2 focus-visible:outline-3 focus-visible:outline-offset-1 focus-visible:outline-sky-700";

/**
 * Boutons du haut, à gauche : loin de la barre et du panneau. `avant`, « Ambiance », puis `children` ; sur un écran
 * étroit, ils se serrent, puis passent à la ligne ; couché, ils s'empilent dans le ciel, à côté de
 * la pièce, si la hauteur suffit : sinon la pile couvrirait « Mentions » et la barre. Les choix
 * tiennent sur une ligne, pour rester au-dessus du panneau d'un petit téléphone. Échap garde son effet sur le panneau et
 * la vue.
 */
export function Ambiance({ avant, children }: { avant: ReactNode; children: ReactNode }) {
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
      className="max-[1023px]:cote:max-w-[calc(55%-0.75rem)] pointer-events-none absolute top-2 left-2 min-[768px]:top-4 min-[768px]:left-4"
    >
      <div className="couche:[@media(min-height:340px)]:flex-col flex flex-wrap gap-2 max-[850px]:gap-1.5">
        {avant}
        <div className={PASTILLE}>
          <button
            type="button"
            aria-expanded={ouvert}
            aria-controls={ID_CHOIX}
            className={BOUTON_HAUT}
            onClick={() => setOuvert(!ouvert)}
          >
            Ambiance
          </button>
        </div>
        {/* Juste après son bouton pour le clavier, mais affiché sous toute la rangée. */}
        <div id={ID_CHOIX} hidden={!ouvert} className="couche:basis-auto order-last basis-full">
          <fieldset className={PASTILLE}>
            <legend className="sr-only">Ambiance de la pièce</legend>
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
        {children}
      </div>
    </div>
  );
}
