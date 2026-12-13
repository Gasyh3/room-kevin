"""C09 — vérification d'un GLB optimisé : lecture du JSON, décodage des textures embarquées, réimport dans
Blender et comparaison au GLB brut.

Lancement (par c09.sh, depuis la racine du dépôt) :
  blender.exe -b --factory-startup --python-exit-code 1 --python assets-3d/scripts/c09_verifier.py -- \
      assets-3d/export/c09_webp.glb --brut assets-3d/export/brut/c09.glb --format webp

Contrôles :
  - JSON : une scène, racine c09, nœuds sol / mur / toit ; extensions requises (meshopt, quantification, WebP ou
    KTX2) ; pas de KHR_materials_unlit ; ni caméra ni lumière ; matériaux PBR métal/rugosité : MAT_mur et MAT_toit
    avec couleur, normale et metallicRoughness sur TEXCOORD_0 et occlusion sur TEXCOORD_1, MAT_sol avec occlusion
    sur TEXCOORD_1 ; métal = 0 ; chaque primitive porte NORMAL, TEXCOORD_0 et TEXCOORD_1 ; 9 textures ;
  - textures (WebP seulement, Blender ne lit pas le KTX2) : décodées depuis le GLB, puis
      * convention des normales (corrélation avec la carte de hauteur gardée dans blend/cuisson_c09/ : OpenGL
        attendu, DirectX = erreur) ;
      * couleur moyenne du toit (après compression) ;
      * raccord des textures répétables (indice de couture, voir pbr.indice_raccord) ;
  - réimport (brut et optimisé, scènes vides) : mêmes nœuds, matériaux et triangles, boîtes englobantes monde
    identiques au brut à 1 mm près ;
  - tableau TEXTURE : poids dans le GLB et mémoire graphique estimée (mipmaps comprises : × 4/3) :
      décompressée RGBA8 (WebP, PNG) = 4 o/px ; KTX2 ETC1S → BC1/ETC1 = 0,5 o/px ; UASTC → BC7/ASTC = 1 o/px ;
  - taille : repère 1 Mo (ligne ATTENTION au-delà).
Code de retour 1 au premier écart (lignes ERREUR).
"""

import json
import os
import struct
import sys

import bpy
import numpy as np
from mathutils import Vector

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "lib"))
sys.path.insert(0, ICI)   # c09_test (réglages et fonctions de rendu des coutures)
import pbr  # noqa: E402

ASSETS = os.path.dirname(ICI)
CUISSON = os.path.join(ASSETS, "blend", "cuisson_c09")
DECODE = os.path.join(ASSETS, "controle", "textures_c09")
REPERE_TAILLE = 1_000_000
TOLERANCE_M = 0.001
# 7 images : couleur, normale et ORM du mur et du toit, AO du sol. L'exporteur de Blender regroupe de lui-même
# l'AO (canal R, lue en TEXCOORD_1) et la rugosité (canal G, lue en TEXCOORD_0) d'un matériau dans UNE image :
# même taille, lecture pixel à pixel, donc correct (three.js clone la texture pour le canal UV 1, même source).
NB_TEXTURES = 7
# Couture après compression : écart moyen à la couture comparé à celui de la texture avant compression
# (blend/cuisson_c09/) ; au-delà de SEUIL_COUTURE niveaux sur 255 de plus, la compression a créé une couture.
# Alerte au-delà de 2 niveaux ; erreur au-delà de 12 (discontinuité nettement visible). Entre les deux, on juge
# sur le rendu coutures_<rôle>_zoom_webp.png (mêmes réglages que coutures_<rôle>_zoom.png, textures du GLB).
SEUIL_COUTURE = 2.0
SEUIL_COUTURE_ERREUR = 12.0
APERCUS = os.path.join(ASSETS, "apercus", "c09")
CARTE_REFERENCE = {"baseColorTexture": ("couleur", slice(0, 3)), "normalTexture": ("normale", slice(0, 3)),
                   "metallicRoughnessTexture": ("rugosite", slice(1, 2))}
erreurs = []


