import { create } from "zustand";
import type { Reserve } from "./cadrage";
import { lirePiece } from "./parametres";
import type { SceneDisponible } from "./scenes";
import { ENSEMBLE, voisine } from "./vues";

interface Navigation {
  /** Dernière pièce demandée. Change dès la demande ; l'image suit, une fois la pièce chargée. */
  piece: SceneDisponible;
  /** Pourquoi la dernière pièce demandée n'est pas venue ; `null` : rien à dire. */
  avis: string | null;
  /** Cibles des zones de la scène affichée, dans l'ordre de la navigation. */
  cibles: string[];
  /** `ensemble` ou la cible d'une zone. Change dès la demande, avant la fin du mouvement. */
  vue: string;
  /** Dernière zone demandée ; la vue d'ensemble ne la change pas : le personnage continue ce qu'il fait. */
  visite: string | null;
  /** Vrai jusqu'à ce que la caméra soit arrivée sur `vue`. */
  enTransition: boolean;
  /** Zone éclairée sous le pointeur. */
  survol: string | null;
  /** Panneau ouvert sur la zone de `vue` : jamais ouvert dans la vue d'ensemble. */
  panneau: boolean;
  /** Augmente à chaque ouverture demandée par un clic ou « Découvrir » : le focus va alors au titre. */
  ouvertures: number;
  /** Hauteur prise par la barre en bas de l'écran, en pixels : les zones se cadrent au-dessus. */
  barre: number;
  /** Place que prend le panneau ouvert, en pixels ; mesurée même quand il est fermé. */
  reserve: Reserve;
  /** Zone où le personnage est arrivé ; `null` en route. */
  arrivee: string | null;
  /** Animations en pause : la télé garde le jeu en cours, le personnage se fige une fois arrivé. */
  pause: boolean;
  changerPiece: (piece: SceneDisponible) => void;
  /** La pièce demandée ne vient pas : on reste dans celle-ci. */
  resterDans: (piece: SceneDisponible, avis: string) => void;
  /** Une pièce s'affiche, panneau fermé, avec ces zones. */
  ouvrir: (cibles: string[], vue: string) => void;
  /** Change de vue. Le panneau suit d'une zone à l'autre et se ferme avec la vue d'ensemble. */
  aller: (vue: string) => void;
  avancer: (sens: 1 | -1) => void;
  /** Va à la zone et ouvre son panneau, dans le même changement d'état. */
  decouvrir: (cible: string) => void;
  fermerPanneau: () => void;
  /** Échap : ferme le panneau ; s'il est fermé, revient à la vue d'ensemble. */
  echapper: () => void;
  arriver: () => void;
  survoler: (survol: string | null) => void;
  /** Le personnage est arrivé dans cette zone, ou en repart (`null`). */
  signalerArrivee: (arrivee: string | null) => void;
  basculerPause: () => void;
  mesurerBarre: (barre: number) => void;
  mesurerPanneau: (reserve: Reserve) => void;
}

export const useNavigation = create<Navigation>()((set, get) => ({
  piece: lirePiece(globalThis.location?.search ?? ""),
  avis: null,
  cibles: [],
  vue: ENSEMBLE,
  visite: null,
  enTransition: false,
  survol: null,
  panneau: false,
  ouvertures: 0,
  barre: 0,
  reserve: { droite: 0, bas: 0 },
  arrivee: null,
  pause: false,
  changerPiece: (piece) => set({ piece, avis: null }),
  resterDans: (piece, avis) => set({ piece, avis }),
  ouvrir: (cibles, vue) =>
    set({
      cibles,
      vue,
      visite: vue === ENSEMBLE ? null : vue,
      enTransition: false,
      survol: null,
      panneau: false,
    }),
  aller: (vue) => {
    if (vue === get().vue) return;
    const [zone, visite] = [vue !== ENSEMBLE, get().visite];
    set({ vue, visite: zone ? vue : visite, enTransition: true, panneau: get().panneau && zone });
  },
  avancer: (sens) => get().aller(voisine(get().cibles, get().vue, sens)),
  decouvrir: (cible) => {
    const { cibles, vue, panneau, enTransition, ouvertures } = get();
    if (!cibles.includes(cible)) return;
    set({
      vue: cible,
      visite: cible,
      panneau: true,
      ouvertures: ouvertures + 1,
      enTransition: enTransition || vue !== cible || !panneau,
    });
  },
  fermerPanneau: () => {
    if (get().panneau) set({ panneau: false, enTransition: true });
  },
  echapper: () => (get().panneau ? get().fermerPanneau() : get().aller(ENSEMBLE)),
  arriver: () => set({ enTransition: false }),
  survoler: (survol) => {
    if (survol !== get().survol) set({ survol });
  },
  signalerArrivee: (arrivee) => {
    if (arrivee !== get().arrivee) set({ arrivee });
  },
  basculerPause: () => set({ pause: !get().pause }),
  mesurerBarre: (barre) => set({ barre }),
  mesurerPanneau: (reserve) => {
    const { droite, bas } = get().reserve;
    if (reserve.droite !== droite || reserve.bas !== bas) set({ reserve });
  },
}));
