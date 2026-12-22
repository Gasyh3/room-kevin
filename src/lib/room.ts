import type { Camera, Scene, WebGLRenderer } from "three";
import type { Lecteur, Mesures } from "./lecteur";

interface Compte {
  avecOmbres: number;
  sansOmbres: number;
}

/** `window.__room` : état lu par les tests et les captures. */
export interface Room {
  pret: boolean;
  clip: string;
  vitesse: number;
  clips: string[];
  /** Relevés une fois, à l'affichage. */
  appels: Compte;
  triangles: Compte;
  figer: (temps: number | null) => void;
  mesurer: () => Mesures;
}

declare global {
  interface Window {
    __room?: Room;
  }
}

function compter(gl: WebGLRenderer, scene: Scene, camera: Camera): Pick<Room, "appels" | "triangles"> {
  // three compte la passe d'ombres et l'image ensemble : une image sans mise à jour des ombres donne l'écart.
  const { info, shadowMap } = gl;
  shadowMap.autoUpdate = false;
  gl.render(scene, camera);
  const sans = { ...info.render };
  shadowMap.autoUpdate = true;
  gl.render(scene, camera);
  const avec = { ...info.render };
  return {
    appels: { avecOmbres: avec.calls, sansOmbres: sans.calls },
    triangles: { avecOmbres: avec.triangles, sansOmbres: sans.triangles },
  };
}

export function publierRoom(
  lecteur: Lecteur,
  clips: string[],
  gl: WebGLRenderer,
  scene: Scene,
  camera: Camera,
  boucler: (actif: boolean) => void,
) {
  window.__room = {
    pret: true,
    ...lecteur.parametres,
    clips,
    ...compter(gl, scene, camera),
    // Image figée : une seule image redessinée, puis la boucle de rendu s'arrête.
    figer(temps) {
      lecteur.figer(temps);
      boucler(temps === null);
    },
    mesurer: () => lecteur.mesurer(camera),
  };
}
