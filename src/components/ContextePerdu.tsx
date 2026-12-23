"use client";

import { useThree } from "@react-three/fiber";
import { useEffect, useRef } from "react";

/** Temps laissé au navigateur pour rétablir le contexte, page visible, en millisecondes. */
const DELAI = 3000;

/**
 * Contexte WebGL perdu en route : mémoire épuisée, pilote relancé. three le reprend seul si le navigateur le rétablit.
 * Sinon, `onPerdu`. Page cachée, on ne compte pas : un téléphone ne le rétablit souvent qu'au retour sur la page.
 */
export function ContextePerdu({ onPerdu }: { onPerdu: () => void }) {
  const gl = useThree((s) => s.gl);
  const invalidate = useThree((s) => s.invalidate);
  const prevenir = useRef(onPerdu);
  useEffect(() => {
    prevenir.current = onPerdu;
  }, [onPerdu]);

  useEffect(() => {
    const toile = gl.domElement;
    let perdu = gl.getContext().isContextLost();
    let minuterie: ReturnType<typeof setTimeout> | undefined;
    const compter = () => {
      clearTimeout(minuterie);
      if (perdu && !document.hidden) minuterie = setTimeout(() => prevenir.current(), DELAI);
    };
    const perdre = () => {
      perdu = true;
      compter();
    };
    const retablir = () => {
      perdu = false;
      compter();
      invalidate();
    };
    compter();
    toile.addEventListener("webglcontextlost", perdre);
    toile.addEventListener("webglcontextrestored", retablir);
    document.addEventListener("visibilitychange", compter);
    return () => {
      clearTimeout(minuterie);
      toile.removeEventListener("webglcontextlost", perdre);
      toile.removeEventListener("webglcontextrestored", retablir);
      document.removeEventListener("visibilitychange", compter);
    };
  }, [gl, invalidate]);
  return null;
}
