"""Vérification d'un GLB optimisé de Kevin's Room par lecture du JSON, décodage des textures et réimport
(CONVENTIONS §10). Lancé par reconstruire.sh, une fois par pièce.

  blender.exe -b --factory-startup --python-exit-code 1 --python assets-3d/scripts/lib/verification.py -- \
      assets-3d/export/salon_test.glb --brut assets-3d/export/brut/salon_test.glb --piece salon \
      --wp 2 --lumieres 2 --zones 1 --anims 0

Contrat v2 (maison.json version 2) : une scène par pièce (salon, bureau, chambre) et une scène extérieure.
Contrôles (ERREUR au premier écart, code de retour 1 à la fin s'il y en a eu) :
  1. contrat de nommage (§5) : une scène, une seule racine `<piece>__racine` avec ses extras (piece, scene,
     maison_version = maison.json, emprise = maison.json) ; tous les nœuds `<piece>__<rôle>`, sans doublon, rôle
     connu ; `__statique` maillé ; pièce : `__chapeau` maillé et `__led` maillé (extras led = true, led_intensite = maison.json,
     matériau émissif) ; `__camera_cible` sans maillage avec azimut_deg, elevation_deg, ortho_hauteur égaux au
     calcul de maison.py ; `__wp_*` (nombre minimal, `__wp_apparition` pour une pièce, extras `wp`, `voisins`
     existants) ; extérieur : `__entree_<pièce>` (une par pièce de maison.json, extras piece, azimut_deg,
     elevation_deg, ortho_hauteur) ;
     `__lumiere_*` (type point / spot / zone, couleur hex, puissance > 0) ; `__zone_clic*` maillé, `cliquable` ;
     `__anim_*` maillé, sans enfant, POSITION float32, échelle 1, origine identique au brut à 1 mm près ;
     `__ancre_*` et `__slot_*` sans maillage ;
     A01 : `__fenetre` maillé (menuiserie : matériaux opaques avec AO sur TEXCOORD_1) et `__vitre` maillé (extra
     vitre = true, matériaux en alphaMode BLEND, alpha < 1, sans AO ni TEXCOORD_1, sans transmission) ; nombre
     minimal par --fenetres et --vitres ; aucun autre maillage en alpha blend ;
     A02 : un nœud maillé par meuble de maison.json (`<piece>__<meuble>`, nombre minimal par --meubles), extras
     meuble = true, type et dimensions = maison.json, position et rotation du brut = maison.json, matériaux opaques
     avec AO sur TEXCOORD_1 et image d'AO à la taille `ao_px` de maison.json ; zones de clic sans matériau, avec
     `cible` ; triangles des meubles ≤ --budget-meubles ;
     A02b : pose assise : les `__wp_*` qui déclarent `assise` dans maison.json portent l'extra `assise`
     (meuble, hauteur_m, point, regard, rotation_y_deg) = maison.extras_assise, regard horizontal unitaire cohérent
     avec rotation_y_deg, point dans l'emprise du siège à sa hauteur d'assise, wp devant le siège ; aucun autre
     nœud ne porte `assise` ; nombre minimal par --assises ;
  2. extensions : meshopt, quantification et WebP requis ; ni KHR_materials_unlit, ni KHR_materials_transmission,
     ni caméra, ni lumière glTF ;
  3. matériaux PBR métal/rugosité (métal = 0) ; textures WebP ; occlusion sur TEXCOORD_1 et attribut présent ;
  4. textures décodées : taille, mémoire graphique estimée (RGBA8 + mipmaps = 4 o/px × 4/3), couleur moyenne des
     couleurs de base, convention des normales (OpenGL : corrélation avec la carte de hauteur du cache, C09) ;
  5. budgets : triangles de la structure (statique + chapeau + led + fenetre + vitre), taille du fichier,
     mémoire graphique ;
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
ROLES = ("racine", "statique", "chapeau", "led", "fenetre", "vitre", "camera_cible", "wp_", "lumiere_", "zone_clic",
         "anim_", "ancre_", "slot_", "entree_")
ROLES_STRUCTURE = ("statique", "chapeau", "led", "fenetre", "vitre")
TYPES_LUMIERE = ("point", "spot", "zone")
EXTENSIONS_REQUISES = {"EXT_meshopt_compression", "KHR_mesh_quantization", "EXT_texture_webp"}
TOLERANCE_CAMERA = 1e-3
AMBIANCES = ("jour", "crepuscule", "nuit")


def intensite_led_ok(ex, piece):
    """Extra led_intensite : un facteur dans [0, 1] par ambiance (jour, crepuscule, nuit), égal à maison.json."""
    v = ex.get("led_intensite")
    if not isinstance(v, dict) or sorted(v) != sorted(AMBIANCES):
        return False
    if not all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in v.values()):
        return False
    attendu = maison.led_intensite(piece)
    return all(abs(float(v[k]) - float(attendu[k])) < 1e-6 for k in AMBIANCES)
erreurs = []


def convention_pentes(normale, hauteur, part=0.03):
    """Convention des normales jugée sur les pixels où la carte de hauteur est la plus pentue (les `part` plus fortes
    |∂h/∂u| pour R, |∂h/∂v| pour G) : corrélations de R avec −∂h/∂u et de G avec −∂h/∂v (A01).
    Utile quand le relief est rare (joints de bout des lames, ≈ 1 % des pixels) : sur toute l'image, le bruit de la
    compression WebP dans les zones plates (chroma sous-échantillonnée) écrase la corrélation globale de R, alors
    que le signe reste net sur le relief lui-même."""
    import numpy as np
    hh = hauteur[:, :, 0]
    dhdu = (np.roll(hh, -1, axis=1) - np.roll(hh, 1, axis=1)) / 2
    dhdv = (np.roll(hh, -1, axis=0) - np.roll(hh, 1, axis=0)) / 2
    res = []
    for canal, d in ((0, dhdu), (1, dhdv)):
        seuil = np.quantile(np.abs(d), 1 - part)
        m = np.abs(d) >= max(seuil, 1e-12)
        res.append(float(np.corrcoef(normale[:, :, canal][m] - 0.5, -d[m])[0, 1]))
    cr, cg = res
    conv = "OpenGL" if cr > 0.3 and cg > 0.3 else ("DirectX" if cr > 0.3 and cg < -0.3 else "indéterminé")
    return cr, cg, conv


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
        "glb": args[0], "brut": val("--brut"), "piece": val("--piece"),
        "wp": int(val("--wp", 1)), "lumieres": int(val("--lumieres", 0)), "zones": int(val("--zones", 0)),
        "anims": int(val("--anims", 0)),
        "fenetres": int(val("--fenetres", 0)), "vitres": int(val("--vitres", 0)),
        "budget_structure": int(val("--budget-structure", 3000)),
        "meubles": int(val("--meubles", 0)), "assises": int(val("--assises", 0)),
        "budget_meubles": int(val("--budget-meubles", maison.style_meubles()["budget_triangles"])),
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


def noms_meubles(piece):
    """Meubles déclarés dans maison.json pour la pièce (A02) ; aucun pour l'extérieur."""
    return [] if piece == "exterieur" else [m["nom"] for m in maison.meubles(piece)]


