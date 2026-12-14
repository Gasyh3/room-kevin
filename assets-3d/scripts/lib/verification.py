"""Vérification d'un GLB optimisé de Kevin's Room par lecture du JSON, décodage des textures et réimport
(CONVENTIONS §10). Lancé par reconstruire.sh, une fois par pièce.

  blender.exe -b --factory-startup --python-exit-code 1 --python assets-3d/scripts/lib/verification.py -- \
      assets-3d/export/piece_test.glb --brut assets-3d/export/brut/piece_test.glb --piece piece_test \
      --emprise-de bureau --wp 2 --lumieres 1 --zones 1 --anims 1 --masquables sud,est

Contrôles (ERREUR au premier écart, code de retour 1 à la fin s'il y en a eu) :
  1. contrat de nommage (§5) : une scène, une seule racine `<piece>__racine` avec ses extras (piece, niveau,
     maison_version = maison.json, emprise = maison.json) ; tous les nœuds `<piece>__<rôle>`, sans doublon, rôle
     connu ; `__statique` maillé ; `__mur_<côté>` maillés, `masquable` = true, côtés attendus ; `__camera_cible`
     sans maillage avec `vers_camera` ; `__wp_*` (nombre minimal, extras `wp`, `voisins` existants) ;
     `__lumiere_*` (type point / spot / zone, couleur hex, puissance > 0) ; `__zone_clic*` maillé, `cliquable` ;
     `__anim_*` maillé, sans enfant, POSITION float32, échelle 1, origine identique au brut à 1 mm près ;
     `__ancre_*` et `__slot_*` sans maillage ;
  2. extensions : meshopt, quantification et WebP requis ; ni KHR_materials_unlit, ni caméra, ni lumière glTF ;
  3. matériaux PBR métal/rugosité (métal = 0) ; textures WebP ; occlusion sur TEXCOORD_1 et attribut présent ;
  4. textures décodées : taille, mémoire graphique estimée (RGBA8 + mipmaps = 4 o/px × 4/3), couleur moyenne des
     couleurs de base, convention des normales (OpenGL : corrélation avec la carte de hauteur du cache, C09) ;
  5. budgets : triangles de la structure (statique + murs), taille du fichier, mémoire graphique ;
  6. réimport du brut et de l'optimisé dans des scènes vides : mêmes objets, mêmes triangles, mêmes boîtes
     englobantes monde à 1 mm près, origines des `__anim_*` identiques à 1 mm près.
"""

import json
import os
import re
import struct
import sys

import bpy
from mathutils import Vector

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import maison  # noqa: E402
import pbr  # noqa: E402

ASSETS = os.path.normpath(os.path.join(ICI, "..", ".."))
CACHE = os.path.join(ASSETS, "blend", "textures")
TOLERANCE_M = 0.001
ROLES = ("racine", "statique", "mur_", "camera_cible", "wp_", "lumiere_", "zone_clic", "anim_", "ancre_", "slot_")
TYPES_LUMIERE = ("point", "spot", "zone")
EXTENSIONS_REQUISES = {"EXT_meshopt_compression", "KHR_mesh_quantization", "EXT_texture_webp"}
erreurs = []


def erreur(msg):
    print(f"ERREUR {msg}")
    erreurs.append(msg)


def ok(msg):
    print(f"OK {msg}")


def arguments():
    args = sys.argv[sys.argv.index("--") + 1:]

    def val(nom, defaut=None):
        return args[args.index(nom) + 1] if nom in args else defaut
    return {
        "glb": args[0], "brut": val("--brut"), "piece": val("--piece"), "emprise_de": val("--emprise-de"),
        "wp": int(val("--wp", 1)), "lumieres": int(val("--lumieres", 0)), "zones": int(val("--zones", 0)),
        "anims": int(val("--anims", 0)), "masquables": [c for c in val("--masquables", "").split(",") if c],
        "budget_structure": int(val("--budget-structure", 3000)),
        "taille_max": int(val("--taille-max", 1_500_000)),
        "memoire_max_mo": float(val("--memoire-max-mo", 64)),
    }


def lire_glb(chemin):
    with open(chemin, "rb") as f:
        donnees = f.read()
    magie, _, _ = struct.unpack_from("<III", donnees, 0)
    if magie != 0x46546C67:
        raise SystemExit(f"ERREUR {chemin} n'est pas un GLB")
    lj, _ = struct.unpack_from("<II", donnees, 12)
    g = json.loads(donnees[20:20 + lj])
    debut = 20 + lj
    binaire = b""
    if debut < len(donnees):
        lb, _ = struct.unpack_from("<II", donnees, debut)
        binaire = donnees[debut + 8:debut + 8 + lb]
    return g, binaire


