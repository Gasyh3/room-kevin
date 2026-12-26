import {
  type Camera,
  type Mesh,
  type Object3D,
  Raycaster,
  type SkinnedMesh,
  type Vector2,
  Vector3,
} from "three";

interface ZoneVisee {
  cible: string;
  /** Boîte de clic, invisible. */
  volume: Object3D;
  /** Nœuds de la zone : ses `objets` et son `meuble`. */
  noeuds: readonly Object3D[];
}

/** Ce que touche le rayon : une zone, la structure de la pièce, ou un décor qui n'est pas cliquable. */
type Role = { zone: string } | "structure" | "decor";

/**
 * Trouve la zone visée par le pointeur : celle du premier objet visible sous lui. Un décor (canapé, fauteuil,
 * affiche, plante, tapis, guitare, personnage) arrête le rayon. Sur la structure nue (mur, sol), la boîte de clic la
 * plus proche prend le relais : un objet fin reste facile à viser.
 */
export class Visee {
  private readonly rayon = new Raycaster();
  private readonly rayons = new Map<SkinnedMesh, number>();
  private readonly roles = new Map<Object3D, Role>();

  constructor(
    salon: Object3D,
    private readonly zones: readonly ZoneVisee[],
    private readonly personnage: Object3D,
  ) {
    const visiter = (o: Object3D, herite: Role) => {
      // Boîtes de clic, y compris celles que l'application ignore : le rayon les traverse.
      if (o.userData.cliquable) return;
      const zone = zones.find((z) => z.noeuds.includes(o));
      const decor = o.userData.meuble || o.userData.petit_objet;
      const role: Role = zone ? { zone: zone.cible } : decor ? "decor" : herite;
      if ((o as Mesh).isMesh) this.roles.set(o, role);
      for (const enfant of o.children) visiter(enfant, role);
    };
    visiter(salon, "structure");
  }

  /** `cible` de la zone visée au point de l'écran donné, de −1 à 1 ; `null` s'il n'y en a pas. */
  viser(point: Vector2, camera: Camera): string | null {
    this.rayon.setFromCamera(point, camera);
    const [touche] = this.rayon.intersectObjects([...this.roles.keys()], false);
    const role = touche ? this.roles.get(touche.object)! : "structure";
    if (role === "decor") return null;
    const distance = touche?.distance ?? Infinity;
    const cible = role === "structure" ? this.volumeVise(distance) : role.zone;
    return cible !== null && this.personnageDevant(distance) ? null : cible;
  }

  private volumeVise(distance: number): string | null {
    const [touche] = this.rayon.intersectObjects(
      this.zones.map((z) => z.volume),
      false,
    );
    if (!touche || touche.distance > distance) return null;
    return this.zones.find((z) => z.volume === touche.object)!.cible;
  }

  /**
   * three garde la sphère englobante du premier calcul, alors que les os déplacent le corps. La recalculer lit tous
   * les sommets, trop lent à chaque image : on la recentre sur les os, deux fois plus grande pour toute pose.
   */
  private suivreLesOs(corps: SkinnedMesh) {
    let rayon = this.rayons.get(corps);
    if (rayon === undefined) {
      corps.computeBoundingSphere();
      rayon = 2 * corps.boundingSphere!.radius;
      this.rayons.set(corps, rayon);
    }
    const { bones } = corps.skeleton;
    const centre = new Vector3();
    for (const os of bones) centre.add(new Vector3().setFromMatrixPosition(os.matrixWorld));
    corps.boundingSphere!.set(corps.worldToLocal(centre.divideScalar(bones.length)), rayon);
  }

  private personnageDevant(distance: number): boolean {
    const visibles: Object3D[] = [];
    this.personnage.traverseVisible((o) => {
      if (!(o as Mesh).isMesh) return;
      if ((o as SkinnedMesh).isSkinnedMesh) this.suivreLesOs(o as SkinnedMesh);
      visibles.push(o);
    });
    const [touche] = this.rayon.intersectObjects(visibles, false);
    return touche !== undefined && touche.distance < distance;
  }
}
