"""C04 — vérification d'un GLB optimisé par lecture du JSON puis réimport dans Blender, comparé au GLB brut.

Lancement (par c04.sh, depuis la racine du dépôt) :
  blender.exe -b --factory-startup --python-exit-code 1 --python assets-3d/scripts/c04_verifier.py -- \
      assets-3d/export/c04_A.glb --brut assets-3d/export/brut/c04_A.glb --textures 3

Contrôles :
  - JSON : une scène, une racine c04_<V>, nœuds sol / mur / toit ; extensions requises EXT_meshopt_compression et
    KHR_mesh_quantization (+ EXT_texture_webp s'il y a des textures) ; pas de KHR_materials_unlit ; textures WebP
    en nombre attendu ; MAT_encre présent et non double face ; chaque maillage a une primitive MAT_encre ;
    occlusionTexture sur tous les matériaux sauf MAT_encre ;
  - réimport (brut et optimisé, scènes vides) : mêmes nœuds, mêmes matériaux, même nombre de triangles que le
    JSON, boîte englobante monde de chaque nœud identique au brut à 1 mm près (la quantification de meshopt
    déplace l'origine des maillages dans la translation et l'échelle des nœuds : on compare en monde) ;
  - taille : repère 1 Mo (ligne ATTENTION au-delà, pas une erreur).
Code de retour 1 au premier écart (lignes ERREUR).
"""

import json
import os
import struct
import sys

import bpy
from mathutils import Vector

REPERE_TAILLE = 1_000_000
TOLERANCE_M = 0.001
erreurs = []


def erreur(msg):
    print(f"ERREUR {msg}")
    erreurs.append(msg)


def ok(msg):
    print(f"OK {msg}")


def lire_json(chemin):
    with open(chemin, "rb") as f:
        donnees = f.read()
    magie, _, _ = struct.unpack_from("<III", donnees, 0)
    if magie != 0x46546C67:
        raise SystemExit(f"ERREUR {chemin} n'est pas un GLB")
    longueur, _type = struct.unpack_from("<II", donnees, 12)
    return json.loads(donnees[20:20 + longueur])


def triangles_json(g):
    total = 0
    for m in g["meshes"]:
        for p in m["primitives"]:
            if "indices" in p:
                total += g["accessors"][p["indices"]]["count"] // 3
            else:
                total += g["accessors"][p["attributes"]["POSITION"]]["count"] // 3
    return total


