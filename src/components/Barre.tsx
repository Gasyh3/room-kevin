"use client";

import { useEffect, useLayoutEffect, useRef } from "react";
import { useNavigation } from "@/lib/navigation";
import { type SceneDisponible, SCENES } from "@/lib/scenes";
import { ENSEMBLE, nomZone } from "@/lib/vues";

const BOUTON =
  "flex h-11 cursor-pointer items-center justify-center rounded-full hover:bg-encre/10 focus-visible:outline-3 focus-visible:outline-offset-1 focus-visible:outline-sky-700";

/** Navigation entre les vues : boutons en bas de l'écran, flèches gauche et droite, Échap. */
export function Barre({ scene }: { scene: SceneDisponible }) {
  const nav = useRef<HTMLElement>(null);
  const vue = useNavigation((s) => s.vue);
  const aller = useNavigation((s) => s.aller);
  const avancer = useNavigation((s) => s.avancer);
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
      if (e.key === "ArrowLeft") avancer(-1);
      else if (e.key === "ArrowRight") avancer(1);
      else if (e.key === "Escape") aller(ENSEMBLE);
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", touche);
    return () => window.removeEventListener("keydown", touche);
  }, [aller, avancer]);

  const ensemble = vue === ENSEMBLE;
  return (
    <nav
      ref={nav}
      aria-label="Vues"
      className="pointer-events-none absolute inset-x-0 bottom-0 flex justify-center px-2 pt-2 pb-[max(0.75rem,env(safe-area-inset-bottom))]"
    >
      <div className="pointer-events-auto flex items-center gap-1 rounded-full bg-white/90 p-1 shadow-md">
        <button
          type="button"
          aria-label="Zone précédente"
          className={`${BOUTON} w-11 text-2xl`}
          onClick={() => avancer(-1)}
        >
          <span aria-hidden="true">‹</span>
        </button>
        <p aria-live="polite" aria-atomic="true" className="w-24 text-center font-semibold">
          {ensemble ? SCENES[scene].nom : nomZone(vue)}
          {ensemble && <span className="sr-only">, vue d&apos;ensemble</span>}
        </p>
        <button
          type="button"
          aria-label="Zone suivante"
          className={`${BOUTON} w-11 text-2xl`}
          onClick={() => avancer(1)}
        >
          <span aria-hidden="true">›</span>
        </button>
        <button
          type="button"
          aria-current={ensemble ? "true" : undefined}
          className={`${BOUTON} px-4 text-sm whitespace-nowrap aria-[current]:bg-encre/10`}
          onClick={() => aller(ENSEMBLE)}
        >
          Vue d&apos;ensemble
        </button>
      </div>
    </nav>
  );
}
