import { Color, type Material, type Mesh, type MeshStandardMaterial, type Object3D } from "three";
import type { Reglages } from "./ambiance";

/** Couleur de la lueur ajoutée au survol, pour les objets noirs que le gain ne change pas. */
const LUEUR = new Color("#fff0dc");

/** Durée de la transition, en secondes. */
export const DUREE_ECLAIRAGE = 0.18;

interface Eclaire {
  materiau: MeshStandardMaterial;
  couleur: Color;
  /** Émet déjà dans le modèle (écran allumé, tour) : le survol n'y touche pas. */
  brille: boolean;
}

interface ZoneAEclairer {
  cible: string;
  noeuds: readonly Object3D[];
}

/**
 * Éclaire une zone sans toucher au reste : chaque zone reçoit une copie de ses matériaux. Une copie partage ses
 * textures et son programme avec l'original : rien de plus dans la mémoire de la carte graphique. Les faces imagées
 * (`Imagerie`) changent de matériau ensuite : elles sortent ainsi de l'éclairage.
 */
export class Eclairage {
  private readonly zones = new Map<string, { niveau: number; materiaux: Eclaire[] }>();

  constructor(
    zones: readonly ZoneAEclairer[],
    private force: Reglages["survol"],
  ) {
    for (const { cible, noeuds } of zones) {
      const copies = new Map<Material, MeshStandardMaterial>();
      const copier = (original: Material) => {
        const copie = copies.get(original) ?? (original.clone() as MeshStandardMaterial);
        copies.set(original, copie);
        return copie;
      };
      for (const n of noeuds)
        n.traverse((o) => {
          const m = o as Mesh;
          if (m.isMesh) m.material = copier(m.material as Material);
        });
      const materiaux = [...copies.values()].map((m) => ({
        materiau: m,
        couleur: m.color.clone(),
        brille: m.emissive.getHex() > 0,
      }));
      for (const { materiau, brille } of materiaux) {
        if (brille) continue;
        materiau.emissive.copy(LUEUR);
        materiau.emissiveIntensity = 0;
      }
      this.zones.set(cible, { niveau: 0, materiaux });
    }
  }

  /** Rapproche chaque zone de son état : allumée si elle est `survol`, éteinte sinon. Vrai s'il reste du chemin. */
  avancer(survol: string | null, delta: number, immediat: boolean): boolean {
    let enCours = false;
    for (const [cible, zone] of this.zones) {
      const but = cible === survol ? 1 : 0;
      if (zone.niveau === but) continue;
      const pas = immediat ? 1 : delta / DUREE_ECLAIRAGE;
      zone.niveau = but > zone.niveau ? Math.min(but, zone.niveau + pas) : Math.max(but, zone.niveau - pas);
      this.appliquer(zone);
      if (zone.niveau !== but) enCours = true;
    }
    return enCours;
  }

  /**
   * Force du survol, réglée par ambiance. Le gain garde le contraste des veines, des dos de livres et des ombres ; la
   * lueur ne se voit que sur les objets sombres.
   */
  regler(force: Reglages["survol"]) {
    this.force = force;
    for (const zone of this.zones.values()) if (zone.niveau > 0) this.appliquer(zone);
  }

  private appliquer({ niveau, materiaux }: { niveau: number; materiaux: Eclaire[] }) {
    for (const { materiau, couleur, brille } of materiaux) {
      materiau.color.copy(couleur).multiplyScalar(1 + (this.force.gain - 1) * niveau);
      if (!brille) materiau.emissiveIntensity = this.force.lueur * niveau;
    }
  }
}