def triangles_maillage(g, i_mesh):
    total = 0
    for p in g["meshes"][i_mesh]["primitives"]:
        cle = p["indices"] if "indices" in p else p["attributes"]["POSITION"]
        total += g["accessors"][cle]["count"] // 3
    return total


def source_texture(tex):
    for nom in ("EXT_texture_webp", "KHR_texture_basisu", "EXT_texture_avif"):
        if nom in tex.get("extensions", {}):
            return tex["extensions"][nom]["source"], nom
    return tex.get("source"), None


def reimporter(chemin):
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    bpy.ops.import_scene.gltf(filepath=chemin)
    dg = bpy.context.evaluated_depsgraph_get()
    res = {}
    for o in bpy.context.scene.objects:
        info = {"type": o.type, "triangles": 0, "boite": None, "origine": o.matrix_world.translation.copy()}
        if o.type == "MESH":
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            me.calc_loop_triangles()
            info["triangles"] = len(me.loop_triangles)
            pts = [o.matrix_world @ v.co for v in me.vertices]
            info["boite"] = (Vector([min(p[i] for p in pts) for i in range(3)]),
                             Vector([max(p[i] for p in pts) for i in range(3)]))
            ev.to_mesh_clear()
        res[o.name] = info
    return res


def role(nom, piece):
    reste = nom[len(piece) + 2:]
    for r in ROLES:
        if reste == r or (r.endswith("_") and reste.startswith(r)) or (r == "zone_clic" and reste.startswith(r)):
            return r.rstrip("_"), reste
    return None, reste