def role(nom, piece):
    reste = nom[len(piece) + 2:]
    if reste in noms_meubles(piece):
        return "meuble", reste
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
    exterieur = piece == "exterieur"
    if exterieur:
        e = maison.exterieur()
        emprise, camera = e["emprise"], e["camera"]
    else:
        p = maison.piece(piece)
        emprise, camera = {"x": list(p["x"]), "y": list(p["y"])}, maison.camera_piece(piece)
    attendu = {"piece": piece, "scene": piece, "maison_version": maison.version(),
               "emprise": {"x": list(emprise["x"]), "y": list(emprise["y"])}}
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
    chapeau, led = un("chapeau", True), un("led", True)
    if exterieur:
        if chapeau or led:
            erreur("l'extérieur n'a ni __chapeau ni __led")
    else:
        if len(chapeau) != 1 or len(led) != 1:
            erreur(f"__chapeau ({len(chapeau)}) et __led ({len(led)}) : un de chaque attendu")
        else:
            exl = noeuds[led[0]].get("extras", {})
            if exl.get("led") is not True or not intensite_led_ok(exl, piece):
                erreur(f"__led : extras led = true et led_intensite (= maison.json) attendus ({exl})")
            mats_led = [g["materials"][pr["material"]] for pr in g["meshes"][noeuds[led[0]]["mesh"]]["primitives"]]
            emissif = all(max(m.get("emissiveFactor", [0, 0, 0])) > 0 for m in mats_led)
            force = [m.get("extensions", {}).get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1.0)
                     for m in mats_led]
            if not emissif:
                erreur("__led : matériau sans émission (emissiveFactor nul)")
            else:
                ok(f"chapeau {noeuds[chapeau[0]]['name']} · led {noeuds[led[0]]['name']} : extras "
                   f"{json.dumps(exl, ensure_ascii=False)} · émissif {[m.get('emissiveFactor') for m in mats_led]} "
                   f"× {force}")
    cam = un("camera_cible", False)
    if len(cam) != 1:
        erreur("un seul __camera_cible attendu")
    else:
        n = noeuds[cam[0]]
        exc = n.get("extras", {})
        manquants = [k for k in ("azimut_deg", "elevation_deg", "ortho_hauteur") if k not in exc]
        if manquants:
            erreur(f"__camera_cible : extras {manquants} manquants ({exc})")
        else:
            ecarts = [abs(float(exc[k]) - float(camera[k])) for k in ("azimut_deg", "elevation_deg", "ortho_hauteur")]
            t = n.get("translation", [0, 0, 0])
            cible_gltf = (camera["cible"][0], camera["cible"][2], -camera["cible"][1])
            ecart_pos = max(abs(x - y) for x, y in zip(t, cible_gltf))
            if max(ecarts) > TOLERANCE_CAMERA or ecart_pos > TOLERANCE_CAMERA:
                erreur(f"__camera_cible : {exc} / position {t} (maison.py : {camera})")
            else:
                ok(f"camera_cible : {json.dumps(exc, ensure_ascii=False)} · position glTF "
                   f"{[round(x, 3) for x in t]} = maison.py")
    wps = un("wp", False)
    noms_wp = {noeuds[i].get("extras", {}).get("wp") for i in wps}
    if len(wps) < a["wp"]:
        erreur(f"{len(wps)} points de passage (au moins {a['wp']})")
    if not exterieur and "apparition" not in noms_wp:
        erreur("__wp_apparition absent (point d'apparition du personnage)")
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
        elif exl.get("led") is True and not intensite_led_ok(exl, piece):
            erreur(f"{noeuds[i]['name']} : lumière de LED sans led_intensite (= maison.json) {exl}")
        else:
            ok(f"lumière {noeuds[i]['name']} : {json.dumps(exl, ensure_ascii=False)}")
    zones = un("zone_clic", True)
    if len(zones) < a["zones"]:
        erreur(f"{len(zones)} zones de clic (au moins {a['zones']})")
    for i in zones:
        exz = noeuds[i].get("extras", {})
        if exz.get("cliquable") is not True:
            erreur(f"{noeuds[i]['name']} : extra cliquable = true absent")
        if not exz.get("cible"):
            erreur(f"{noeuds[i]['name']} : extra cible absent")
        if any("material" in pr for pr in g["meshes"][noeuds[i]["mesh"]]["primitives"]):
            erreur(f"{noeuds[i]['name']} : une zone de clic n'a pas de matériau")
        else:
            ok(f"zone de clic {noeuds[i]['name']} : {json.dumps(exz, ensure_ascii=False)} · sans matériau")
    controler_fenetres(g, a, un("fenetre", True), un("vitre", True))
    un("meuble", True)
    un("ancre", False)
    un("slot", False)
    entrees = un("entree", False)
    if exterieur:
        vues = {}
        calcul = {o["piece"]: o for o in e["ouvertures"] if "piece" in o}
        for i in entrees:
            exe = noeuds[i].get("extras", {})
            if exe.get("piece") not in maison.pieces() or any(k not in exe for k in
                                                              ("azimut_deg", "elevation_deg", "ortho_hauteur")):
                erreur(f"{noeuds[i]['name']} : extras d'entrée invalides {exe}")
                continue
            o = calcul[exe["piece"]]
            t = noeuds[i].get("translation", [0, 0, 0])
            attendu = (o["milieu"][0], o["milieu"][2], -o["milieu"][1])
            ecart = max([abs(x - y) for x, y in zip(t, attendu)]
                        + [abs(float(exe[k]) - float(o["vue"][k])) for k in ("azimut_deg", "elevation_deg", "ortho_hauteur")])
            if exe.get("ouverture") != o["nom"] or ecart > TOLERANCE_CAMERA:
                erreur(f"{noeuds[i]['name']} : {exe} / position {t} (maison.py : {o['nom']} {o['milieu']} {o['vue']})")
            vues[exe.get("piece")] = dict(exe, position_gltf=[round(x, 3) for x in t])
        if sorted(vues) != sorted(maison.pieces()):
            erreur(f"entrées : {sorted(vues)} (une par pièce attendue : {sorted(maison.pieces())})")
        else:
            ok(f"entrées : {json.dumps(vues, ensure_ascii=False, sort_keys=True)}")
    elif entrees:
        erreur("une pièce n'a pas de __entree_ (réservé à l'extérieur)")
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


