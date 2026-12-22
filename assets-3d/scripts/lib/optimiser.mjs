// Compression meshopt d'un GLB de Kevin's Room, objets __anim_* exclus de la quantification des positions
// (CONVENTIONS §9). Repris tel quel du projet frère « Maternelle 3D » (scripts/lib/optimiser.mjs, lui-même issu de
// l'étape A15 de « 3D gestion ») : même version de gltf-transform (4.5.1), même méthode, aucun nom en dur.
//
// Lancement (par lib/optimiser.sh, depuis la racine du dépôt, version épinglée dans optimiser.sh) :
//   npx --yes -p @gltf-transform/cli@4.5.1 node assets-3d/scripts/lib/optimiser.mjs <entrée.glb> <sortie.glb>
// L'entrée est la sortie de `gltf-transform optimize ... --compress false --prune false` (textures déjà en WebP,
// empties gardés). Ce script fait l'étape que `--compress meshopt` ferait, avec les fonctions de
// @gltf-transform/functions (même version que la CLI, chargées depuis le cache de npx) :
//   meshopt({ level: 'high' }) = reorder({ target: 'size' }) + quantize(POSITION 14 bits, NORMAL 8… ; volume
//   « mesh ») + EXT_meshopt_compression (méthode FILTER) à l'écriture.
//
// Pourquoi : quantize() ramène les positions de chaque maillage dans [-1, 1] autour du centre de sa boîte
// englobante et reporte ce centre et l'échelle dans la translation et l'échelle du nœud (functions 4.5.1,
// transformMeshParents). L'origine d'un nœud animé ne serait plus son pivot. Ici, les positions des maillages
// __anim_* restent en float32 dans leur repère d'origine et leur nœud garde exactement sa translation, sa
// rotation et son échelle. Le reste est quantifié : ces nœuds-là portent la correction (translation, échelle) et
// l'application ne doit pas réécrire leur position ni leur échelle (CONVENTIONS §12).

import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";

function dossierModules() {
  // npx -p @gltf-transform/cli@x.y.z place node_modules/.bin du paquet en tête du PATH.
  for (const d of (process.env.PATH || "").split(path.delimiter)) {
    if (!/node_modules[\\/]\.bin$/.test(d)) continue;
    if (["gltf-transform", "gltf-transform.cmd"].some((f) => fs.existsSync(path.join(d, f)))) return path.dirname(d);
  }
  throw new Error("@gltf-transform/cli introuvable : lancer par `npx --yes -p @gltf-transform/cli@<version> node ...`");
}

const modules = dossierModules();
const exiger = createRequire(path.join(modules, "optimiser.cjs"));
const { NodeIO, Node } = exiger("@gltf-transform/core");
const { ALL_EXTENSIONS, EXTMeshoptCompression } = exiger("@gltf-transform/extensions");
const { reorder, quantize, MESHOPT_DEFAULTS } = exiger("@gltf-transform/functions");
const { MeshoptEncoder, MeshoptDecoder } = await import(pathToFileURL(path.join(modules, "meshoptimizer", "index.js")).href);
const versions = ["@gltf-transform/cli", "@gltf-transform/core", "@gltf-transform/functions", "meshoptimizer"].map(
  (p) => `${p} ${JSON.parse(fs.readFileSync(path.join(modules, p, "package.json"), "utf8")).version}`,
);

const [entree, sortie] = process.argv.slice(2);
if (!entree || !sortie) throw new Error("usage : optimiser.mjs <entrée.glb> <sortie.glb>");

await MeshoptEncoder.ready;
await MeshoptDecoder.ready;
const io = new NodeIO()
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ "meshopt.encoder": MeshoptEncoder, "meshopt.decoder": MeshoptDecoder });
const doc = await io.read(entree);
const racine = doc.getRoot();
console.log(`[optimiser] ${versions.join(" · ")}`);
console.log(`[optimiser] ${entree} → ${sortie}`);

// Options de meshopt() réglage « high » (functions 4.5.1, src/meshopt.ts), recopiées telles quelles.
const options = { ...MESHOPT_DEFAULTS, encoder: MeshoptEncoder };
const pattern = /^(POSITION|TEXCOORD|JOINTS|WEIGHTS|COLOR)(_\d+)?$/;
const patternTargets = /^(POSITION|TEXCOORD|JOINTS|WEIGHTS|COLOR|NORMAL|TANGENT)(_\d+)?$/;
const quantizeNormal = Math.min(options.quantizeNormal, 8);
if (options.level !== "high") throw new Error(`réglage meshopt inattendu : ${options.level}`);

await doc.transform(reorder({ encoder: MeshoptEncoder, target: "size" }));

