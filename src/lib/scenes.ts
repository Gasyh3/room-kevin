// Registre des scènes de la maison (CONVENTIONS §5 : un GLB par scène, `<scène>__<rôle>` pour chaque nœud).

export interface DescriptionScene {
  nom: string;
  /** Faux tant que son GLB n'est pas livré à l'application : la scène n'est ni chargée ni proposée. */
  disponible: boolean;
}

export const SCENES = {
  salon: { nom: "Salon", disponible: true },
  bureau: { nom: "Bureau", disponible: true },
  chambre: { nom: "Chambre", disponible: false },
  exterieur: { nom: "Extérieur", disponible: false },
} as const satisfies Record<string, DescriptionScene>;

export type NomScene = keyof typeof SCENES;

type Disponible<N extends NomScene> = N extends NomScene
  ? (typeof SCENES)[N]["disponible"] extends true
    ? N
    : never
  : never;

/** Scènes que l'application peut charger : demander une scène indisponible est une erreur de type. */
export type SceneDisponible = Disponible<NomScene>;

/** Pièces proposées au visiteur, dans l'ordre du sélecteur. */
export const PIECES = (Object.keys(SCENES) as NomScene[]).filter(
  (nom): nom is SceneDisponible => SCENES[nom].disponible,
);

/** Scène affichée à l'ouverture du site. */
export const SCENE_DEPART: SceneDisponible = "salon";
