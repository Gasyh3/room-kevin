"use client";

import { useLayoutEffect } from "react";

/** La 3D n'est pas possible : dit pourquoi, et montre la version texte, déjà dans la page. */
export function Repli({ children }: { children: React.ReactNode }) {
  useLayoutEffect(() => {
    delete document.documentElement.dataset.mode;
  }, []);
  return (
    <p role="alert" className="bg-encre/10 mt-4 rounded-xl p-4">
      {children} Voici la version texte.
    </p>
  );
}
