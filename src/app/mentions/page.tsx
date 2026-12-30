import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Mentions · Kevin's Room",
  description: "Droits, demandes de retrait, éditeur, hébergeur et données du site Kevin's Room.",
};

const LIEN = "underline underline-offset-2 rounded focus-visible:outline-3 focus-visible:outline-sky-700";
const BOUTON =
  "flex h-11 w-fit items-center rounded-full px-4 text-sm font-semibold focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-sky-700";
const ISSUES = "https://github.com/Gasyh3/room-kevin/issues";
/** Page où les coordonnées de l'hébergeur ont été relevées. */
const VERCEL = "https://vercel.com/legal/dmca-policy";

function Lien({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a href={href} rel="noreferrer" className={LIEN}>
      {children}
    </a>
  );
}

function Partie({ titre, children }: { titre: string; children: React.ReactNode }) {
  return (
    <section className="mt-8 flex flex-col gap-3">
      <h2 className="text-xl font-semibold">{titre}</h2>
      {children}
    </section>
  );
}

/** Page des droits : rendue par le serveur, sans 3D, et lisible sans JavaScript. */
export default function Mentions() {
  return (
    <main className="mx-auto min-h-dvh max-w-2xl bg-white px-5 py-8 wrap-break-word">
      <h1 className="text-3xl font-semibold">Mentions</h1>
      <nav aria-label="Retour" className="mt-4 flex flex-wrap gap-2">
        {/* Pages rechargées : c'est `amorce.ts` qui choisit entre le salon et la version texte. */}
        {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
        <a href="/" className={`${BOUTON} bg-encre hover:bg-encre/85 text-white`}>
          Revenir au salon
        </a>
        {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
        <a href="/?texte" className={`${BOUTON} hover:bg-encre/10`}>
          Version texte
        </a>
      </nav>

      <Partie titre="Titres et marques">
        <p>
          Les jeux, mangas et musiques cités sur ce site, leurs titres et leurs marques appartiennent à leurs
          détenteurs respectifs. Ils sont cités ici comme hobbys de Kévin.
        </p>
        <p>
          Les cartes affichées dans le salon et dans les panneaux ont été créées pour ce site personnel et non
          commercial. Elles ne montrent que le titre, l&apos;auteur ou le studio, et des formes abstraites. Ce
          site n&apos;a aucun lien avec ces marques ni avec leurs détenteurs.
        </p>
      </Partie>

      <Partie titre="Demander un retrait">
        <p>
          Un ayant droit peut demander le retrait d&apos;un élément en ouvrant une demande
          («&nbsp;issue&nbsp;») sur la page GitHub du projet :{" "}
          <Lien href={ISSUES}>github.com/Gasyh3/room-kevin/issues</Lien>. Il faut un compte GitHub, et la
          demande est publique.
        </p>
      </Partie>

      <Partie titre="Éditeur et hébergeur">
        <p>Éditeur : Kévin. Site personnel et non commercial.</p>
        <p>
          Hébergeur : Vercel Inc., 440 N Barranca Ave #4133, Covina, CA 91723, États-Unis. Téléphone : 559 288
          7060. Coordonnées relevées le 24 décembre 2026 sur{" "}
          <Lien href={VERCEL}>vercel.com/legal/dmca-policy</Lien>.
        </p>
      </Partie>

      <Partie titre="Données">
        <p>
          Ce site ne dépose aucun cookie, n&apos;enregistre rien dans ton navigateur et ne mesure pas son
          audience. Il n&apos;a ni compte ni formulaire.
        </p>
        <p>
          Les pages, les modèles 3D et les images viennent tous du site lui-même : ton navigateur les demande
          à l&apos;hébergeur, et à personne d&apos;autre.
        </p>
        <p>
          L&apos;ambiance des pièces suit l&apos;heure de ton appareil. Cette heure est lue dans ton
          navigateur et n&apos;est pas envoyée.
        </p>
        <p>Les liens vers d&apos;autres sites ne leur disent pas de quelle page tu viens.</p>
      </Partie>
    </main>
  );
}
