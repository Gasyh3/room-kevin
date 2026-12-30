import {
  CanvasTexture,
  type Mesh,
  MeshBasicMaterial,
  type MeshStandardMaterial,
  SRGBColorSpace,
  type Texture,
  TextureLoader,
} from "three";
import { HOBBYS, type Titre } from "./hobbys";
import type { Piece } from "./modeles";

/** Durée de chaque jeu à la télé, en secondes. */
export const DUREE_JEU = 5;
/** Taille de la texture de la télé, en pixels. */
export const TAILLE_TELE = { largeur: 720, hauteur: 405 } as const;

type Faces = Pick<Piece, "pochettes" | "ecran">;
type Titres = Record<"musique" | "jeux_video", readonly Titre[]>;

/** Les UV des faces suivent glTF : v = 0 en haut. */
function regler<T extends Texture>(texture: T): T {
  texture.colorSpace = SRGBColorSpace;
  texture.flipY = false;
  return texture;
}

/**
 * Images posées sur les faces du salon : trois pochettes et la télé, en une seule texture redessinée. Chaque face
 * imagée reçoit un matériau neuf, qu'`Eclairage` ne connaît pas : le survol ne la change donc pas. Une face sans image
 * garde le matériau du modèle, survol compris.
 */
export class Imagerie {
  /** Vrai : la télé ne change plus de jeu (captures et tests). */
  figee = false;
  /** Vrai quand toutes les images sont arrivées, ou ont échoué. */
  prete = false;
  /** Rang de chaque pochette imagée → adresse de son image. */
  readonly pochettes: Record<number, string> = {};
  private readonly jeux: { src: string; image: CanvasImageSource }[] = [];
  private courant = 0;
  private ecoule = 0;
  private tele?: { texture: CanvasTexture; pinceau: CanvasRenderingContext2D };

  constructor(
    private readonly faces: Faces,
    private readonly titres: Titres = HOBBYS,
    private readonly lire: (src: string) => Promise<Texture> = (src) => new TextureLoader().loadAsync(src),
    private readonly creerToile = () => document.createElement("canvas"),
  ) {}

  /** Adresse du jeu affiché à la télé ; `null` tant qu'elle est éteinte. */
  get jeu(): string | null {
    return this.tele ? this.jeux[this.courant]!.src : null;
  }

  /** Charge et pose les images ; `changer` est appelé après chaque pose, pour redessiner. Ne rejette jamais. */
  async charger(changer: () => void) {
    const poses = this.faces.pochettes.map(async ({ rang, face }) => {
      const src = this.titres.musique[rang - 1]?.image?.src;
      const texture = src && (await this.essayer(src));
      if (!texture) return;
      this.poserPochette(face, regler(texture));
      this.pochettes[rang] = src;
      changer();
    });
    await Promise.all([...poses, this.allumer(changer)]);
    this.prete = true;
  }

  /** Fait défiler les jeux. `fixe` (mouvement réduit) : le premier reste affiché. Vrai si l'image a changé. */
  avancer(delta: number, fixe: boolean): boolean {
    if (!this.tele || this.figee) return false;
    this.ecoule = fixe ? 0 : this.ecoule + delta;
    let suivant = fixe ? 0 : this.courant;
    if (this.ecoule >= DUREE_JEU) {
      // Un jeu à la fois, même après une longue pause (onglet caché).
      this.ecoule %= DUREE_JEU;
      suivant = (this.courant + 1) % this.jeux.length;
    }
    if (suivant === this.courant) return false;
    this.courant = suivant;
    this.dessiner();
    return true;
  }

  private async essayer(src: string): Promise<Texture | null> {
    try {
      return await this.lire(src);
    } catch {
      console.warn(`Image non chargée : ${src}`);
      return null;
    }
  }

  /** La pochette reste un objet du salon : elle garde lumière et ombres, sans le voile du tone mapping. */
  private poserPochette(face: Mesh, map: Texture) {
    const materiau = (face.material as MeshStandardMaterial).clone();
    materiau.map = map;
    materiau.color.set("white");
    // Le matériau copié peut porter la lueur d'un survol en cours.
    materiau.emissive.set("black");
    materiau.toneMapped = false;
    (face.material as MeshStandardMaterial).dispose();
    face.material = materiau;
  }

  /** Allume la télé avec les jeux dont l'image est arrivée ; sans aucun, elle reste éteinte. */
  private async allumer(changer: () => void) {
    const { ecran } = this.faces;
    if (!ecran) return;
    const adresses = this.titres.jeux_video.flatMap((t) => (t.image ? [t.image.src] : []));
    const textures = await Promise.all(adresses.map((src) => this.essayer(src)));
    textures.forEach((t, i) => {
      // Seule l'image sert : ces textures-là ne partent jamais sur la carte graphique.
      if (t) this.jeux.push({ src: adresses[i]!, image: t.image as CanvasImageSource });
    });
    if (this.jeux.length === 0) return;
    const toile = this.creerToile();
    toile.width = TAILLE_TELE.largeur;
    toile.height = TAILLE_TELE.hauteur;
    const pinceau = toile.getContext("2d", { alpha: false });
    if (!pinceau) return;
    this.tele = { texture: regler(new CanvasTexture(toile)), pinceau };
    this.dessiner();
    // Ni lumière, ni ombre, ni tone mapping : l'écran émet les couleurs exactes de l'image.
    const { side, shadowSide } = ecran.material as MeshStandardMaterial;
    (ecran.material as MeshStandardMaterial).dispose();
    ecran.material = new MeshBasicMaterial({ map: this.tele.texture, side, shadowSide, toneMapped: false });
    changer();
  }

  private dessiner() {
    const { texture, pinceau } = this.tele!;
    pinceau.drawImage(this.jeux[this.courant]!.image, 0, 0, TAILLE_TELE.largeur, TAILLE_TELE.hauteur);
    texture.needsUpdate = true;
  }
}
