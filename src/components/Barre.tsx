"use client";

import { useEffect, useLayoutEffect, useRef } from "react";
import { utiliseLesFleches } from "@/lib/clavier";
import { ID_DECOUVRIR, ID_ENSEMBLE, ID_PANNEAU } from "@/lib/identifiants";
import { useNavigation } from "@/lib/navigation";
import { type SceneDisponible, SCENES } from "@/lib/scenes";
import { ENSEMBLE, nomZone } from "@/lib/vues";

const BOUTON =
  "flex h-11 shrink-0 cursor-pointer items-center justify-center rounded-full focus-visible:outline-3 focus-visible:outline-offset-1 focus-visible:outline-sky-700";
const CLAIR = `${BOUTON} hover:bg-encre/10`;

/** Navigation entre les vues et ouverture du panneau : boutons en bas de l'écran, flèches, Échap. */
export function Barre({ scene }: { scene: SceneDisponible }) {
  const nav = useRef<HTMLElement>(null);
  const vue = useNavigation((s) => s.vue);
  const panneau = useNavigation((s) => s.panneau);
  const aller = useNavigation((s) => s.aller);
  const avancer = useNavigation((s) => s.avancer);
  const decouvrir = useNavigation((s) => s.decouvrir);
  const echapper = useNavigation((s) => s.echapper);
  const mesurerBarre = useNavigation((s) => s.mesurerBarre);

  // La hauteur dépend de la taille du texte et du téléphone : elle se mesure, les zones se cadrent au-dessus.
  useLayoutEffect(() => {
    const element = nav.current;
    if (!element) return;
    const mesurer = () => mesurerBarre(element.offsetHeight);
    mesurer();
    const observateur = new ResizeObserver(mesurer);
    observateur.observe(element);
    return () => observateur.disconnect();
  }, [mesurerBarre]);

  useEffect(() => {
    const touche = (e: KeyboardEvent) => {
      // Alt + flèche, par exemple, reste au navigateur (page précédente).
      if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
      if (e.key === "Escape") {
        // Touche maintenue : une pression n'a qu'un effet.
        if (!e.repeat) echapper();
        // « Découvrir » disparaît avec la vue de zone : le focus passe à son voisin.
        if (useNavigation.getState().vue === ENSEMBLE && document.activeElement?.id === ID_DECOUVRIR)
          document.getElementById(ID_ENSEMBLE)?.focus();
      } else if (utiliseLesFleches(e.target)) return;
      else if (e.key === "ArrowLeft") avancer(-1);
      else if (e.key === "ArrowRight") avancer(1);
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", touche);
    return () => window.removeEventListener("keydown", touche);
  }, [avancer, echapper]);

  const ensemble = vue === ENSEMBLE;
  return (
    <nav
      ref={nav}
      aria-label="Vues"
      className="pointer-events-none absolute inset-x-0 bottom-0 flex justify-center px-2 pt-2 pb-[max(0.75rem,env(safe-area-inset-bottom))]"
    >
      {/* Écran très étroit : « Découvrir » passe au-dessus, sinon le nom de la zone recouvre les flèches. */}
      <div className="pointer-events-auto relative flex max-w-full items-center justify-center gap-2 max-[374px]:flex-wrap-reverse">
        <div className="flex min-w-0 items-center gap-1 rounded-full bg-white/90 p-1 shadow-md">
          <button
            type="button"
            aria-label="Zone précédente"
            className={`${CLAIR} w-11 text-2xl`}
            onClick={() => avancer(-1)}
          >
            <span aria-hidden="true">‹</span>
          </button>
          <p
            aria-live="polite"
            aria-atomic="true"
            className="pointer-events-none w-24 min-w-0 text-center leading-tight font-semibold max-[639px]:text-sm max-[639px]:tracking-tight max-[389px]:text-xs min-[640px]:w-31"
          >
            {ensemble ? SCENES[scene].nom : nomZone(vue)}
            {ensemble && <span className="sr-only">, vue d&apos;ensemble</span>}
          </p>
          <button
            type="button"
            aria-label="Zone suivante"
            className={`${CLAIR} w-11 text-2xl`}
            onClick={() => avancer(1)}
          >
            <span aria-hidden="true">›</span>
          </button>
          {/* Écran étroit : une icône laisse la place à « Découvrir », et les flèches ne bougent presque pas. */}
          <button
            type="button"
            id={ID_ENSEMBLE}
            aria-current={ensemble ? "true" : undefined}
            className={`${CLAIR} aria-[current]:bg-encre/10 min-w-11 text-sm whitespace-nowrap ${ensemble ? "px-4" : "min-[640px]:px-4"}`}
            onClick={() => aller(ENSEMBLE)}
          >
            {!ensemble && (
              <svg
                aria-hidden="true"
                viewBox="0 0 20 20"
                className="size-5 fill-none stroke-current stroke-2 min-[640px]:hidden"
              >
                <path d="M3 7V3h4M13 3h4v4M17 13v4h-4M7 17H3v-4" />
              </svg>
            )}
            <span className={ensemble ? undefined : "sr-only min-[640px]:not-sr-only"}>
              Vue d&apos;ensemble
            </span>
          </button>
        </div>
        {/* Écran large : hors du flux, pour que les flèches restent sous le pointeur d'une vue à l'autre. */}
        {!ensemble && (
          <div className="shrink-0 rounded-full bg-white/90 p-1 shadow-md min-[640px]:absolute min-[640px]:left-full min-[640px]:ml-2">
            <button
              type="button"
              id={ID_DECOUVRIR}
              aria-expanded={panneau}
              aria-controls={ID_PANNEAU}
              className={`${BOUTON} bg-encre hover:bg-encre/85 px-4 text-sm font-semibold text-white`}
              onClick={() => decouvrir(vue)}
            >
              Découvrir
            </button>
          </div>
        )}
      </div>
    </nav>
  );
}
