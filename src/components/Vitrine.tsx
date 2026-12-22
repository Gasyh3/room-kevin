"use client";

import dynamic from "next/dynamic";
import { Component, type ReactNode } from "react";
import { Message } from "./Message";

// three et React Three Fiber sont dans ce morceau, chargé après la page et jamais sur le serveur.
const Scene = dynamic(() => import("./Scene"), {
  ssr: false,
  loading: () => <Message>Chargement…</Message>,
});

class BarriereErreur extends Component<{ children: ReactNode }, { echec: boolean }> {
  state = { echec: false };

  static getDerivedStateFromError() {
    return { echec: true };
  }

  render() {
    if (this.state.echec)
      return <Message erreur>L&apos;affichage 3D a échoué. Recharge la page pour réessayer.</Message>;
    return this.props.children;
  }
}

export function Vitrine() {
  return (
    <BarriereErreur>
      <Scene />
    </BarriereErreur>
  );
}
