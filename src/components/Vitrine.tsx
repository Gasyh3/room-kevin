"use client";

import dynamic from "next/dynamic";
import { Component, type ReactNode, useSyncExternalStore } from "react";
import { Message } from "./Message";
import { Repli } from "./Repli";

const attente = <Message>Chargement…</Message>;

// three et React Three Fiber sont dans ce morceau, chargé après la page et jamais sur le serveur.
const Scene = dynamic(() => import("./Scene"), { ssr: false, loading: () => attente });

class BarriereErreur extends Component<{ children: ReactNode }, { echec: boolean }> {
  state = { echec: false };

  static getDerivedStateFromError() {
    return { echec: true };
  }

  render() {
    if (this.state.echec)
      return <Repli>L&apos;affichage 3D a échoué. Recharge la page pour réessayer.</Repli>;
    return this.props.children;
  }
}

function webglDisponible(): boolean {
  const gl = document.createElement("canvas").getContext("webgl2");
  gl?.getExtension("WEBGL_lose_context")?.loseContext();
  return gl !== null;
}

type Affichage = "attente" | "texte" | "sans-webgl" | "salon";
let affichage: Affichage | undefined;

/** Décidé une fois, avant de charger la 3D : elle pèse un demi-mégaoctet. */
function lireAffichage(): Affichage {
  if (document.documentElement.dataset.mode === "texte") return "texte";
  return (affichage ??= webglDisponible() ? "salon" : "sans-webgl");
}
const jamais = () => () => {};

export function Vitrine() {
  switch (useSyncExternalStore(jamais, lireAffichage, (): Affichage => "attente")) {
    case "attente":
      return attente;
    case "texte":
      return null;
    case "sans-webgl":
      return <Repli>Ton navigateur ne peut pas afficher la 3D (WebGL 2 est absent ou désactivé).</Repli>;
    case "salon":
      return (
        <BarriereErreur>
          <Scene />
        </BarriereErreur>
      );
  }
}