// État des __anim_* après reorder (ordre des sommets définitif), avant quantize.
const anims = racine.listNodes().filter((n) => n.getName().includes("__anim_"));
const etat = anims.map((n) => {
  const mesh = n.getMesh();
  if (!mesh) throw new Error(`${n.getName()} sans maillage`);
  const parents = mesh.listParents().filter((p) => p instanceof Node);
  if (parents.length !== 1) throw new Error(`${n.getName()} : maillage partagé par ${parents.length} nœuds`);
  if (n.listChildren().length) throw new Error(`${n.getName()} : nœud avec enfants`);
  return {
    noeud: n,
    t: n.getTranslation().slice(),
    r: n.getRotation().slice(),
    s: n.getScale().slice(),
    prims: mesh.listPrimitives().map((p) => {
      const pos = p.getAttribute("POSITION");
      if (pos.getComponentType() !== 5126 || pos.getNormalized()) throw new Error(`${n.getName()} : POSITION non flottant`);
      return { prim: p, tableau: pos.getArray().slice(), buffer: pos.getBuffer(), nom: pos.getName() };
    }),
  };
});

await doc.transform(quantize({ ...options, pattern, patternTargets, quantizeNormal }));

// Restauration : positions flottantes d'origine et transformation exacte du nœud.
let ecartMax = 0;
for (const e of etat) {
  const n = e.noeud;
  // Correction appliquée par quantize au nœud : M_après = M_avant · T(offset) · S(échelle).
  const tq = n.getTranslation(), sq = n.getScale();
  for (const { prim, tableau, buffer, nom } of e.prims) {
    const quant = prim.getAttribute("POSITION");
    const compte = tableau.length / 3;
    if (quant.getCount() !== compte) throw new Error(`${n.getName()} : nombre de sommets changé par quantize`);
    // Contrôle d'ordre et de valeur : chaque sommet, quantifié (nœud corrigé) puis flottant (nœud d'origine),
    // exprimé dans le repère du parent ; l'écart ne doit venir que de la quantification 14 bits.
    const el = [0, 0, 0];
    for (let i = 0; i < compte; i++) {
      quant.getElement(i, el);
      const local = [0, 1, 2].map((k) => el[k] * sq[k]);
      const apres = rot(n.getRotation(), local).map((v, k) => v + tq[k]);
      const avant = rot(e.r, [0, 1, 2].map((k) => tableau[i * 3 + k] * e.s[k])).map((v, k) => v + e.t[k]);
      ecartMax = Math.max(ecartMax, Math.hypot(...apres.map((v, k) => v - avant[k])));
    }
    const acc = doc.createAccessor(nom).setType("VEC3").setArray(tableau).setBuffer(buffer);
    prim.setAttribute("POSITION", acc);
    if (!quant.listParents().some((p) => p !== racine)) quant.dispose();
  }
  console.log(
    `[optimiser] ${n.getName()} : quantize aurait mis T (${tq.map((v) => v.toFixed(4)).join(", ")}) · ` +
      `S (${sq.map((v) => v.toFixed(4)).join(", ")}) ; rétabli T (${e.t.map((v) => v.toFixed(4)).join(", ")}) · ` +
      `S (${e.s.map((v) => v.toFixed(4)).join(", ")})`,
  );
  n.setTranslation(e.t).setRotation(e.r).setScale(e.s);
}
if (ecartMax > 0.001) throw new Error(`sommets __anim_ déplacés de ${(ecartMax * 1000).toFixed(3)} mm par quantize (ordre ?)`);

// A07 : quantize() copie le skin de chaque nœud skinné (sa correction va dans les matrices inverses) et laisse
// l'original orphelin ; on retire les skins qu'aucun nœud n'utilise. Sans effet sur un GLB sans squelette.
const skins = new Set(racine.listNodes().map((n) => n.getSkin()).filter(Boolean));
for (const s of racine.listSkins()) {
  if (skins.has(s)) continue;
  const ibm = s.getInverseBindMatrices();
  s.dispose();
  if (ibm && !ibm.listParents().some((p) => p !== racine)) ibm.dispose();
}
if (skins.size) console.log(`[optimiser] ${skins.size} skin(s) utilisé(s), ${racine.listSkins().length} écrit(s)`);

doc.createExtension(EXTMeshoptCompression)
  .setRequired(true)
  .setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });

await io.write(sortie, doc);

console.log(
  `[optimiser] ${etat.length} nœud(s) __anim_ en float32 ; écart max quantifié / flottant ${(ecartMax * 1000).toFixed(3)} mm`,
);
console.log(`[optimiser] écrit : ${sortie} (${fs.statSync(sortie).size} octets, entrée ${fs.statSync(entree).size} octets)`);

function rot(q, v) {
  // rotation d'un vecteur par un quaternion [x, y, z, w]
  const [x, y, z, w] = q;
  const [vx, vy, vz] = v;
  const ix = w * vx + y * vz - z * vy, iy = w * vy + z * vx - x * vz, iz = w * vz + x * vy - y * vx, iw = -x * vx - y * vy - z * vz;
  return [
    ix * w + iw * -x + iy * -z - iz * -y,
    iy * w + iw * -y + iz * -x - ix * -z,
    iz * w + iw * -z + ix * -y - iy * -x,
  ];
}
