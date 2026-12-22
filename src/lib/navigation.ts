import { create } from "zustand";
import { ENSEMBLE, voisine } from "./vues";

interface Navigation {
  /** Cibles des zones de la scène affichée, dans l'ordre de la navigation. */
  cibles: string[];
  /** `ensemble` ou la cible d'une zone. Change dès la demande, avant la fin du mouvement. */
  vue: string;
  /** Vrai jusqu'à ce que la caméra soit arrivée sur `vue`. */
  enTransition: boolean;
  /** Hauteur prise par la barre en bas de l'écran, en pixels : les zones se cadrent au-dessus. */
  barre: number;
  ouvrir: (cibles: string[], vue: string) => void;
  aller: (vue: string) => void;
  avancer: (sens: 1 | -1) => void;
  arriver: () => void;
  mesurerBarre: (barre: number) => void;
}

export const useNavigation = create<Navigation>()((set, get) => ({
  cibles: [],
  vue: ENSEMBLE,
  enTransition: false,
  barre: 0,
  ouvrir: (cibles, vue) => set({ cibles, vue, enTransition: false }),
  aller: (vue) => {
    if (vue !== get().vue) set({ vue, enTransition: true });
  },
  avancer: (sens) => get().aller(voisine(get().cibles, get().vue, sens)),
  arriver: () => set({ enTransition: false }),
  mesurerBarre: (barre) => set({ barre }),
}));