def controler_fenetres(g, a, fenetres, vitres):
    """Menuiserie opaque avec AO ; vitre en alpha blend, alpha < 1, sans AO, sans TEXCOORD_1, sans transmission ;
    aucun autre maillage en alpha blend (A01)."""
    noeuds, mats = g["nodes"], g.get("materials", [])
    if len(fenetres) < a["fenetres"] or len(vitres) < a["vitres"]:
        erreur(f"{len(fenetres)} __fenetre et {len(vitres)} __vitre (au moins {a['fenetres']} et {a['vitres']})")

    def prims(i):
        return g["meshes"][noeuds[i]["mesh"]]["primitives"]
    for i in fenetres:
        for pr in prims(i):
            m = mats[pr["material"]]
            if m.get("alphaMode", "OPAQUE") != "OPAQUE" or "occlusionTexture" not in m \
                    or "TEXCOORD_1" not in pr["attributes"]:
                erreur(f"{noeuds[i]['name']} : menuiserie opaque avec AO attendue ({m['name']}, alphaMode "
                       f"{m.get('alphaMode', 'OPAQUE')})")
            else:
                ok(f"fenêtre {noeuds[i]['name']} : {m['name']} opaque, AO sur TEXCOORD_{m['occlusionTexture'].get('texCoord', 0)}")
    for i in vitres:
        if noeuds[i].get("extras", {}).get("vitre") is not True:
            erreur(f"{noeuds[i]['name']} : extra vitre = true absent")
        for pr in prims(i):
            m = mats[pr["material"]]
            pm = m.get("pbrMetallicRoughness", {})
            alpha = pm.get("baseColorFactor", [1, 1, 1, 1])[3]
            defauts = []
            if m.get("alphaMode") != "BLEND":
                defauts.append(f"alphaMode {m.get('alphaMode', 'OPAQUE')}")
            if not alpha < 1:
                defauts.append(f"alpha {alpha}")
            if "occlusionTexture" in m or "TEXCOORD_1" in pr["attributes"]:
                defauts.append("AO")
            if "KHR_materials_transmission" in m.get("extensions", {}):
                defauts.append("transmission")
            if defauts:
                erreur(f"{noeuds[i]['name']} : vitre {m['name']} : {', '.join(defauts)}")
            else:
                ok(f"vitre {noeuds[i]['name']} : {m['name']} alphaMode BLEND · alpha {alpha:.3f} · couleur "
                   f"{[round(x, 4) for x in pm.get('baseColorFactor', [])[:3]]} · rugosité "
                   f"{pm.get('roughnessFactor', 1.0):.3f} · sans AO ni transmission · doubleSided "
                   f"{m.get('doubleSided', False)}")
    vitres_mats = {pr["material"] for i in vitres for pr in prims(i)}
    for mi, m in enumerate(mats):
        if m.get("alphaMode", "OPAQUE") == "BLEND" and mi not in vitres_mats:
            erreur(f"matériau {m['name']} en alpha blend hors d'une __vitre")


