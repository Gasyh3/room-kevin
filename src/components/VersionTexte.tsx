import { Contenu } from "@/lib/contenus";
import { MENTIONS } from "@/lib/mentions";
import { CIBLES, nomZone } from "@/lib/vues";

/**
 * Tous les hobbys, sans 3D ni image. Rendue par le serveur dans chaque page : elle se lit sans JavaScript et n'ajoute
 * rien au code envoyé. Le salon la cache (`data-mode` sur `<html>`, posé par `amorce.ts`).
 */
export function VersionTexte() {
  return (
    <div className="salon:hidden">
      <p className="mt-2">Les hobbys de Kévin, zone par zone.</p>
      {/* Seulement si on a choisi cette version : ailleurs, la 3D ne marche pas. */}
      {/* Page rechargée : c'est `amorce.ts` qui choisit la version. */}
      {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
      <a
        href="/"
        className="bg-encre hover:bg-encre/85 mt-4 hidden h-11 w-fit items-center rounded-full px-4 text-sm font-semibold text-white focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-sky-700 [html[data-mode=texte]_&]:flex"
      >
        Voir le salon en 3D
      </a>
      {CIBLES.map((cible) => (
        <section key={cible} aria-labelledby={`texte-${cible}`} className="mt-8">
          <h2 id={`texte-${cible}`} className="mb-3 text-xl font-semibold">
            {nomZone(cible)}
          </h2>
          <Contenu cible={cible} sansCartes />
        </section>
      ))}
      <a
        href={MENTIONS}
        className="mt-8 flex h-11 w-fit items-center rounded text-sm underline underline-offset-2 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-sky-700"
      >
        Droits et mentions
      </a>
    </div>
  );
}