def erreur(msg):
    print(f"ERREUR {msg}")
    erreurs.append(msg)


def ok(msg):
    print(f"OK {msg}")


def lire_glb(chemin):
    with open(chemin, "rb") as f:
        donnees = f.read()
    magie, _, _ = struct.unpack_from("<III", donnees, 0)
    if magie != 0x46546C67:
        raise SystemExit(f"ERREUR {chemin} n'est pas un GLB")
    lj, _ = struct.unpack_from("<II", donnees, 12)
    g = json.loads(donnees[20:20 + lj])
    debut_bin = 20 + lj
    binaire = b""
    if debut_bin < len(donnees):
        lb, _ = struct.unpack_from("<II", donnees, debut_bin)
        binaire = donnees[debut_bin + 8:debut_bin + 8 + lb]
    return g, binaire


def octets_image(g, binaire, i_image):
    bv = g["bufferViews"][g["images"][i_image]["bufferView"]]
    debut = bv.get("byteOffset", 0)
    return binaire[debut:debut + bv["byteLength"]]


def source_texture(tex):
    ext = tex.get("extensions", {})
    for nom in ("EXT_texture_webp", "KHR_texture_basisu", "EXT_texture_avif"):
        if nom in ext:
            return ext[nom]["source"]
    return tex["source"]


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
        info = {"type": o.type, "materiaux": [], "triangles": 0, "boite": None, "uv": []}
        if o.type == "MESH":
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            me.calc_loop_triangles()
            info["triangles"] = len(me.loop_triangles)
            pts = [o.matrix_world @ v.co for v in me.vertices]
            info["boite"] = (Vector([min(p[i] for p in pts) for i in range(3)]),
                             Vector([max(p[i] for p in pts) for i in range(3)]))
            info["materiaux"] = sorted(m.name for m in o.data.materials if m)
            info["uv"] = [u.name for u in o.data.uv_layers]
            ev.to_mesh_clear()
        res[o.name] = info
    return res


def charger_decodee(nom, octets, extension):
    """Écrit l'image extraite du GLB dans controle/ (non versionné) et la décode avec Blender."""
    os.makedirs(DECODE, exist_ok=True)
    chemin = os.path.join(DECODE, f"{nom}.{extension}")
    with open(chemin, "wb") as f:
        f.write(octets)
    img = bpy.data.images.load(chemin, check_existing=False)
    img.colorspace_settings.name = "Non-Color"     # lire les valeurs encodées telles quelles
    return pbr.lire_pixels(img)