def controler_meubles(g, gb, a, par_role, tailles_images):
    """Meubles (A02) : un nœud par meuble de maison.json, extras, pose du brut (translation et rotation glTF, avant
    la quantification qui déplace les nœuds maillés) = maison.json, matériaux opaques avec AO sur TEXCOORD_1, image
    d'AO à la taille ao_px. Renvoie le nombre de triangles des meubles."""
    import math
    noeuds, mats, textures = g["nodes"], g.get("materials", []), g.get("textures", [])
    noms_b = {n.get("name"): n for n in gb["nodes"]}
    attendus = {m["nom"]: m for m in ([] if a["piece"] == "exterieur" else maison.meubles(a["piece"]))}
    ids = par_role.get("meuble", [])
    if a["meubles"] == 0 and not ids:          # maquettes A00b, extérieur : pas de meubles attendus
        return 0
    trouves = {noeuds[i]["name"].split("__", 1)[1]: i for i in ids}
    if len(ids) < a["meubles"] or sorted(trouves) != sorted(attendus):
        erreur(f"meubles : {sorted(trouves)} (maison.json : {sorted(attendus)}, au moins {a['meubles']})")
    total = 0
    for nm, i in sorted(trouves.items()):
        m, n = attendus[nm], noeuds[i]
        ex = n.get("extras", {})
        defauts = []
        if ex.get("meuble") is not True or ex.get("type") != m["type"] \
                or [round(float(v), 6) for v in ex.get("dimensions", [])] != [round(float(v), 6) for v in m["dimensions"]]:
            defauts.append(f"extras {ex}")
        b = noms_b.get(n["name"], {})
        t = b.get("translation", [0, 0, 0])
        q = b.get("rotation", [0, 0, 0, 1])
        r = math.radians(m["rotation_deg"])
        t_att = (m["position"][0], 0.0, -m["position"][1])
        q_att = (0.0, math.sin(r / 2), 0.0, math.cos(r / 2))            # rotation autour de +y glTF (= +Z Blender)
        ecart_q = min(max(abs(x - y) for x, y in zip(q, q_att)), max(abs(x + y) for x, y in zip(q, q_att)))
        if max(abs(x - y) for x, y in zip(t, t_att)) > TOLERANCE_M or ecart_q > 1e-5:
            defauts.append(f"pose du brut T {t} R {q} (maison.json T {t_att} R {q_att})")
        tri = triangles_maillage(g, n["mesh"])
        total += tri
        noms_mats, tailles_ao = [], set()
        for pr in g["meshes"][n["mesh"]]["primitives"]:
            mt = mats[pr["material"]]
            noms_mats.append(mt["name"])
            if mt.get("alphaMode", "OPAQUE") != "OPAQUE" or "occlusionTexture" not in mt \
                    or "TEXCOORD_1" not in pr["attributes"]:
                defauts.append(f"matériau {mt['name']} : opaque avec AO attendu")
                continue
            src, _ = source_texture(textures[mt["occlusionTexture"]["index"]])
            tailles_ao.add(tailles_images.get(src))
        if tailles_ao != {(m["ao_px"], m["ao_px"])}:
            defauts.append(f"AO {sorted(tailles_ao, key=str)} (maison.json : {m['ao_px']} px)")
        if defauts:
            erreur(f"meuble {n['name']} : {' ; '.join(defauts)}")
        else:
            ok(f"meuble {n['name']} : type {ex['type']} · {ex['dimensions']} m · pose du brut = maison.json "
               f"(position {list(m['position'])}, rotation {m['rotation_deg']:g}°) · {tri} triangles · AO "
               f"{m['ao_px']} px · {', '.join(sorted(set(noms_mats)))}")
    print(f"TRIANGLES meubles : {total} / budget {a['budget_meubles']}")
    if total > a["budget_meubles"]:
        erreur(f"meubles : {total} triangles > {a['budget_meubles']}")
    return total


