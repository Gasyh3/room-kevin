import { A_VENIR, DROITS_IMAGES, HOBBYS, type Titre } from "./hobbys";
import type { Cible } from "./vues";

type Presentation = "vignette" | "large";

/** Vignette à gauche du texte, ou image sur toute la largeur et texte dessous. */
const PRESENTATIONS: Record<Cible, Presentation> = {
  guitare: "vignette",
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

/** Une fiche de la liste : l'image et le mot de Kévin sont facultatifs. */
export function Fiche({ titre, presentation }: { titre: Titre; presentation: Presentation }) {
  const { image, mot } = titre;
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
        <p className="text-encre/75 text-sm">{titre.detail}</p>
        {mot && <p className="mt-2 text-sm italic">«&nbsp;{mot}&nbsp;»</p>}
      </div>
    </li>
  );
}

/** Titres d'une zone, dans son panneau ou, `sansImages`, dans la version texte. */
export function Contenu({ cible, sansImages = false }: { cible: Cible; sansImages?: boolean }) {
  const titres = sansImages ? HOBBYS[cible].map((t) => ({ ...t, image: undefined })) : HOBBYS[cible];
  if (titres.length === 0) return <p>{A_VENIR}</p>;
  return (
    <>
      {/* `role` : sans puces, Safari n'annonce plus une liste. */}
      <ul role="list" className="flex flex-col gap-4 min-[768px]:gap-6">
        {titres.map((titre) => (
          <Fiche key={titre.titre} titre={titre} presentation={PRESENTATIONS[cible]} />
        ))}
      </ul>
      {titres.some((t) => t.image) && <p className="text-encre/75 mt-5 text-xs">{DROITS_IMAGES}</p>}
    </>
  );
}
