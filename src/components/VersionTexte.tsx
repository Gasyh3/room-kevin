import { Contenu } from "@/lib/contenus";
import { MENTIONS } from "@/lib/mentions";
import { PIECES, SCENES } from "@/lib/scenes";
import { ciblesDe, nomZone } from "@/lib/vues";

/**
 * Toutes les zones, pièce par pièce, sans 3D ni image. Rendue par le serveur dans chaque page : elle se lit sans JavaScript et n'ajoute
 * rien au code envoyé. La 3D la cache (`data-mode` sur `<html>`, posé par `amorce.ts`).
 */
export function VersionTexte() {
  return (
    <div className="salon:hidden">
      <p className="mt-2">Le salon et le bureau de Kévin, zone par zone.</p>
      {/* Seulement si on a choisi cette version : ailleurs, la 3D ne marche pas. */}
      {/* Page rechargée : c'est `amorce.ts` qui choisit la version. */}
      {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
      <a
        href="/"
        className="bg-encre hover:bg-encre/85 mt-4 hidden h-11 w-fit items-center rounded-full px-4 text-sm font-semibold text-white focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-sky-700 [html[data-mode=texte]_&]:flex"
      >
        Voir les pièces en 3D
      </a>
      {PIECES.map((piece) => (
        <section key={piece} aria-labelledby={`texte-${piece}`} className="mt-8">
          <h2 id={`texte-${piece}`} className="text-2xl font-semibold">
            {SCENES[piece].nom}
          </h2>
          {ciblesDe(piece).map((cible) => (
            <section key={cible} aria-labelledby={`texte-${cible}`} className="mt-6">
              <h3 id={`texte-${cible}`} className="mb-3 text-xl font-semibold">
                {nomZone(cible)}
              </h3>
              <Contenu cible={cible} sansCartes />
            </section>
          ))}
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
