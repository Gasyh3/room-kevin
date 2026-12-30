"use client";

import { useFrame, useThree } from "@react-three/fiber";
import { useCallback, useEffect, useRef } from "react";
import { Vector2 } from "three";
import type { Eclairage } from "@/lib/eclairage";
import { mouvementReduit } from "@/lib/mouvement";
import { useNavigation } from "@/lib/navigation";
import type { Visee } from "@/lib/visee";

interface Place {
  x: number;
  y: number;
}

/** Survol et clic des zones de la pièce. */
export function Interaction({ visee, eclairage }: { visee: Visee; eclairage: Eclairage }) {
  const get = useThree((s) => s.get);
  /** Dernière place de la souris ou du stylet dans la fenêtre ; `null` au doigt et hors de l'écran 3D. */
  const pointeur = useRef<Place>(null);

  const viser = useCallback(
    ({ x, y }: Place) => {
      const { gl, camera } = get();
      const { left, top, width, height } = gl.domElement.getBoundingClientRect();
      return visee.viser(new Vector2(((x - left) / width) * 2 - 1, 1 - ((y - top) / height) * 2), camera);
    },
    [get, visee],
  );

  useEffect(() => {
    const { gl, invalidate } = get();
    const toile = gl.domElement;
    const suivre = (e: PointerEvent) => {
      pointeur.current = e.pointerType === "touch" ? null : { x: e.clientX, y: e.clientY };
      invalidate();
    };
    const quitter = () => {
      pointeur.current = null;
      invalidate();
    };
    const cliquer = (e: MouseEvent) => {
      const cible = viser({ x: e.clientX, y: e.clientY });
      if (cible !== null) useNavigation.getState().decouvrir(cible);
    };
    toile.addEventListener("pointermove", suivre);
    toile.addEventListener("pointerdown", suivre);
    toile.addEventListener("pointerleave", quitter);
    toile.addEventListener("click", cliquer);
    return () => {
      toile.removeEventListener("pointermove", suivre);
      toile.removeEventListener("pointerdown", suivre);
      toile.removeEventListener("pointerleave", quitter);
      toile.removeEventListener("click", cliquer);
    };
  }, [get, viser]);

  // À chaque image, et pas seulement quand le pointeur bouge : la caméra et le personnage bougent aussi.
  useFrame(({ gl, invalidate }, delta) => {
    const place = pointeur.current;
    // Le panneau peut s'ouvrir sous un pointeur immobile : la 3D n'est alors plus ce qu'il montre.
    const surLa3D = place !== null && document.elementFromPoint(place.x, place.y) === gl.domElement;
    const survol = surLa3D ? viser(place) : null;
    useNavigation.getState().survoler(survol);
    gl.domElement.style.cursor = survol === null ? "" : "pointer";
    if (eclairage.avancer(survol, delta, mouvementReduit())) invalidate();
  });
  return null;
}