def controler_contrat(g, a):
    piece = a["piece"]
    noeuds = g.get("nodes", [])
    if len(g.get("scenes", [])) != 1:
        erreur(f"{len(g.get('scenes', []))} scènes (1 attendue)")
    racines = g["scenes"][g.get("scene", 0)]["nodes"]
    if len(racines) != 1 or noeuds[racines[0]].get("name") != f"{piece}__racine":
        erreur(f"racine : {[noeuds[i].get('name') for i in racines]} (attendu {piece}__racine seule)")
    else:
        ok(f"racine unique {piece}__racine")
    noms = [n.get("name", "") for n in noeuds]
    doublons = sorted({n for n in noms if noms.count(n) > 1})
    if doublons:
        erreur(f"noms en double : {doublons}")
    par_role = {}
    for i, n in enumerate(noeuds):
        nom = n.get("name", "")
        if not nom.startswith(f"{piece}__"):
            erreur(f"nœud {nom!r} sans le préfixe {piece}__")
            continue
        r, reste = role(nom, piece)
        if r is None:
            erreur(f"nœud {nom} : rôle inconnu ({reste})")
            continue
        if not re.fullmatch(r"[a-z0-9_]+", reste):
            erreur(f"nœud {nom} : nom hors snake_case sans accent")
        par_role.setdefault(r, []).append(i)
    ok(f"nommage : {len(noeuds)} nœuds préfixés « {piece}__ », sans doublon · rôles "
       + ", ".join(f"{r} {len(v)}" for r, v in sorted(par_role.items())))

    # racine
    ex = noeuds[racines[0]].get("extras", {})
    p = maison.piece(a["emprise_de"] or piece)
    attendu = {"piece": piece, "niveau": p["niveau"], "maison_version": maison.version(),
               "emprise": {"x": list(p["x"]), "y": list(p["y"])}}
    def normal(v):   # 1 et 1.0 sont le même nombre (l'exporteur écrit les flottants entiers sans décimale)
        if isinstance(v, dict):
            return {k: normal(x) for k, x in v.items()}
        if isinstance(v, list):
            return [normal(x) for x in v]
        return round(float(v), 6) if isinstance(v, (int, float)) and not isinstance(v, bool) else v

    for k, v in attendu.items():
        if k not in ex:
            erreur(f"racine : extra {k} absent")
        elif normal(ex[k]) != normal(v):
            erreur(f"racine : extra {k} = {ex[k]} (maison.json : {v})")
    ok(f"extras de la racine : {json.dumps(ex, ensure_ascii=False, sort_keys=True)}")

    def un(r, maille):
        ids = par_role.get(r, [])
        for i in ids:
            if maille and "mesh" not in noeuds[i]:
                erreur(f"{noeuds[i]['name']} sans maillage")
            if not maille and "mesh" in noeuds[i]:
                erreur(f"{noeuds[i]['name']} : un {r} ne porte pas de maillage")
        return ids

    if len(un("statique", True)) != 1:
        erreur("un seul __statique attendu")
    murs = un("mur", True)
    cotes = sorted(noeuds[i]["name"].split("__mur_")[1] for i in murs)
    if sorted(a["masquables"]) != cotes:
        erreur(f"murs masquables : {cotes} (attendu {sorted(a['masquables'])})")
    for i in murs:
        if noeuds[i].get("extras", {}).get("masquable") is not True:
            erreur(f"{noeuds[i]['name']} : extra masquable = true absent")
    ok(f"murs masquables : {cotes}")
    cam = un("camera_cible", False)
    if len(cam) != 1:
        erreur("un seul __camera_cible attendu")
    else:
        exc = noeuds[cam[0]].get("extras", {})
        if len(exc.get("vers_camera", [])) != 3 or not exc.get("cadrage_m"):
            erreur(f"__camera_cible : extras vers_camera / cadrage_m manquants ({exc})")
        else:
            ok(f"camera_cible : {json.dumps(exc, ensure_ascii=False)}")
    wps = un("wp", False)
    noms_wp = {noeuds[i].get("extras", {}).get("wp") for i in wps}
    if len(wps) < a["wp"]:
        erreur(f"{len(wps)} points de passage (au moins {a['wp']})")
    for i in wps:
        exw = noeuds[i].get("extras", {})
        if exw.get("wp") != noeuds[i]["name"].split("__wp_")[1]:
            erreur(f"{noeuds[i]['name']} : extra wp = {exw.get('wp')}")
        for v in exw.get("voisins", []):
            if v not in noms_wp:
                erreur(f"{noeuds[i]['name']} : voisin {v} inconnu")
    ok(f"points de passage : {sorted(noms_wp)}")
    lums = un("lumiere", False)
    if len(lums) < a["lumieres"]:
        erreur(f"{len(lums)} lumières (au moins {a['lumieres']})")
    for i in lums:
        exl = noeuds[i].get("extras", {})
        if exl.get("type") not in TYPES_LUMIERE or not re.fullmatch(r"#[0-9A-F]{6}", str(exl.get("couleur", ""))) \
                or not float(exl.get("puissance", 0)) > 0:
            erreur(f"{noeuds[i]['name']} : extras de lumière invalides {exl}")
        else:
            ok(f"lumière {noeuds[i]['name']} : {json.dumps(exl, ensure_ascii=False)}")
    zones = un("zone_clic", True)
    if len(zones) < a["zones"]:
        erreur(f"{len(zones)} zones de clic (au moins {a['zones']})")
    for i in zones:
        if noeuds[i].get("extras", {}).get("cliquable") is not True:
            erreur(f"{noeuds[i]['name']} : extra cliquable = true absent")
    un("ancre", False)
    un("slot", False)
    anims = un("anim", True)
    if len(anims) < a["anims"]:
        erreur(f"{len(anims)} objets animés (au moins {a['anims']})")
    for i in anims:
        n = noeuds[i]
        if n.get("children"):
            erreur(f"{n['name']} : un __anim_ n'a pas d'enfant")
        if any(abs(s - 1) > 1e-6 for s in n.get("scale", [1, 1, 1])):
            erreur(f"{n['name']} : échelle {n.get('scale')} (1 attendu)")
        for prim in g["meshes"][n["mesh"]]["primitives"]:
            acc = g["accessors"][prim["attributes"]["POSITION"]]
            if acc["componentType"] != 5126 or acc.get("normalized"):
                erreur(f"{n['name']} : POSITION non float32 (componentType {acc['componentType']})")
    return par_role


def controler_origines(g, gb, par_role):
    noms_b = {n.get("name"): n for n in gb["nodes"]}
    for i in par_role.get("anim", []):
        n = g["nodes"][i]
        b = noms_b.get(n["name"])
        if b is None:
            erreur(f"{n['name']} absent du brut")
            continue
        t, tb = n.get("translation", [0, 0, 0]), b.get("translation", [0, 0, 0])
        r, rb = n.get("rotation", [0, 0, 0, 1]), b.get("rotation", [0, 0, 0, 1])
        ecart = max(abs(x - y) for x, y in zip(t, tb))
        ecart_r = max(abs(x - y) for x, y in zip(r, rb))
        print(f"ORIGINE {n['name']} : brut T {[round(x, 4) for x in tb]} R {[round(x, 4) for x in rb]} · optimisé "
              f"T {[round(x, 4) for x in t]} R {[round(x, 4) for x in r]} · écart {ecart * 1000:.3f} mm")
        if ecart > TOLERANCE_M or ecart_r > 1e-5:
            erreur(f"{n['name']} : origine déplacée par l'optimisation")
        else:
            ok(f"origine de {n['name']} identique au brut (JSON)")


