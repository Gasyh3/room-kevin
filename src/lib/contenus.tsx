import { HOBBYS, type Titre } from "./hobbys";
import { MENTIONS } from "./mentions";
import type { Cible, CibleSalon } from "./vues";

type Presentation = "vignette" | "large";

/** Vignette à gauche du texte, ou image sur toute la largeur et texte dessous. */
const PRESENTATIONS: Record<CibleSalon, Presentation> = {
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

const avecTitres = (cible: Cible): cible is CibleSalon => cible in HOBBYS;

/** Une fiche de la liste : l'image, le lien et le mot de Kévin sont facultatifs. `niveau` : celui de son titre. */
export function Fiche({
  titre,
  presentation,
  niveau: Niveau = "h3",
}: {
  titre: Titre;
  presentation: Presentation;
  niveau?: "h3" | "h4";
}) {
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
        <Niveau className="leading-snug font-semibold">{titre.titre}</Niveau>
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

function Titres({ cible, sansCartes }: { cible: CibleSalon; sansCartes: boolean }) {
  const titres = sansCartes
    ? HOBBYS[cible].map((t) => ({ ...t, image: undefined, lien: undefined }))
    : HOBBYS[cible];
  return (
    // `role` : sans puces, Safari n'annonce plus une liste.
    <ul role="list" className="flex flex-col gap-4 min-[768px]:gap-6">
      {titres.map((titre) => (
        <Fiche
          key={titre.titre}
          titre={titre}
          presentation={PRESENTATIONS[cible]}
          niveau={sansCartes ? "h4" : "h3"}
        />
      ))}
    </ul>
  );
}

/** Contenu d'une zone, dans son panneau ou, `sansCartes`, dans la version texte : ni image ni lien. */
export function Contenu({ cible, sansCartes = false }: { cible: Cible; sansCartes?: boolean }) {
  return (
    <>
      {avecTitres(cible) ? <Titres cible={cible} sansCartes={sansCartes} /> : <p>Contenu à venir.</p>}
      {!sansCartes && (
        // Page rechargée : la 3D quitte la mémoire.
        <a href={MENTIONS} className={`${LIEN} text-encre/75 mt-2 -mb-3`}>
          Droits et mentions
        </a>
      )}
    </>
  );
}
