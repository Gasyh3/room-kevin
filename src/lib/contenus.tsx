import { HOBBYS, type Titre } from "./hobbys";
import { MENTIONS } from "./mentions";
import type { Cible } from "./vues";

type Presentation = "vignette" | "large";

/** Vignette à gauche du texte, ou image sur toute la largeur et texte dessous. */
const PRESENTATIONS: Record<Cible, Presentation> = {
  jeux_video: "large",
  manga: "vignette",
  musique: "vignette",
};

const FICHES: Record<Presentation, string> = {
  vignette: "flex items-start gap-4",
  large: "flex flex-col gap-2",
};

const IMAGES: Record<Presentation, string> = {
  // `cqh` : hauteur visible du panneau. Sur un téléphone peu haut, l'image rétrécit : le premier titre reste lisible et
  // la fiche suivante dépasse.
  vignette: "w-[clamp(5rem,45cqh,6rem)] min-[768px]:w-28 min-[1200px]:w-36",
  large: "w-[min(100%,max(5rem,100cqh-4rem)*16/9)]",
};

const LIEN =
  "relative -my-3 flex min-h-11 w-fit items-center text-sm underline underline-offset-2 rounded focus-visible:outline-3 focus-visible:-outline-offset-3 focus-visible:outline-sky-700";

/** Une fiche de la liste : l'image, le lien et le mot de Kévin sont facultatifs. */
export function Fiche({ titre, presentation }: { titre: Titre; presentation: Presentation }) {
  const { image, lien, mot } = titre;
  return (
    <li className={FICHES[presentation]}>
      {image && (
        // next/image écrit un attribut style, que la CSP refuse. Texte alternatif vide : le titre est à côté.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={image.src}
          width={image.largeur}
          height={image.hauteur}
          alt=""
          className={`h-auto shrink-0 rounded-md ${IMAGES[presentation]}`}
        />
      )}
      <div className="min-w-0 wrap-break-word">
        <h3 className="leading-snug font-semibold">{titre.titre}</h3>
        {/* Sur la ligne du détail, quand il y a la place ; la marge négative agrandit la cible sans écarter le texte. */}
        <div className="flex flex-wrap items-center justify-between gap-x-3">
          <p className="text-encre/75 text-sm">{titre.detail}</p>
          {lien && (
            // Autre onglet : le salon reste ouvert. `noreferrer` : l'autre site ne sait pas d'où vient le visiteur.
            <a href={lien} target="_blank" rel="noopener noreferrer" className={LIEN}>
              Page officielle
              <span className="sr-only"> de {titre.titre}, dans un nouvel onglet</span>
            </a>
          )}
        </div>
        {mot && <p className="mt-2 text-sm italic">«&nbsp;{mot}&nbsp;»</p>}
      </div>
    </li>
  );
}

/** Titres d'une zone, dans son panneau ou, `sansCartes`, dans la version texte : ni image ni lien. */
export function Contenu({ cible, sansCartes = false }: { cible: Cible; sansCartes?: boolean }) {
  const titres = sansCartes
    ? HOBBYS[cible].map((t) => ({ ...t, image: undefined, lien: undefined }))
    : HOBBYS[cible];
  return (
    <>
      {/* `role` : sans puces, Safari n'annonce plus une liste. */}
      <ul role="list" className="flex flex-col gap-4 min-[768px]:gap-6">
        {titres.map((titre) => (
          <Fiche key={titre.titre} titre={titre} presentation={PRESENTATIONS[cible]} />
        ))}
      </ul>
      {!sansCartes && (
        // Page rechargée : la 3D quitte la mémoire.
        <a href={MENTIONS} className={`${LIEN} text-encre/75 mt-2 -mb-3`}>
          Droits et mentions
        </a>
      )}
    </>
  );
}
