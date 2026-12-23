// Compare une face du salon, telle qu'on la voit à l'écran, à l'image d'origine.
import { readFileSync } from "node:fs";
import type { Page } from "@playwright/test";
import { Matrix4, Vector3 } from "three";
import type { Point } from "../../src/lib/extras";
import { lireGlb, noeudGlb } from "./reference";

export const POCHETTES = {
  1: "/images/hobbys/luv-sic-part-2.webp",
  2: "/images/hobbys/starboy.webp",
  3: "/images/hobbys/live-love-asap.webp",
};
export const JEUX = ["elden-ring", "league-of-legends", "gta-vi", "nba-2k27"].map(
  (n) => `/images/hobbys/${n}.webp`,
);
export const FACES = [1, 2, 3].map((r) => `salon__pochette_${r}_image`).concat("salon__ecran");

/** Attend que toutes les images des faces soient posées (ou en échec), puis dessinées. */
export async function imagesPosees(page: Page) {
  await page.waitForFunction(() => window.__room!.images.pretes, null, { timeout: 30_000 });
  await page.evaluate(
    () => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(() => ok(null)))),
  );
}

/** Coins (u, v) = (0, 0), (1, 0) et (0, 1) de la face, dans la scène : u vers la droite, v vers le bas. */
async function coins(nom: string): Promise<Point[]> {
  const noeud = noeudGlb(await lireGlb("salon"), nom);
  const [primitive] = noeud.getMesh()!.listPrimitives();
  const [uv, positions] = ["TEXCOORD_0", "POSITION"].map((a) => primitive!.getAttribute(a)!);
  const monde = new Matrix4().fromArray(noeud.getWorldMatrix());
  return [
    [0, 0],
    [1, 0],
    [0, 1],
  ].map(([u, v]) => {
    for (let i = 0; i < uv!.getCount(); i++) {
      const [a, b] = uv!.getElement(i, [] as number[]);
      if (Math.abs(a! - u!) < 0.01 && Math.abs(b! - v!) < 0.01)
        return new Vector3(...(positions!.getElement(i, [] as number[]) as [number, number, number]))
          .applyMatrix4(monde)
          .toArray();
    }
    throw new Error(`Coin absent sur ${nom}`);
  });
}

/**
 * Écart moyen par canal (0 à 255) entre la face à l'écran et le fichier, sur une grille de 12 × 12 : image dans le
 * bon sens, en miroir, tête en bas. `teinte` : couleur moyenne à l'écran, puis dans le fichier.
 */
export async function comparer(page: Page, nom: string, src: string) {
  const points = await coins(nom);
  const capture = (await page.screenshot({ animations: "allow" })).toString("base64");
  const fichier = readFileSync(`public${src}`).toString("base64");
  return page.evaluate(
    async ([capture, fichier, points]) => {
      const N = 12;
      const lire = (base64: string, type: string) =>
        createImageBitmap(new Blob([Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))], { type }));
      const [ecran, image] = await Promise.all([lire(capture, "image/png"), lire(fichier, "image/webp")]);
      const [o, u, v] = points.map((p) => {
        const [x, y] = window.__room!.projeter(p);
        return [((x + 1) / 2) * ecran.width, ((1 - y) / 2) * ecran.height] as const;
      }) as [readonly [number, number], readonly [number, number], readonly [number, number]];
      const toile = (l: number, h: number) =>
        new OffscreenCanvas(l, h).getContext("2d", { willReadFrequently: true })!;
      // La caméra est orthographique : la face se redresse par une transformation affine.
      const T = 96;
      const redresse = toile(T, T);
      const [a, b, c, d] = [u[0] - o[0], u[1] - o[1], v[0] - o[0], v[1] - o[1]].map((x) => x / T) as [
        number,
        number,
        number,
        number,
      ];
      redresse.setTransform(new DOMMatrix([a, b, c, d, o[0], o[1]]).inverse());
      redresse.drawImage(ecran, 0, 0);
      const origine = toile(T, T);
      origine.drawImage(image, 0, 0, T, T);
      const grille = (t: OffscreenCanvasRenderingContext2D) => {
        const { data } = t.getImageData(0, 0, T, T);
        const cote = T / N;
        return Array.from({ length: N * N }, (_, k) => {
          const somme = [0, 0, 0];
          for (let y = 0; y < cote; y++)
            for (let x = 0; x < cote; x++) {
              const i = 4 * ((Math.floor(k / N) * cote + y) * T + (k % N) * cote + x);
              for (let n = 0; n < 3; n++) somme[n]! += data[i + n]! / cote ** 2;
            }
          return somme;
        });
      };
      const [vue, vraie] = [grille(redresse), grille(origine)];
      const ecart = (place: (x: number, y: number) => number) => {
        const liste = vue.flatMap((couleur, k) =>
          couleur.map((c, n) => Math.abs(c - vraie[place(k % N, Math.floor(k / N))]![n]!)),
        );
        return liste.reduce((s, e) => s + e, 0) / liste.length;
      };
      const moyenne = (g: number[][]) =>
        [0, 1, 2].map((n) => Math.round(g.reduce((s, c) => s + c[n]!, 0) / g.length));
      return {
        droit: ecart((x, y) => y * N + x),
        miroir: ecart((x, y) => y * N + N - 1 - x),
        renverse: ecart((x, y) => (N - 1 - y) * N + x),
        teinte: [moyenne(vue), moyenne(vraie)],
        taille: [Math.hypot(a, b) * T, Math.hypot(c, d) * T].map(Math.round),
      };
    },
    [capture, fichier, points] as const,
  );
}