def controler_materiaux(g, binaire, a):
    requises = set(g.get("extensionsRequired", []))
    utilisees = set(g.get("extensionsUsed", []))
    print(f"extensions requises : {sorted(requises)} · utilisées : {sorted(utilisees)}")
    if EXTENSIONS_REQUISES - requises:
        erreur(f"extensions requises manquantes : {sorted(EXTENSIONS_REQUISES - requises)}")
    else:
        ok("extensions requises (meshopt, quantification, WebP)")
    interdites = {"KHR_materials_unlit", "KHR_lights_punctual"} & utilisees
    if interdites or g.get("cameras"):
        erreur(f"interdit : {sorted(interdites)} caméras {len(g.get('cameras', []))}")
    else:
        ok("ni KHR_materials_unlit, ni lumière glTF, ni caméra")
    dossier = os.path.join(ASSETS, "controle", f"textures_{a['piece']}")
    os.makedirs(dossier, exist_ok=True)
    images = {}
    for i, im in enumerate(g.get("images", [])):
        bv = g["bufferViews"][im["bufferView"]]
        octets = binaire[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
        ext = {"image/webp": "webp", "image/png": "png", "image/jpeg": "jpg", "image/ktx2": "ktx2"}[im["mimeType"]]
        chemin = os.path.join(dossier, f"{i:02d}_{im.get('name', 'image')}.{ext}")
        with open(chemin, "wb") as f:
            f.write(octets)
        images[i] = {"nom": im.get("name", f"image_{i}"), "mime": im["mimeType"], "octets": len(octets),
                     "chemin": chemin, "usages": set()}
        if im["mimeType"] != "image/webp":
            erreur(f"image {im.get('name')} en {im['mimeType']} (WebP attendu)")
    textures = g.get("textures", [])
    mats = g.get("materials", [])
    noms_cache = sorted(os.listdir(CACHE)) if os.path.isdir(CACHE) else []
    for m in mats:
        pm = m.get("pbrMetallicRoughness")
        if pm is None:
            erreur(f"matériau {m['name']} sans pbrMetallicRoughness")
            continue
        if pm.get("metallicFactor", 1.0) != 0.0:
            erreur(f"matériau {m['name']} : metallicFactor {pm.get('metallicFactor', 1.0)} (0 attendu)")
        for canal, ref, uv in (("baseColorTexture", pm.get("baseColorTexture"), 0),
                               ("metallicRoughnessTexture", pm.get("metallicRoughnessTexture"), 0),
                               ("normalTexture", m.get("normalTexture"), 0),
                               ("occlusionTexture", m.get("occlusionTexture"), 1)):
            if ref is None:
                continue
            src, ext = source_texture(textures[ref["index"]])
            if ext != "EXT_texture_webp":
                erreur(f"{m['name']} {canal} : texture sans EXT_texture_webp")
            if ref.get("texCoord", 0) != uv:
                erreur(f"{m['name']} {canal} : TEXCOORD_{ref.get('texCoord', 0)} (TEXCOORD_{uv} attendu)")
            images[src]["usages"].add((m["name"], canal))
    for mesh in g.get("meshes", []):
        for p in mesh["primitives"]:
            if "material" in p and "occlusionTexture" in mats[p["material"]] and "TEXCOORD_1" not in p["attributes"]:
                erreur(f"{mesh['name']} : occlusion sans TEXCOORD_1")
    ok(f"{len(mats)} matériaux PBR métal/rugosité (métal 0) · {len(textures)} textures · {len(images)} images WebP")

    memoire = 0
    for i, info in sorted(images.items()):
        img = bpy.data.images.load(info["chemin"], check_existing=False)
        img.colorspace_settings.name = "Non-Color"           # valeurs encodées telles quelles
        w, h = img.size
        mo = w * h * 4 * 4 / 3 / 1e6
        memoire += mo
        usages = sorted({c for _, c in info["usages"]})
        print(f"TEXTURE {i:02d} {info['nom']} : {w}×{h} · {info['octets']} octets · mémoire graphique "
              f"{mo:.2f} Mo · {', '.join(usages)}")
        px = pbr.lire_pixels(img)
        if "baseColorTexture" in usages:
            lin, srgb = pbr.moyenne_couleur(px[:, :, :3])
            print(f"COULEUR {info['nom']} : moyenne {lin} (linéaire) / {srgb} (valeurs sRGB), après WebP")
        if "normalTexture" in usages:
            base = next((n for n in noms_cache if info["nom"].startswith(n)), None)
            hauteur = os.path.join(CACHE, base, f"{base}_hauteur.png") if base else None
            if not hauteur or not os.path.exists(hauteur):
                erreur(f"normale {info['nom']} : carte de hauteur de référence introuvable dans blend/textures/")
            else:
                ih = bpy.data.images.load(hauteur, check_existing=False)
                ih.colorspace_settings.name = "Non-Color"
                cr, cg, conv = pbr.convention_normale(px, pbr.lire_pixels(ih))
                print(f"NORMALE {info['nom']} : corrélation R {cr:+.2f} G {cg:+.2f} avec −∂h/∂u, −∂h/∂v -> {conv}")
                if conv != "OpenGL":
                    erreur(f"normale {info['nom']} : {conv} (OpenGL attendu)")
                else:
                    ok(f"normale {info['nom']} OpenGL")
    print(f"MEMOIRE graphique estimée des textures : {memoire:.1f} Mo (WebP décompressé en RGBA8, mipmaps "
          f"comprises) / cible {a['memoire_max_mo']:g} Mo")
    if memoire > a["memoire_max_mo"]:
        erreur(f"mémoire graphique {memoire:.1f} Mo > {a['memoire_max_mo']:g} Mo")
    return memoire


def main():
    a = arguments()
    print(f"VERIFICATION {a['piece']} : {a['glb']} (brut {a['brut']})")
    g, binaire = lire_glb(a["glb"])
    gb, _ = lire_glb(a["brut"])
    par_role = controler_contrat(g, a)
    controler_origines(g, gb, par_role)
    controler_materiaux(g, binaire, a)

    tri = {g["nodes"][i]["name"]: triangles_maillage(g, g["nodes"][i]["mesh"])
           for i in range(len(g["nodes"])) if "mesh" in g["nodes"][i]}
    structure = sum(v for k, v in tri.items() if k.endswith("__statique") or "__mur_" in k)
    print("TRIANGLES " + " · ".join(f"{k.split('__', 1)[1]} {v}" for k, v in tri.items())
          + f" · total {sum(tri.values())} · structure {structure} / budget {a['budget_structure']}")
    if structure > a["budget_structure"]:
        erreur(f"structure : {structure} triangles > {a['budget_structure']}")
    taille = os.path.getsize(a["glb"])
    print(f"TAILLE {os.path.basename(a['glb'])} : {taille} octets (brut {os.path.getsize(a['brut'])}) / budget "
          f"{a['taille_max']}")
    if taille > a["taille_max"]:
        erreur(f"taille {taille} > {a['taille_max']}")

    r_brut = reimporter(os.path.abspath(a["brut"]))
    r_opt = reimporter(os.path.abspath(a["glb"]))
    if set(r_brut) != set(r_opt):
        erreur(f"réimport : objets différents {sorted(set(r_brut) ^ set(r_opt))}")
    ecart_max = 0.0
    for nom, ib in r_brut.items():
        io = r_opt.get(nom)
        if io is None:
            continue
        if ib["triangles"] != io["triangles"]:
            erreur(f"réimport {nom} : {io['triangles']} triangles (brut {ib['triangles']})")
        if ib["boite"]:
            e = max(max(abs(ib["boite"][k][i] - io["boite"][k][i]) for i in range(3)) for k in (0, 1))
            ecart_max = max(ecart_max, e)
            if e > TOLERANCE_M:
                erreur(f"réimport {nom} : boîte englobante décalée de {e * 1000:.2f} mm")
        if "__anim_" in nom:
            e = (ib["origine"] - io["origine"]).length
            print(f"ORIGINE {nom} (réimport, repère Blender) : brut {tuple(round(x, 4) for x in ib['origine'])} · "
                  f"optimisé {tuple(round(x, 4) for x in io['origine'])} · écart {e * 1000:.3f} mm")
            if e > TOLERANCE_M:
                erreur(f"{nom} : origine déplacée au réimport ({e * 1000:.2f} mm)")
    print(f"REIMPORT {len(r_opt)} objets · triangles identiques · boîtes englobantes : écart max "
          f"{ecart_max * 1000:.3f} mm (tolérance {TOLERANCE_M * 1000:g} mm)")
    print(f"VERIFICATION {a['piece']} : " + ("OK" if not erreurs else f"{len(erreurs)} ERREUR(S)"))
    if erreurs:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