def controler_assises(g, a, par_role):
    """Pose assise (A02b) : les points de passage qui déclarent `assise` dans maison.json portent l'extra `assise`
    = maison.extras_assise (meuble, hauteur_m = assise du meuble, point et regard glTF, rotation_y_deg) ; regard
    horizontal unitaire, cohérent avec rotation_y_deg ; point d'assise dans l'emprise du siège, à sa hauteur
    d'assise ; point de passage devant le siège (côté façade). Aucun autre nœud ne porte `assise`. Nombre minimal
    par --assises."""
    import math
    noeuds = g["nodes"]
    if a["piece"] == "exterieur":
        attendus = {}
    else:
        attendus = {w["nom"]: w for w in maison.points_de_passage(a["piece"]) if w.get("assise")}
    trouves = 0
    for i, n in enumerate(noeuds):
        ex = n.get("extras", {})
        if "assise" not in ex:
            continue
        nom_wp = ex.get("wp")
        if i not in par_role.get("wp", []) or nom_wp not in attendus:
            erreur(f"{n['name']} : extra assise sur un nœud qui n'est pas un point de passage assis de maison.json")
            continue
        w = attendus[nom_wp]
        att = maison.extras_assise(a["piece"], w["assise"])
        pa = maison.pose_assise(a["piece"], w["assise"])
        exa = ex["assise"]
        defauts = []
        if exa.get("meuble") != att["meuble"]:
            defauts.append(f"meuble {exa.get('meuble')} (maison.json : {att['meuble']})")
        for k in ("hauteur_m", "rotation_y_deg"):
            if not abs(float(exa.get(k, math.nan)) - att[k]) <= 1e-4:        # NaN (extra absent) : défaut
                defauts.append(f"{k} {exa.get(k)} (maison.json : {att[k]})")
        for k in ("point", "regard"):
            v = exa.get(k, [])
            if len(v) != 3 or max(abs(float(x) - y) for x, y in zip(v, att[k])) > 1e-4:
                defauts.append(f"{k} {v} (maison.json : {att[k]})")
        m = next(x for x in maison.meubles(a["piece"]) if x["nom"] == w["assise"])
        if abs(att["hauteur_m"] - m["assise"]) > 1e-9:
            defauts.append("hauteur ≠ assise du meuble")
        rg = att["regard"]
        if abs(math.hypot(*rg) - 1) > 1e-6 or abs(rg[1]) > 1e-9:
            defauts.append(f"regard {rg} non horizontal ou non unitaire")
        t = math.radians(att["rotation_y_deg"])
        if abs(math.sin(t) - rg[0]) > 1e-6 or abs(math.cos(t) - rg[2]) > 1e-6:
            defauts.append(f"rotation_y_deg {att['rotation_y_deg']} incohérente avec le regard {rg}")
        (e0, e1) = m["emprise"]
        px, py, pz = pa["point_blender"]
        if not (e0[0] < px < e1[0] and e0[1] < py < e1[1]) or abs(pz - m["assise"]) > 1e-9:
            defauts.append(f"point d'assise {pa['point_blender']} hors de l'assise du meuble")
        t_wp = n.get("translation", [0, 0, 0])               # empty : non quantifié
        devant = (t_wp[0] - att["point"][0]) * rg[0] + (t_wp[2] - att["point"][2]) * rg[2]
        lateral = abs((t_wp[0] - att["point"][0]) * rg[2] - (t_wp[2] - att["point"][2]) * rg[0])
        if devant <= 0:
            defauts.append(f"point de passage derrière le siège ({devant:.3f} m le long du regard)")
        if defauts:
            erreur(f"assise {n['name']} : {' ; '.join(defauts)}")
        else:
            trouves += 1
            ok(f"assise {n['name']} : {json.dumps(exa, ensure_ascii=False, sort_keys=True)} = maison.json · regard "
               f"unitaire, horizontal, = rotation_y_deg · point dans l'assise de {m['nom']} à {m['assise']:g} m · "
               f"wp à {devant:.3f} m devant le point d'assise (écart latéral {lateral:.3f} m)")
    manquants = sorted(set(attendus) - {noeuds[i].get("extras", {}).get("wp") for i in range(len(noeuds))
                                        if "assise" in noeuds[i].get("extras", {})})
    if manquants and a["assises"] > 0:      # maquettes A00b (salon_test) : mêmes noms de pièce, sans siège
        erreur(f"points de passage sans extra assise : {manquants}")
    if trouves < a["assises"]:
        erreur(f"{trouves} poses assises (au moins {a['assises']})")
    return trouves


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
    interdites = {"KHR_materials_unlit", "KHR_lights_punctual", "KHR_materials_transmission"} & utilisees
    if interdites or g.get("cameras"):                                         # émissif autorisé (LED)
        erreur(f"interdit : {sorted(interdites)} caméras {len(g.get('cameras', []))}")
    else:
        ok("ni KHR_materials_unlit, ni KHR_materials_transmission, ni lumière glTF, ni caméra")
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
    tailles = {}
    for i, info in sorted(images.items()):
        img = bpy.data.images.load(info["chemin"], check_existing=False)
        img.colorspace_settings.name = "Non-Color"           # valeurs encodées telles quelles
        w, h = img.size
        tailles[i] = (w, h)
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
                ph = pbr.lire_pixels(ih)
                cr, cg, conv = pbr.convention_normale(px, ph)
                print(f"NORMALE {info['nom']} : corrélation R {cr:+.2f} G {cg:+.2f} avec −∂h/∂u, −∂h/∂v -> {conv}")
                if conv != "OpenGL":
                    pr_, pg_, conv = convention_pentes(px, ph)
                    print(f"NORMALE {info['nom']} : sur les 3 % de pentes les plus fortes : R {pr_:+.2f} G "
                          f"{pg_:+.2f} -> {conv} (relief rare : la corrélation globale est noyée par la compression)")
                if conv != "OpenGL":
                    erreur(f"normale {info['nom']} : {conv} (OpenGL attendu)")
                else:
                    ok(f"normale {info['nom']} OpenGL")
    print(f"MEMOIRE graphique estimée des textures : {memoire:.1f} Mo (WebP décompressé en RGBA8, mipmaps "
          f"comprises) / cible {a['memoire_max_mo']:g} Mo")
    if memoire > a["memoire_max_mo"]:
        erreur(f"mémoire graphique {memoire:.1f} Mo > {a['memoire_max_mo']:g} Mo")
    return memoire, tailles


def main():
    a = arguments()
    print(f"VERIFICATION {a['piece']} : {a['glb']} (brut {a['brut']})")
    g, binaire = lire_glb(a["glb"])
    gb, _ = lire_glb(a["brut"])
    par_role = controler_contrat(g, a)
    controler_origines(g, gb, par_role)
    _, tailles = controler_materiaux(g, binaire, a)
    controler_meubles(g, gb, a, par_role, tailles)
    controler_assises(g, a, par_role)

    tri = {g["nodes"][i]["name"]: triangles_maillage(g, g["nodes"][i]["mesh"])
           for i in range(len(g["nodes"])) if "mesh" in g["nodes"][i]}
    structure = sum(v for k, v in tri.items() if k.split("__", 1)[1] in ROLES_STRUCTURE)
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
