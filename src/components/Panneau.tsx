"use client";

import { useLayoutEffect, useRef, useState } from "react";
import { Contenu } from "@/lib/contenus";
import { ID_DECOUVRIR, ID_ENSEMBLE, ID_PANNEAU, ID_TITRE_PANNEAU } from "@/lib/identifiants";
import { useNavigation } from "@/lib/navigation";
import { type Cible, estCible, nomZone } from "@/lib/vues";

/**
 * Panneau de la zone affichée, à droite à partir de 768 px de large, en bas en dessous. Il reste dans la page une
 * fois fermé : sa place est ainsi mesurée d'avance, et la caméra part dès le clic vers le bon cadre.
 */
export function Panneau() {
  const panneau = useRef<HTMLElement>(null);
  const titre = useRef<HTMLHeadingElement>(null);
  const ouvert = useNavigation((s) => s.panneau);
  const vue = useNavigation((s) => s.vue);
  const barre = useNavigation((s) => s.barre);
  const ouvertures = useNavigation((s) => s.ouvertures);
  const fermer = useNavigation((s) => s.fermerPanneau);
  const mesurerPanneau = useNavigation((s) => s.mesurerPanneau);

  // Zone de la dernière ouverture : le contenu reste pendant que le panneau s'efface, et aucune image ne se charge
  // tant qu'on n'a pas ouvert sa zone (caché, le panneau est toujours dans la page).
  const [zone, setZone] = useState<Cible | null>(null);
  if (ouvert && estCible(vue) && vue !== zone) setZone(vue);

  useLayoutEffect(() => {
    const element = panneau.current;
    const cadre = element?.offsetParent;
    if (!element || !cadre) return;
    // offsetLeft et offsetTop ignorent le glissement en cours : c'est la place finale.
    const mesurer = () => {
      const aDroite = element.offsetLeft > cadre.clientWidth / 2;
      mesurerPanneau({
        droite: aDroite ? cadre.clientWidth - element.offsetLeft : 0,
        bas: aDroite ? 0 : cadre.clientHeight - element.offsetTop,
      });
    };
    mesurer();
    const observateur = new ResizeObserver(mesurer);
    observateur.observe(element);
    observateur.observe(cadre);
    return () => observateur.disconnect();
  }, [barre, mesurerPanneau]);

  useLayoutEffect(() => {
    if (ouvertures > 0) titre.current?.focus({ preventScroll: true });
  }, [ouvertures]);

  const etaitOuvert = useRef(ouvert);
  useLayoutEffect(() => {
    const vientDeFermer = etaitOuvert.current && !ouvert;
    etaitOuvert.current = ouvert;
    if (!vientDeFermer) return;
    // Le focus ne se perd pas avec le panneau, mais reste où il est s'il était ailleurs dans la page.
    const actif = document.activeElement;
    if (actif && actif !== document.body && !panneau.current?.contains(actif)) return;
    (document.getElementById(ID_DECOUVRIR) ?? document.getElementById(ID_ENSEMBLE))?.focus();
  }, [ouvert]);

  // Remettre `scrollTop` à zéro plutôt que recréer la zone de défilement : elle peut avoir le focus.
  const defilement = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (defilement.current) defilement.current.scrollTop = 0;
  }, [zone]);

  return (
    <section
      ref={panneau}
      id={ID_PANNEAU}
      role="dialog"
      aria-labelledby={ID_TITRE_PANNEAU}
      inert={!ouvert}
      style={{ bottom: barre }}
      className={`absolute inset-x-2 flex h-2/5 flex-col rounded-2xl bg-white shadow-lg duration-200 ease-out motion-reduce:transition-none min-[768px]:top-4 min-[768px]:right-4 min-[768px]:left-auto min-[768px]:h-auto min-[768px]:w-80 min-[768px]:max-w-[45%] min-[1200px]:w-96 ${
        ouvert
          ? "transition-[translate,opacity]"
          : "invisible translate-y-6 opacity-0 transition-[translate,opacity,visibility] min-[768px]:translate-x-6 min-[768px]:translate-y-0"
      }`}
    >
      <header className="flex shrink-0 items-center justify-between gap-2 p-2 pl-5">
        <h2
          ref={titre}
          id={ID_TITRE_PANNEAU}
          tabIndex={-1}
          className="rounded text-xl font-semibold focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-sky-700"
        >
          {zone && nomZone(zone)}
        </h2>
        <button
          type="button"
          className="hover:bg-encre/10 h-11 cursor-pointer rounded-full px-4 text-sm focus-visible:outline-3 focus-visible:outline-offset-1 focus-visible:outline-sky-700"
          onClick={fermer}
        >
          Fermer
        </button>
      </header>
      {/* `tabIndex` : sans lui, Safari ne fait pas défiler la liste au clavier. */}
      <div
        ref={defilement}
        role="group"
        aria-labelledby={ID_TITRE_PANNEAU}
        tabIndex={0}
        className="[container-type:size] min-h-0 flex-1 overflow-y-auto overscroll-contain rounded-2xl px-5 pt-1 pb-5 focus-visible:outline-3 focus-visible:-outline-offset-3 focus-visible:outline-sky-700"
      >
        {zone && <Contenu cible={zone} />}
      </div>
    </section>
  );
}