def reimporter(chemin):
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    bpy.ops.import_scene.gltf(filepath=chemin)
    dg = bpy.context.evaluated_depsgraph_get()
    res = {}
    for o in bpy.context.scene.objects:
        info = {"type": o.type, "materiaux": [], "triangles": 0, "boite": None}
        if o.type == "MESH":
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            me.calc_loop_triangles()
            info["triangles"] = len(me.loop_triangles)
            pts = [o.matrix_world @ v.co for v in me.vertices]
            info["boite"] = (Vector([min(p[i] for p in pts) for i in range(3)]),
                             Vector([max(p[i] for p in pts) for i in range(3)]))
            info["materiaux"] = sorted(m.name for m in o.data.materials if m)
            ev.to_mesh_clear()
        res[o.name] = info
    images = sorted((im.name, tuple(im.size)) for im in bpy.data.images if im.size[0] > 0)
    return res, images


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    opt = args[0]
    brut = args[args.index("--brut") + 1]
    nb_textures = int(args[args.index("--textures") + 1])
    module = os.path.splitext(os.path.basename(opt))[0]
    print(f"VERIFICATION {module} : {opt} (brut {brut})")

    g = lire_json(opt)
    requises = set(g.get("extensionsRequired", []))
    utilisees = set(g.get("extensionsUsed", []))
    print(f"extensions requises : {sorted(requises)} · utilisées : {sorted(utilisees)}")
    attendues = {"EXT_meshopt_compression", "KHR_mesh_quantization"} | ({"EXT_texture_webp"} if nb_textures else set())
    if attendues - requises:
        erreur(f"extensions requises manquantes : {sorted(attendues - requises)}")
    else:
        ok("extensions requises")
    if "KHR_materials_unlit" in utilisees:
        erreur("KHR_materials_unlit présent (les objets doivent réagir aux lumières)")
    else:
        ok("pas de KHR_materials_unlit")
    if len(g.get("scenes", [])) != 1:
        erreur(f"{len(g.get('scenes', []))} scènes")
    racines = [g["nodes"][i]["name"] for i in g["scenes"][0]["nodes"]]
    if racines != [module]:
        erreur(f"racine(s) {racines}, attendu [{module}]")
    noms = sorted(n.get("name", "?") for n in g["nodes"])
    attendus = sorted([module] + [f"{module}__{r}" for r in ("sol", "mur", "toit")])
    if noms != attendus:
        erreur(f"nœuds {noms}, attendus {attendus}")
    else:
        ok(f"nœuds {noms}")
    print(f"NOEUDS extras racine : {g['nodes'][g['scenes'][0]['nodes'][0]].get('extras')}")
    if g.get("cameras") or "KHR_lights_punctual" in utilisees:
        erreur("caméra ou lumière exportée")

    mats = g["materials"]
    noms_mats = [m["name"] for m in mats]
    print(f"MATERIAUX {noms_mats}")
    if "MAT_encre" not in noms_mats:
        erreur("MAT_encre absent")
    for m in mats:
        if m["name"] == "MAT_encre":
            if m.get("doubleSided"):
                erreur("MAT_encre double face (la coque cacherait l'objet)")
            continue
        if "occlusionTexture" not in m:
            erreur(f"{m['name']} sans occlusionTexture")
    i_encre = noms_mats.index("MAT_encre") if "MAT_encre" in noms_mats else -1
    for me in g["meshes"]:
        if not any(p.get("material") == i_encre for p in me["primitives"]):
            erreur(f"maillage {me.get('name')} sans primitive MAT_encre (coque)")
    if not erreurs:
        ok("coque inversée MAT_encre sur chaque maillage")

    textures = g.get("textures", [])
    images = g.get("images", [])
    formats = sorted({im.get("mimeType", "?") for im in images})
    print(f"TEXTURES {len(textures)} · images {len(images)} · formats {formats}")
    if len(images) != nb_textures:
        erreur(f"{len(images)} images, attendu {nb_textures}")
    if images and formats != ["image/webp"]:
        erreur(f"formats d'image {formats}, attendu image/webp")
    tri_json = triangles_json(g)

    rb, im_b = reimporter(brut)
    ro, im_o = reimporter(opt)
    if sorted(rb) != sorted(ro):
        erreur(f"objets réimportés différents : brut {sorted(rb)} / optimisé {sorted(ro)}")
    tri_reimport = sum(i["triangles"] for i in ro.values())
    print(f"REIMPORT objets {sorted(ro)} · triangles JSON {tri_json} · réimport {tri_reimport} · "
          f"brut {sum(i['triangles'] for i in rb.values())}")
    if tri_json != tri_reimport:
        erreur(f"triangles JSON {tri_json} ≠ réimport {tri_reimport}")
    ecart_max = 0.0
    for nom, io in ro.items():
        ib = rb.get(nom)
        if ib is None or io["type"] != "MESH":
            continue
        if io["triangles"] != ib["triangles"]:
            erreur(f"{nom} : triangles {io['triangles']} ≠ brut {ib['triangles']}")
        if io["materiaux"] != ib["materiaux"]:
            erreur(f"{nom} : matériaux {io['materiaux']} ≠ brut {ib['materiaux']}")
        e = max(max(abs(a - b) for a, b in zip(io["boite"][k], ib["boite"][k])) for k in (0, 1))
        ecart_max = max(ecart_max, e)
        print(f"ORIGINE {nom} : boîte monde min {tuple(round(v, 4) for v in io['boite'][0])} max "
              f"{tuple(round(v, 4) for v in io['boite'][1])} · écart au brut {e * 1000:.3f} mm · "
              f"matériaux {io['materiaux']}")
    if ecart_max > TOLERANCE_M:
        erreur(f"boîtes englobantes déplacées de {ecart_max * 1000:.3f} mm (> {TOLERANCE_M * 1000:.0f} mm)")
    else:
        ok(f"positions conservées après quantification (écart max {ecart_max * 1000:.3f} mm)")
    print(f"IMAGES réimportées (optimisé) : {im_o}")
    if len(im_o) != nb_textures:
        erreur(f"{len(im_o)} images réimportées, attendu {nb_textures}")

    taille, taille_brut = os.path.getsize(opt), os.path.getsize(brut)
    print(f"TAILLE {module} : brut {taille_brut} octets · optimisé {taille} octets")
    if taille > REPERE_TAILLE:
        print(f"ATTENTION {module} : {taille} octets > repère {REPERE_TAILLE}")

    if erreurs:
        print(f"VERIFICATION {module} : {len(erreurs)} erreur(s)")
        raise SystemExit(1)
    print(f"VERIFICATION {module} : OK")


main()