def charger_reference(nom):
    chemin = os.path.join(CUISSON, nom)
    if not os.path.exists(chemin):
        erreur(f"référence absente : {chemin} (lancer d'abord c09_test.py)")
        return None
    img = bpy.data.images.load(chemin, check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    return pbr.lire_pixels(img)


def rendre_coutures_decodees(chemins):
    """Même rendu que coutures_<rôle>_zoom.png (c09_test.py) mais avec les textures DÉCODÉES du GLB optimisé :
    montre si la compression a fait apparaître une couture au croisement des répétitions."""
    import c09_test as t   # main() n'est lancé que si c09_test est le script principal
    import outils
    scene = bpy.context.scene
    col = outils.collection("APERCU_WEBP")
    t.regler_rendu(scene, (800, 800))
    t.monde_apercu(scene, "#808080", "#E8EEF5", 0.35)
    t.soleil("APERCU_soleil_rasant", col, 3.0, (55.0, 0.0, 180.0))
    cam = t.camera_ortho("APERCU_camera_dessus", col, (0.0, 0.0, 0.0))
    scene.camera = cam
    cam.data.ortho_scale = 2.0 * 0.5 / t.REPETITION_M
    cam.location = (1.0, 1.0, 5.0)
    for role in ("mur", "toit"):
        imgs = {}
        for cle, canal, espace in (("couleur", "baseColorTexture", "sRGB"), ("normale", "normalTexture", "Non-Color"),
                                   ("rugosite", "metallicRoughnessTexture", "Non-Color")):
            img = bpy.data.images.load(chemins[(f"MAT_{role}", canal)], check_existing=False)
            img.colorspace_settings.name = espace
            imgs[cle] = img
        plan = t.plan_de_cuisson(f"APERCU_webp_{role}", col, repetitions=2, cote=2.0)
        plan.data.materials.append(t.materiau_pbr(f"APERCU_webp_{role}", textures=imgs))
        for o in col.objects:
            if o.type == "MESH":
                o.hide_render = o is not plan
        t.rendre(scene, {"APERCU_WEBP"}, os.path.join(APERCUS, f"coutures_{role}_zoom_webp.png"))


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    opt = args[0]
    brut = args[args.index("--brut") + 1]
    fmt = args[args.index("--format") + 1]          # webp | ktx2
    module = os.path.splitext(os.path.basename(opt))[0]
    print(f"VERIFICATION {module} : {opt} (brut {brut}, textures {fmt})")

    g, binaire = lire_glb(opt)
    requises = set(g.get("extensionsRequired", []))
    utilisees = set(g.get("extensionsUsed", []))
    print(f"extensions requises : {sorted(requises)} · utilisées : {sorted(utilisees)}")
    ext_tex = {"webp": "EXT_texture_webp", "ktx2": "KHR_texture_basisu"}[fmt]
    attendues = {"EXT_meshopt_compression", "KHR_mesh_quantization", ext_tex}
    if attendues - requises:
        erreur(f"extensions requises manquantes : {sorted(attendues - requises)}")
    else:
        ok("extensions requises")
    if "KHR_materials_unlit" in utilisees:
        erreur("KHR_materials_unlit présent (matériaux PBR attendus)")
    else:
        ok("pas de KHR_materials_unlit (matériaux PBR métal/rugosité)")
    if g.get("cameras") or "KHR_lights_punctual" in utilisees:
        erreur("caméra ou lumière exportée")
    racines = [g["nodes"][i]["name"] for i in g["scenes"][0]["nodes"]]
    if len(g.get("scenes", [])) != 1 or racines != ["c09"]:
        erreur(f"scènes / racines inattendues : {racines}")
    noms = sorted(n.get("name", "?") for n in g["nodes"])
    attendus = sorted(["c09", "c09__sol", "c09__mur", "c09__toit"])
    if noms != attendus:
        erreur(f"nœuds {noms}, attendus {attendus}")
    else:
        ok(f"nœuds {noms}")
    print(f"NOEUDS extras racine : {g['nodes'][g['scenes'][0]['nodes'][0]].get('extras')}")

    # --- matériaux
    mats = {m["name"]: m for m in g["materials"]}
    print(f"MATERIAUX {list(mats)}")
    role_texture = {}
    for nom in ("MAT_mur", "MAT_toit", "MAT_sol"):
        m = mats.get(nom)
        if m is None:
            erreur(f"{nom} absent")
            continue
        pbr_mr = m.get("pbrMetallicRoughness", {})
        if pbr_mr.get("metallicFactor", 1.0) != 0.0:
            erreur(f"{nom} : metallicFactor {pbr_mr.get('metallicFactor', 1.0)} (0 attendu)")
        canaux = {"occlusionTexture": m.get("occlusionTexture")}
        if nom != "MAT_sol":
            canaux.update({"baseColorTexture": pbr_mr.get("baseColorTexture"),
                           "metallicRoughnessTexture": pbr_mr.get("metallicRoughnessTexture"),
                           "normalTexture": m.get("normalTexture")})
        for canal, info in canaux.items():
            attendu = 1 if canal == "occlusionTexture" else 0
            if info is None:
                erreur(f"{nom} sans {canal}")
                continue
            if info.get("texCoord", 0) != attendu:
                erreur(f"{nom} {canal} sur TEXCOORD_{info.get('texCoord', 0)} (TEXCOORD_{attendu} attendu)")
            role_texture.setdefault(info["index"], []).append((nom, canal, info.get("texCoord", 0)))
        resume = ", ".join(f"{c} (uv {i.get('texCoord', 0)})" for c, i in canaux.items() if i)
        print(f"MATERIAU {nom} : métal {pbr_mr.get('metallicFactor', 1.0)} · rugosité "
              f"{pbr_mr.get('roughnessFactor', 1.0)} · {resume}")
    if not erreurs:
        ok("canaux PBR et canaux UV conformes (couleur / normale / rugosité : TEXCOORD_0 ; AO : TEXCOORD_1)")
    for me in g["meshes"]:
        for p in me["primitives"]:
            manque = {"NORMAL", "TEXCOORD_0", "TEXCOORD_1"} - set(p["attributes"])
            if manque:
                erreur(f"maillage {me.get('name')} : attributs manquants {sorted(manque)}")

    # --- textures : poids et mémoire graphique
    textures, images = g.get("textures", []), g.get("images", [])
    formats = sorted({im.get("mimeType", "?") for im in images})
    print(f"TEXTURES {len(textures)} · images {len(images)} · formats {formats}")
    if len(images) != NB_TEXTURES:
        erreur(f"{len(images)} images, {NB_TEXTURES} attendues")
    attendu_mime = {"webp": "image/webp", "ktx2": "image/ktx2"}[fmt]
    if formats != [attendu_mime]:
        erreur(f"formats {formats}, {attendu_mime} attendu")
    total_tex = total_vram = total_vram_ktx = 0
    decodees, decodees_chemins = {}, {}
    for i, tex in enumerate(textures):
        src = source_texture(tex)
        im = images[src]
        octets = octets_image(g, binaire, src)
        usages = role_texture.get(i, [("?", "?", 0)])
        nom_mat = usages[0][0]
        canaux = "+".join(f"{c} (uv {u})" for _, c, u in usages)
        if len({u for _, _, u in usages}) > 1:
            print(f"ORM {im.get('name')} : une image pour {canaux} (AO en R sur TEXCOORD_1, rugosité en G sur "
                  f"TEXCOORD_0)")
        nom = im.get("name", f"image{src}")
        largeur = hauteur = 0
        if fmt == "webp":
            px = charger_decodee(nom, octets, "webp")
            hauteur, largeur = px.shape[:2]
            for mat, canal, _ in usages:
                decodees[(mat, canal)] = px
                decodees_chemins[(mat, canal)] = os.path.join(DECODE, f"{nom}.webp")
        else:
            # en-tête KTX2 : pixelWidth, pixelHeight aux octets 20 et 24
            largeur, hauteur = struct.unpack_from("<II", octets, 20)
        vram_rgba = largeur * hauteur * 4 * 4 / 3
        uastc = any(c != "baseColorTexture" for _, c, _ in usages)
        vram_ktx = largeur * hauteur * (1.0 if uastc else 0.5) * 4 / 3
        total_tex += len(octets)
        total_vram += vram_rgba
        total_vram_ktx += vram_ktx
        print(f"TEXTURE {nom:<30} {nom_mat:<9} {canaux:<55} {largeur}x{hauteur} {im.get('mimeType')} "
              f"{len(octets):>8} o · mémoire graphique décompressée RGBA8 {vram_rgba / 1e6:.2f} Mo · "
              f"en KTX2 {'UASTC' if uastc else 'ETC1S'} ≈ {vram_ktx / 1e6:.2f} Mo")
    print(f"TEXTURES total {total_tex} o dans le GLB · mémoire graphique {total_vram / 1e6:.1f} Mo "
          f"({'décompressée' if fmt == 'webp' else 'si décompressée'}) · {total_vram_ktx / 1e6:.1f} Mo en KTX2")

    # --- contrôles sur les textures décodées (WebP)
    if fmt == "webp":
        for role in ("mur", "toit"):
            n = decodees.get((f"MAT_{role}", "normalTexture"))
            h = charger_reference(f"c09_{role}_hauteur.png")
            if n is None or h is None:
                erreur(f"normale ou hauteur du {role} introuvable")
                continue
            cr, cg, conv = pbr.convention_normale(n, h)
            print(f"NORMALE {role} (décodée du GLB) : corrélation R {cr:+.2f} G {cg:+.2f} -> {conv}")
            if conv != "OpenGL":
                erreur(f"normale du {role} : {conv} (OpenGL attendu)")
            for canal, (carte, canaux_px) in CARTE_REFERENCE.items():
                px = decodees.get((f"MAT_{role}", canal))[:, :, canaux_px]
                ref = charger_reference(f"c09_{role}_{carte}.png")[:, :, canaux_px]
                ix, iy = pbr.indice_raccord(np.dstack([px] * (3 // px.shape[2])))
                ex, ey = pbr.ecart_couture(px)
                rx, ry = pbr.ecart_couture(ref)
                print(f"RACCORD {role} {canal} (décodée) : indice x {ix:.2f} · y {iy:.2f} · écart à la couture "
                      f"x {ex:.2f} · y {ey:.2f} niveaux (avant compression : x {rx:.2f} · y {ry:.2f})")
                hausse = max(ex - rx, ey - ry)
                if hausse > SEUIL_COUTURE_ERREUR:
                    erreur(f"couture créée par la compression : {role} {canal} (+{hausse:.1f} niveaux)")
                elif hausse > SEUIL_COUTURE:
                    print(f"ATTENTION couture renforcée par la compression : {role} {canal} (+{hausse:.1f} niveaux) : "
                          f"voir apercus/c09/coutures_{role}_zoom_webp.png")
        rendre_coutures_decodees(decodees_chemins)
        couleur = decodees.get(("MAT_toit", "baseColorTexture"))
        lin, srgb = pbr.moyenne_couleur(couleur)
        print(f"COULEUR toit (décodée du GLB) : moyenne {lin} (linéaire) / {srgb} (valeurs sRGB) · cible #6E4A9E")
        if not erreurs:
            ok("aucune carte de normale DirectX (corrélation avec la hauteur, sur les textures du GLB)")

    # --- réimport
    tri_json = triangles_json(g)
    rb = reimporter(brut)
    ro = reimporter(opt) if fmt == "webp" else None
    if ro is not None:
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
            if io["triangles"] != ib["triangles"] or io["materiaux"] != ib["materiaux"]:
                erreur(f"{nom} : triangles / matériaux différents du brut")
            e = max(max(abs(a - b) for a, b in zip(io["boite"][k], ib["boite"][k])) for k in (0, 1))
            ecart_max = max(ecart_max, e)
            print(f"ORIGINE {nom} : boîte monde min {tuple(round(v, 4) for v in io['boite'][0])} max "
                  f"{tuple(round(v, 4) for v in io['boite'][1])} · écart au brut {e * 1000:.3f} mm · "
                  f"matériaux {io['materiaux']} · UV {io['uv']}")
        if ecart_max > TOLERANCE_M:
            erreur(f"boîtes englobantes déplacées de {ecart_max * 1000:.3f} mm")
        else:
            ok(f"positions conservées après quantification (écart max {ecart_max * 1000:.3f} mm)")
    else:
        # Blender ne décode pas KHR_texture_basisu : on compare seulement le JSON au brut
        tri_brut = sum(i["triangles"] for i in rb.values())
        print(f"REIMPORT (KTX2 non lisible par Blender) : triangles JSON {tri_json} · brut {tri_brut}")
        if tri_json != tri_brut:
            erreur(f"triangles JSON {tri_json} ≠ brut {tri_brut}")

    taille, taille_brut = os.path.getsize(opt), os.path.getsize(brut)
    print(f"TAILLE {module} : brut {taille_brut} octets · optimisé {taille} octets "
          f"(textures {total_tex} o, reste {taille - total_tex} o)")
    if taille > REPERE_TAILLE:
        print(f"ATTENTION {module} : {taille} octets > repère {REPERE_TAILLE}")

    if erreurs:
        print(f"VERIFICATION {module} : {len(erreurs)} erreur(s)")
        raise SystemExit(1)
    print(f"VERIFICATION {module} : OK")


main()
