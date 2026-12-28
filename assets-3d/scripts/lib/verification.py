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
     A03 : un nœud maillé par nœud de petit objet de lib/petits_objets.py (`<piece>__<nœud>`, nombre minimal par
     --petits-objets), extras = petits_objets.extras, pose du brut = maison.json ; matériaux opaques avec AO sur
     TEXCOORD_1 toutes dans UNE image commune `<piece>_petits_objets_ao` à la taille de
     style_meubles.ao_petits_objets ; dalle de l'écran (extra ecran) opaque, sans AO ni TEXCOORD_1, UV TEXCOORD_0
     dans [0, 1] au réimport ; couvercle (extra vitre) en alpha blend sans AO ; triangles ≤ --budget-petits ;
     zones de clic : la boîte réimportée englobe les objets et le meuble de ses extras ; écarts OKLab (ΔE) de la
     couleur du corps de la guitare aux couleurs moyennes, après WebP, du sol, du mur, du bois et du tissu ;
     A04 : images des affiches (extra affiche) opaques, sans AO ni TEXCOORD_1, texture de couleur sur TEXCOORD_0,
     UV dans [0, 1] au réimport ; rideaux (modèle à « ao » false) opaques sans AO ; morph targets : exactement
     --morphs maillages en ont, tous sur des nœuds à l'extra rideau, une cible par primitive, nommée comme l'extra
     `morph` (targetNames), poids par défaut [0] ; au réimport du brut et de l'optimisé, shape key de ce nom
     présente et boîte de la forme fermée identique (tolérance) ; écarts OKLab du lin, des feuilles et du pot au
     sol, au mur, au tissu, au tapis (moyenne et fond de maison.json) et au bois ;
     A11 : faces des pochettes (extra pochette) opaques, sans texture, sans AO ni TEXCOORD_1, UV TEXCOORD_0 dans
     [0, 1] au réimport, un matériau par face, rangs 1 à n sans trou ;
     A04b : boîtes réimportées de `__fenetre` et de `__vitre` = celles de maison.menuiseries (menuiserie, carreaux)
     à 1 mm près, vitre de 2 triangles par carreau (traverses : un quadrilatère par carreau) ;
  2. extensions : meshopt, quantification et WebP requis ; ni KHR_materials_unlit, ni KHR_materials_transmission,
     ni caméra, ni lumière glTF ;
  3. matériaux PBR métal/rugosité (métal = 0) ; textures WebP ; occlusion sur TEXCOORD_1 et attribut présent ;
  4. textures décodées : taille, mémoire graphique estimée (RGBA8 + mipmaps = 4 o/px × 4/3), couleur moyenne des
     couleurs de base, convention des normales (OpenGL : corrélation avec la carte de hauteur du cache, C09) ;
  5. budgets : triangles de la structure (statique + chapeau + led + fenetre + vitre), taille du fichier,
     mémoire graphique ;
  A06 : --piece personnage : contrat propre (verifier_personnage), pas celui des pièces ;
  6. réimport du brut et de l'optimisé dans des scènes vides : mêmes objets, mêmes triangles, mêmes boîtes
     englobantes monde à 1 mm près, origines des `__anim_*` identiques à 1 mm près.
"""

import functools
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
import palette  # noqa: E402
import pbr  # noqa: E402
import petits_objets  # noqa: E402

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


def correlation_ilots(normale, hauteur, masque):
    """Corrélations de R avec −∂h/∂u et de V avec −∂h/∂v, sur les pixels du masque (A07)."""
    import numpy as np
    hh = hauteur[:, :, 0]
    # même sens que convention_pentes : lire_pixels donne la ligne 0 en bas
    dhdu = (np.roll(hh, -1, axis=1) - np.roll(hh, 1, axis=1)) / 2
    dhdv = (np.roll(hh, -1, axis=0) - np.roll(hh, 1, axis=0)) / 2
    return [float(np.corrcoef(normale[:, :, c][masque], -d[masque])[0, 1]) for c, d in ((0, dhdu), (1, dhdv))]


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
        "petits_objets": int(val("--petits-objets", 0)), "morphs": int(val("--morphs", 0)),
        "budget_petits": int(val("--budget-petits", maison.style_petits_objets()["budget_triangles"])),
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


def reimporter(chemin, **options):
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    bpy.ops.import_scene.gltf(filepath=chemin, **options)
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
            if o.data.shape_keys:                # A04 : boîte de chaque shape key (forme cible complète)
                info["morphs"] = {}
                for kb in o.data.shape_keys.key_blocks[1:]:
                    pk = [o.matrix_world @ d.co for d in kb.data]
                    info["morphs"][kb.name] = (Vector([min(p[i] for p in pk) for i in range(3)]),
                                               Vector([max(p[i] for p in pk) for i in range(3)]))
        res[o.name] = info
    return res


def noms_meubles(piece):
    """Meubles déclarés dans maison.json pour la pièce (A02) ; aucun pour l'extérieur."""
    return [] if piece == "exterieur" else [m["nom"] for m in maison.meubles(piece)]


@functools.lru_cache(maxsize=None)
def noms_petits_objets(piece):
    """Nœuds des petits objets de la pièce (A03) ; aucun pour l'extérieur et les maquettes sans petits objets."""
    if piece == "exterieur" or not maison.petits_objets(piece):
        return []
    return tuple(petits_objets.noeuds(piece))


def role(nom, piece):
    reste = nom[len(piece) + 2:]
    if reste in noms_meubles(piece):
        return "meuble", reste
    if reste in noms_petits_objets(piece):
        return "petit_objet", reste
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
    if not exterieur:                                            # A07b : regard des points qui en imposent un
        prevus = {w["nom"]: maison.extras_regard(w) for w in maison.points_de_passage(piece)}
        for i in wps:
            exw = noeuds[i].get("extras", {})
            lu, prevu = {k: exw[k] for k in ("regard", "rotation_y_deg") if k in exw}, prevus.get(exw.get("wp"), {})
            if lu != prevu:
                erreur(f"{noeuds[i]['name']} : regard {lu} (maison.json : {prevu})")
            elif prevu:
                ok(f"regard {noeuds[i]['name']} : {json.dumps(lu)} · position glTF "
                   f"{[round(x, 3) for x in noeuds[i].get('translation', [0, 0, 0])]} = maison.json")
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
    un("petit_objet", True)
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
    # A03 : un nœud de petit objet à l'extra vitre = true (couvercle fumé de la platine) peut être en alpha blend
    transparents = list(vitres) + [i for i, n in enumerate(noeuds) if "mesh" in n
                                   and n.get("extras", {}).get("vitre") is True and i not in vitres]
    vitres_mats = {pr["material"] for i in transparents for pr in prims(i)}
    for mi, m in enumerate(mats):
        if m.get("alphaMode", "OPAQUE") == "BLEND" and mi not in vitres_mats:
            erreur(f"matériau {m['name']} en alpha blend hors d'une __vitre ou d'un nœud à l'extra vitre")
    for i in transparents:
        for pr in prims(i):
            if mats[pr["material"]].get("alphaMode") != "BLEND":
                erreur(f"{noeuds[i]['name']} : extra vitre mais matériau {mats[pr['material']]['name']} non BLEND")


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


def _normal(v):
    if isinstance(v, dict):
        return {k: _normal(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_normal(x) for x in v]
    return round(float(v), 4) if isinstance(v, (int, float)) and not isinstance(v, bool) else v


def controler_petits_objets(g, gb, a, par_role, tailles_images, couleurs):
    """Petits objets (A03) : nœuds, extras, pose du brut, matériaux et AO commune, dalle de l'écran, couvercle,
    budget de triangles ; écarts OKLab de la guitare aux grandes surfaces (après WebP). Renvoie le nombre de
    triangles des petits objets."""
    import math
    import numpy as np
    noeuds, mats, textures = g["nodes"], g.get("materials", []), g.get("textures", [])
    noms_b = {n.get("name"): n for n in gb["nodes"]}
    ids = par_role.get("petit_objet", [])
    attendus = {} if not noms_petits_objets(a["piece"]) else petits_objets.noeuds(a["piece"])
    if a["petits_objets"] == 0 and not ids:
        return 0
    trouves = {noeuds[i]["name"].split("__", 1)[1]: i for i in ids}
    if len(ids) < a["petits_objets"] or sorted(trouves) != sorted(attendus):
        erreur(f"petits objets : {sorted(trouves)} (lib/petits_objets.py : {sorted(attendus)}, au moins "
               f"{a['petits_objets']})")
    taille_ao = maison.style_meubles()["ao_petits_objets"]["taille_px"]
    nom_ao = f"{a['piece']}_petits_objets_ao"
    images_ao, total, rouge = set(), 0, None
    couleurs_a04 = {}
    faces = {}                                   # A11 : rang d'une face de pochette -> indice de son matériau

    def ao_modele(att):
        return maison.style_petits_objets()["modeles"][att["objet"]["type"]].get("ao", True)
    for nn, i in sorted(trouves.items()):
        n, att = noeuds[i], attendus[nn]
        ex = n.get("extras", {})
        defauts = []
        ex_att = petits_objets.extras(a["piece"], nn, att)
        if _normal(ex) != _normal(ex_att):
            defauts.append(f"extras {ex} (attendu {ex_att})")
        b = noms_b.get(n["name"], {})
        t = b.get("translation", [0, 0, 0])
        q = b.get("rotation", [0, 0, 0, 1])
        r = math.radians(att["rotation_deg"])
        t_att = maison.vers_gltf(*att["origine"])
        q_att = (0.0, math.sin(r / 2), 0.0, math.cos(r / 2))
        ecart_q = min(max(abs(x - y) for x, y in zip(q, q_att)), max(abs(x + y) for x, y in zip(q, q_att)))
        if max(abs(x - y) for x, y in zip(t, t_att)) > TOLERANCE_M or ecart_q > 1e-5:
            defauts.append(f"pose du brut T {t} R {q} (maison.json T {list(t_att)} R {q_att})")
        tri = triangles_maillage(g, n["mesh"])
        total += tri
        noms_mats = []
        for pr in g["meshes"][n["mesh"]]["primitives"]:
            mt = mats[pr["material"]]
            noms_mats.append(mt["name"])
            pm = mt.get("pbrMetallicRoughness", {})
            if att["cle"] == "dalle":
                if mt.get("alphaMode", "OPAQUE") != "OPAQUE" or "occlusionTexture" in mt or "TEXCOORD_1" in pr["attributes"] \
                        or "TEXCOORD_0" not in pr["attributes"] or ("emissiveTexture" in mt) == ex.get("eteint", True) \
                        or (max(mt.get("emissiveFactor", [0, 0, 0])) > 0) == ex.get("eteint", True):
                    defauts.append(f"dalle {mt['name']} : opaque, sans AO ni TEXCOORD_1, avec TEXCOORD_0, sans émission si "
                                   "`eteint`, sinon texture d'émission (A12)")
                continue
            if att["cle"] == "couvercle":
                if mt.get("alphaMode") != "BLEND" or "occlusionTexture" in mt or "TEXCOORD_1" in pr["attributes"]:
                    defauts.append(f"couvercle {mt['name']} : alpha blend sans AO attendu")
                continue
            if ex.get("pochette") is True:       # A11 : face de pochette, neutre
                if mt.get("alphaMode", "OPAQUE") != "OPAQUE" or "occlusionTexture" in mt or "TEXCOORD_1" in pr["attributes"] \
                        or "TEXCOORD_0" not in pr["attributes"] or "baseColorTexture" in pm:
                    defauts.append(f"face {mt['name']} : opaque, sans texture, sans AO ni TEXCOORD_1, avec TEXCOORD_0")
                faces.setdefault(ex.get("rang"), []).append(pr["material"])
                continue
            if att["cle"] == "image":            # A04 : image d'affiche
                if mt.get("alphaMode", "OPAQUE") != "OPAQUE" or "occlusionTexture" in mt or "TEXCOORD_1" in pr["attributes"] \
                        or "TEXCOORD_0" not in pr["attributes"] or "baseColorTexture" not in pm:
                    defauts.append(f"image {mt['name']} : opaque, sans AO ni TEXCOORD_1, texture de couleur sur TEXCOORD_0")
                continue
            if not ao_modele(att):               # A04 : rideaux (forme qui change)
                if mt.get("alphaMode", "OPAQUE") != "OPAQUE" or "occlusionTexture" in mt or "TEXCOORD_1" in pr["attributes"]:
                    defauts.append(f"{mt['name']} : opaque sans AO attendu (modèle à ao false)")
                if "lin" in mt["name"]:
                    couleurs_a04["lin"] = pm.get("baseColorFactor", [1, 1, 1, 1])[:3]
                continue
            if mt.get("alphaMode", "OPAQUE") != "OPAQUE" or "occlusionTexture" not in mt \
                    or "TEXCOORD_1" not in pr["attributes"]:
                defauts.append(f"matériau {mt['name']} : opaque avec AO attendu")
                continue
            src, _ = source_texture(textures[mt["occlusionTexture"]["index"]])
            images_ao.add(src)
            if nn == "guitare" and "rouge_guitare" in mt["name"]:
                rouge = pm.get("baseColorFactor", [1, 1, 1, 1])[:3]
            for k in ("feuille_claire", "feuille", "terre_cuite"):
                if mt["name"].startswith(f"MAT_{k}_") or mt["name"].startswith(f"MAT_{k}__"):
                    couleurs_a04[k] = pm.get("baseColorFactor", [1, 1, 1, 1])[:3]
                    break
        if defauts:
            erreur(f"petit objet {n['name']} : {' ; '.join(defauts)}")
        else:
            ok(f"petit objet {n['name']} : {ex['type']} · {ex['dimensions']} m · support {ex['support']} · pose du "
               f"brut = maison.json · {tri} triangles · {', '.join(sorted(set(noms_mats)))}")
    prevus = [n_ for n_ in attendus.values() if n_["objet"]["type"] == "pochettes" and petits_objets.est_image(n_)]
    if prevus:                                   # A11 : un matériau propre à chaque face, utilisé nulle part ailleurs
        ids_f = [i_ for v in faces.values() for i_ in v]
        usages = [pr["material"] for me in g["meshes"] for pr in me["primitives"] if "material" in pr]
        if sorted(faces) != list(range(1, len(prevus) + 1)) or len(ids_f) != len(prevus) \
                or any(usages.count(i_) != 1 for i_ in ids_f):
            erreur(f"faces des pochettes : rangs et matériaux {faces} ({len(prevus)} rangs, un matériau propre à chacun)")
        else:
            ok("faces des pochettes : " + ", ".join(f"rang {k} {mats[v[0]]['name']}" for k, v in sorted(faces.items()))
               + " (un matériau propre à chacune)")
    noms_ao = sorted(g["images"][s_].get("name", "") for s_ in images_ao)
    if len(images_ao) != 1 or not noms_ao[0].startswith(nom_ao) \
            or tailles_images.get(next(iter(images_ao))) != (taille_ao, taille_ao):
        erreur(f"AO des petits objets : {noms_ao} {[tailles_images.get(s_) for s_ in images_ao]} (une seule image "
               f"{nom_ao} de {taille_ao} px attendue)")
    else:
        ok(f"AO commune des petits objets : une image {noms_ao[0]} {taille_ao}×{taille_ao} pour tous les matériaux opaques")
    print(f"TRIANGLES petits objets : {total} / budget {a['budget_petits']}")
    if total > a["budget_petits"]:
        erreur(f"petits objets : {total} triangles > {a['budget_petits']}")
    if not any(n_["objet"]["type"] == "guitare" for n_ in attendus.values()):
        pass                                     # A12 : pièce sans guitare (bureau)
    elif rouge is None:
        erreur("guitare : matériau rouge_guitare introuvable")
    else:
        lab_g = pbr.lineaire_vers_oklab(np.array(rouge))
        hexa = pbr.srgb_vers_hex(pbr.lineaire_vers_srgb(np.array(rouge)))
        print(f"ECART guitare {hexa} : OKLab L {lab_g[0]:.3f} a {lab_g[1]:+.3f} b {lab_g[2]:+.3f} · chroma "
              f"{math.hypot(lab_g[1], lab_g[2]):.3f} (aplat : identique après WebP)")
        for nom_tex in ("sol_lames_couleur", "mur_briques_couleur", "bois_meuble_couleur", "tissu_couleur"):
            if nom_tex not in couleurs:
                erreur(f"ΔE guitare : texture {nom_tex} absente")
                continue
            lab_t = pbr.lineaire_vers_oklab(couleurs[nom_tex])
            de = float(np.linalg.norm(lab_g - lab_t))
            hx = pbr.srgb_vers_hex(pbr.lineaire_vers_srgb(couleurs[nom_tex]))
            print(f"ECART guitare / {nom_tex} ({hx} après WebP, L {lab_t[0]:.3f}) : ΔE OKLab {de:.3f}")
    # A04 : lin, feuilles, pot (aplats : identiques après WebP) contre les grandes surfaces
    refs = {k: couleurs[k] for k in ("sol_lames_couleur", "mur_briques_couleur", "tissu_couleur", "tapis_salon_couleur",
                                    "bois_meuble_couleur") if k in couleurs}
    fond = maison.style_meubles()["materiaux"]["tapis"]["fond"]
    refs[f"tapis fond {fond}"] = np.array(palette.hex_vers_lineaire(fond)[:3])
    attendus_a04 = sorted({"lin", "feuille", "feuille_claire", "terre_cuite"}
                          & {q["mat"] for n_ in attendus.values() for q in n_["parties"]})
    for k in attendus_a04:
        if k not in couleurs_a04:
            erreur(f"ΔE A04 : matériau {k} introuvable")
            continue
        lab_k = pbr.lineaire_vers_oklab(np.array(couleurs_a04[k]))
        hx_k = pbr.srgb_vers_hex(pbr.lineaire_vers_srgb(np.array(couleurs_a04[k])))
        print(f"ECART {k} {hx_k} : OKLab L {lab_k[0]:.3f} a {lab_k[1]:+.3f} b {lab_k[2]:+.3f} · chroma "
              f"{math.hypot(lab_k[1], lab_k[2]):.3f} · ΔE OKLab "
              + " · ".join(f"{nom_r} {float(np.linalg.norm(lab_k - pbr.lineaire_vers_oklab(v))):.3f}"
                           for nom_r, v in refs.items()))
    controler_morphs(g, a)
    return total


def controler_morphs(g, a):
    """A04 : morph targets (rideaux) : nombre de maillages qui en ont = --morphs, tous sur un nœud à l'extra
    rideau ; une cible par primitive, targetNames = [extra morph], poids par défaut [0]."""
    noeuds = g["nodes"]
    avec = [i for i, n in enumerate(noeuds) if "mesh" in n
            and any("targets" in pr for pr in g["meshes"][n["mesh"]]["primitives"])]
    if len(avec) != a["morphs"]:
        erreur(f"morph targets sur {len(avec)} maillage(s) {[noeuds[i]['name'] for i in avec]} ({a['morphs']} attendu(s))")
    for i in avec:
        n = noeuds[i]
        me = g["meshes"][n["mesh"]]
        ex = n.get("extras", {})
        defauts = []
        if ex.get("rideau") is not True:
            defauts.append("extra rideau absent")
        nb = {len(pr.get("targets", [])) for pr in me["primitives"]}
        if nb != {1}:
            defauts.append(f"cibles par primitive {sorted(nb)} (1 attendue)")
        noms = me.get("extras", {}).get("targetNames")
        if noms != [ex.get("morph")]:
            defauts.append(f"targetNames {noms} (attendu [{ex.get('morph')!r}])")
        poids = me.get("weights", [0.0] * max(nb))
        if poids != [0] and poids != [0.0]:
            defauts.append(f"poids {poids} ([0] attendu)")
        if defauts:
            erreur(f"morph {n['name']} : {' ; '.join(defauts)}")
        else:
            attr = sorted(me["primitives"][0]["targets"][0])
            ok(f"morph {n['name']} : {len(me['primitives'])} primitive(s), 1 cible {noms} ({', '.join(attr)}) · poids "
               f"{poids} · extras rideau {ex['rideau']} · etat_defaut {ex.get('etat_defaut')} · morph {ex.get('morph')} "
               f"· jour {ex.get('jour')} · nuit {ex.get('nuit')}")


def controler_zones_et_ecran(g, piece, r_opt):
    """Après le réimport de l'optimisé (scène courante) : boîtes des zones de clic englobant leurs objets et leur
    meuble (extras), UV TEXCOORD_0 de la dalle de l'écran dans [0, 1] (A03)."""
    for n in g["nodes"]:
        ex = n.get("extras", {})
        if ex.get("cliquable") is not True or not ex.get("objets"):
            continue
        z = r_opt.get(n["name"], {}).get("boite")
        dedans = [f"{piece}__{o}" for o in ex["objets"]] + ([f"{piece}__{ex['meuble']}"] if ex.get("meuble") else [])
        hors = []
        for o in dedans:
            bo = r_opt.get(o, {}).get("boite")
            if z is None or bo is None or any(bo[0][i] < z[0][i] - TOLERANCE_M or bo[1][i] > z[1][i] + TOLERANCE_M
                                              for i in range(3)):
                hors.append(o.split("__", 1)[1])
        if hors:
            erreur(f"{n['name']} : n'englobe pas {hors}")
        else:
            ok(f"{n['name']} (cible {ex.get('cible')}) englobe {[o.split('__', 1)[1] for o in dedans]} (réimport)")
    for n in g["nodes"]:
        nature = next((v for k, v in (("ecran", "écran"), ("affiche", "affiche"), ("pochette", "pochette"))
                       if n.get("extras", {}).get(k) is True), None)
        if nature is None:
            continue
        o = bpy.data.objects.get(n["name"])
        if o is None or o.type != "MESH" or not o.data.uv_layers:
            erreur(f"{n['name']} : {nature} sans UV au réimport")
            continue
        uv = o.data.uv_layers[0].data
        us = [d.uv[0] for d in uv]
        vs = [d.uv[1] for d in uv]
        if min(us) < -1e-3 or max(us) > 1 + 1e-3 or min(vs) < -1e-3 or max(vs) > 1 + 1e-3 \
                or max(us) - min(us) < 0.999 or max(vs) - min(vs) < 0.999:
            erreur(f"{n['name']} : UV {min(us):.3f}…{max(us):.3f} × {min(vs):.3f}…{max(vs):.3f} (0–1 attendu)")
        else:
            ok(f"{nature} {n['name']} : UV TEXCOORD_0 u {min(us):.3f}…{max(us):.3f} v {min(vs):.3f}…{max(vs):.3f} "
               f"(réimport, {len(o.data.uv_layers)} couche(s) UV) · extras {json.dumps(n['extras'], ensure_ascii=False)}")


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
    couleurs = {}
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
            couleurs[info["nom"]] = pbr.srgb_vers_lineaire(px[:, :, :3]).reshape(-1, 3).mean(0)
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
                ilots = hauteur.replace("_hauteur.png", "_ilots.png")
                if os.path.exists(ilots):                # A07 : hors des sauts de hauteur d'un îlot UV à l'autre
                    ii = bpy.data.images.load(ilots, check_existing=False)
                    ii.colorspace_settings.name = "Non-Color"
                    ci = correlation_ilots(px, ph, pbr.lire_pixels(ii)[:, :, 0] > 0.5)
                    seuil = maison.donnees()["personnage"]["details"]["budget"]["correlation_normale"]
                    print(f"NORMALE {info['nom']} : à l'intérieur des îlots UV : R {ci[0]:+.3f} V {ci[1]:+.3f} / {seuil} "
                          f"(la corrélation sur toute l'image compte aussi les sauts entre îlots, qui ne sont pas du relief)")
                    if min(ci) < seuil:
                        erreur(f"normale {info['nom']} : corrélation {ci} < {seuil}")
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
    return memoire, tailles, couleurs


def controler_pose_fenetres(g, piece, r_opt):
    """A04b : boîtes réimportées (optimisé) de `<pièce>__fenetre` et `<pièce>__vitre` = boîtes de maison.menuiseries
    (union des pièces de menuiserie, union des carreaux) à TOLERANCE_M près ; vitre : 2 triangles par carreau.
    Rien à contrôler sans menuiserie (maquettes)."""
    noms = {n["name"] for n in g["nodes"]}
    if f"{piece}__fenetre" not in noms or maison.etat(piece) != "construite":
        return
    ms = maison.menuiseries(piece)

    def union(bs):
        return (tuple(min(b[0][i] for b in bs) for i in range(3)), tuple(max(b[1][i] for b in bs) for i in range(3)))
    vit = [q for f in ms for q in f["vitres"]]
    attendus = {"fenetre": union([b for f in ms for _, b in f["boites"]]),
                "vitre": union([(tuple(min(v[i] for v in q) for i in range(3)), tuple(max(v[i] for v in q) for i in range(3)))
                                for q in vit])}
    for role_, (lo, hi) in attendus.items():
        info = r_opt.get(f"{piece}__{role_}", {})
        bo = info.get("boite")
        if bo is None:
            erreur(f"{piece}__{role_} : absent du réimport")
            continue
        e = max(max(abs(bo[0][i] - lo[i]), abs(bo[1][i] - hi[i])) for i in range(3))
        extra = ""
        bon = e <= TOLERANCE_M
        if role_ == "vitre":
            bon &= info["triangles"] == 2 * len(vit)
            extra = f" · {info['triangles']} triangles ({len(vit)} carreaux × 2)"
        msg = (f"pose {piece}__{role_} : boîte réimportée {tuple(round(x, 3) for x in bo[0])} -> "
               f"{tuple(round(x, 3) for x in bo[1])} · écart à maison.menuiseries {e * 1000:.3f} mm{extra}")
        if bon:
            ok(msg)
        else:
            erreur(msg)


def memoire_geometrie(g):
    """Octets des sommets et des index une fois sur la carte graphique (attributs entrelacés ou non, alignés sur
    4 octets ; meshopt décompressé)."""
    taille = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
    nombre = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
    index = {p["indices"] for m in g["meshes"] for p in m["primitives"] if "indices" in p}
    total = 0
    for i, ac in enumerate(g["accessors"]):
        o = taille[ac["componentType"]] * nombre[ac["type"]]
        total += ac["count"] * (o if i in index else (o + 3) // 4 * 4)
    return total


def memoire_textures(g, binaire):
    """Octets des images décodées en RGBA8 avec mipmaps (même estimation que controler_materiaux)."""
    dossier = os.path.join(ASSETS, "controle", "textures_scene")
    os.makedirs(dossier, exist_ok=True)
    total = 0
    for i, im in enumerate(g.get("images", [])):
        bv = g["bufferViews"][im["bufferView"]]
        chemin = os.path.join(dossier, f"{i:02d}.{im['mimeType'].split('/')[1]}")
        with open(chemin, "wb") as f:
            f.write(binaire[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]])
        w, h = bpy.data.images.load(chemin, check_existing=False).size
        total += w * h * 4 * 4 / 3
        os.remove(chemin)
    os.rmdir(dossier)
    return total


def controler_skin(g, etiquette, os_attendus, attaches):
    """A07 : un seul skin, porté par personnage__corps seul ; os attendus, sous os_racine ; tête et mains rigides, enfants
    de leur os ; 4 influences au plus (un seul jeu JOINTS_0 / WEIGHTS_0)."""
    noms = [n.get("name") for n in g["nodes"]]
    parent = {c: i for i, n in enumerate(g["nodes"]) for c in n.get("children", [])}
    skins = g.get("skins", [])
    pb = []
    if len(skins) != 1:
        pb.append(f"{len(skins)} skins")
    elif sorted(noms[j] for j in skins[0]["joints"]) != sorted(os_attendus):
        pb.append(f"os {[noms[j] for j in skins[0]['joints']]}")
    if [n["name"] for n in g["nodes"] if "skin" in n] != ["personnage__corps"]:
        pb.append("skin ailleurs que sur personnage__corps")
    if noms[parent[noms.index("os_racine")]] != "personnage__racine":
        pb.append("os_racine hors de personnage__racine")
    for cle, os_ in attaches.items():
        n = g["nodes"][noms.index(f"personnage__{cle}")]
        if noms[parent[noms.index(f"personnage__{cle}")]] != os_ or any("JOINTS_0" in p["attributes"] for p in g["meshes"][n["mesh"]]["primitives"]):
            pb.append(f"personnage__{cle} n'est pas un nœud rigide de {os_}")
    for p in g["meshes"][g["nodes"][noms.index("personnage__corps")]["mesh"]]["primitives"]:
        if "JOINTS_0" not in p["attributes"] or "WEIGHTS_0" not in p["attributes"] or "JOINTS_1" in p["attributes"]:
            pb.append("attributs de poids")
    if pb:
        erreur(f"squelette ({etiquette}) : {' ; '.join(pb)}")
    else:
        ok(f"squelette ({etiquette}) : 1 skin, {len(skins[0]['joints'])} os, tête et mains rigides sur leur os")


def verifier_personnage(a, g, gb, binaire):
    """A06, A07, A08 : contrat de personnage.glb (CONVENTIONS §13), à la place du contrat des pièces : nœuds, extras, UN
    squelette (skin unique, os attendus, poids), les animations de maison.json (noms, durées, pistes d'os seulement), le manga tenu,
    pas de morph target, une seule texture (normales 512² au plus, OpenGL), triangles, mémoire du
    personnage seul et de la scène salon + personnage, réimport du brut et de l'optimisé."""
    import personnage
    cf, d = personnage.config(), personnage.details()
    b = d["budget"]
    noms = [n.get("name") for n in g["nodes"]]
    attendus = ["personnage__racine"] + [f"personnage__{k}" for k in d["noeuds"] if k != "description"]
    import animation
    import manga
    livres = {f"personnage__manga_{e}": manga.config()["os"] for e in manga.ETATS}
    attendus += list(livres)
    import squelette
    os_attendus = ["os_racine", *squelette.noms_os().values(), *squelette.intermediaires()]
    racines = g["scenes"][g.get("scene", 0)]["nodes"]
    if sorted(noms) != sorted(attendus + os_attendus) or [noms[i] for i in racines] != ["personnage__racine"]:
        erreur(f"nœuds {noms} (attendu {attendus})")
    else:
        ok(f"nœuds {', '.join(attendus)} et {len(os_attendus)} os")
    ex = g["nodes"][racines[0]].get("extras", {})
    voulu = {"personnage": True, "variante": cf["variante_retenue"], "etape": d["etape"], "maison_version": maison.version(),
             "hauteur_m": cf["variantes"][cf["variante_retenue"]]["hauteur"]}
    if any(ex.get(k) != v for k, v in voulu.items()):
        erreur(f"extras de la racine {ex} (attendu {voulu})")
    else:
        ok(f"extras de la racine {voulu}")
    if any(k in g["nodes"][racines[0]] for k in ("translation", "rotation", "scale", "matrix")):
        erreur("racine : transformation (identité attendue : origine entre les pieds, au sol)")
    if any("targets" in p for m in g["meshes"] for p in m["primitives"]):
        erreur("morph target (aucun attendu)")
    clips = animation.clips()
    for etiquette, x in (("optimisé", g), ("brut", gb)):
        durees = {n["name"]: max(x["accessors"][s["input"]]["max"][0] for s in n["samplers"]) for n in x.get("animations", [])}
        cibles = {(x["nodes"][c["target"]["node"]]["name"], c["target"]["path"]) for n in x.get("animations", []) for c in n["channels"]}
        voulues = {n: (clips[c["comme"]] if "comme" in c else c).get("duree") for n, c in clips.items()}
        interdites = [c for c in cibles if c[0] not in os_attendus or c[1] == "weights"]
        if list(sorted(durees)) != sorted(voulues) or any(abs(durees[n] - t) > 1e-3 for n, t in voulues.items()) or interdites:
            erreur(f"animations ({etiquette}) {durees} (attendu {voulues}), pistes interdites {interdites[:5]}")
        else:
            ok(f"animations ({etiquette}) : " + ", ".join(f"{n} {t:.3f} s" for n, t in durees.items()) + f" · {len(cibles)} pistes, os seulement")
    exa = ex.get("animations", {})
    if list(exa) != list(clips) or any("position" not in ex.get("approche_fauteuil", {}) or "vitesse_m_s" not in exa[n] for n in clips if n.startswith("marche")):
        erreur(f"extras des animations {exa}")
    np_ = [n.get("name") for n in g["nodes"]]
    for n, os_ in livres.items():
        i = np_.index(n)
        e = g["nodes"][i].get("extras", {})
        if i not in g["nodes"][np_.index(os_)].get("children", []) or e.get("visible_au_depart") is not False:
            erreur(f"{n} : porté par {os_} attendu, extras {e}")
    tri_livre = sum(triangles_maillage(g, g["nodes"][np_.index(n)]["mesh"]) for n in livres)
    if tri_livre > manga.config()["triangles_max"]:
        erreur(f"manga : {tri_livre} triangles > {manga.config()['triangles_max']}")
    ok(f"manga : {', '.join(livres)}, {tri_livre} triangles, portés par {manga.config()['os']}")
    controler_skin(g, "optimisé", os_attendus, squelette.attaches())
    controler_skin(gb, "brut", os_attendus, squelette.attaches())
    mem_t, tailles, _ = controler_materiaux(g, binaire, a)
    if any(max(t) > d["textures"]["normale_px"] for t in tailles.values()) or len(tailles) != 1:
        erreur(f"textures {tailles} (une seule, {d['textures']['normale_px']}² au plus)")
    if any(k in m.get("pbrMetallicRoughness", {}) for m in g["materials"] for k in ("baseColorTexture", "metallicRoughnessTexture")):
        erreur("texture de couleur ou de rugosité (aplats attendus)")
    tri = {g["nodes"][i]["name"]: triangles_maillage(g, n["mesh"]) for i, n in enumerate(g["nodes"]) if "mesh" in n}
    total = sum(tri.values())
    print("TRIANGLES " + " · ".join(f"{k.split('__', 1)[1]} {v}" for k, v in tri.items()) + f" · total {total} / budget "
          f"{b['triangles']} · primitives (appels de dessin) {sum(len(m['primitives']) for m in g['meshes'])}")
    if total > b["triangles"]:
        erreur(f"{total} triangles > {b['triangles']}")
    taille = os.path.getsize(a["glb"])
    print(f"TAILLE {os.path.basename(a['glb'])} : {taille} octets (brut {os.path.getsize(a['brut'])}) / budget {a['taille_max']}")
    if taille > a["taille_max"]:
        erreur(f"taille {taille} > {a['taille_max']}")
    sommets = sum(g["accessors"][p["attributes"]["POSITION"]]["count"] for m in g["meshes"] for p in m["primitives"])
    geo = memoire_geometrie(g) / 1e6
    print(f"MEMOIRE personnage : textures {mem_t:.2f} Mo + géométrie {geo:.2f} Mo ({sommets} sommets) = {mem_t + geo:.2f} Mo "
          f"/ {b['memoire_mo']:g} Mo")
    if mem_t + geo > b["memoire_mo"]:
        erreur(f"mémoire du personnage {mem_t + geo:.2f} Mo > {b['memoire_mo']:g}")
    gs, bs = lire_glb(os.path.join(os.path.dirname(a["glb"]), "salon.glb"))
    st, sg = memoire_textures(gs, bs) / 1e6, memoire_geometrie(gs) / 1e6
    scene = st + sg + mem_t + geo
    print(f"MEMOIRE scène : salon {st:.2f} Mo de textures + {sg:.2f} Mo de géométrie + personnage {mem_t + geo:.2f} Mo = "
          f"{scene:.2f} Mo / {b['memoire_scene_mo']:g} Mo")
    if scene > b["memoire_scene_mo"]:
        erreur(f"mémoire de la scène {scene:.2f} Mo > {b['memoire_scene_mo']:g}")
    rb, ro = (reimporter(os.path.abspath(a[k]), disable_bone_shape=True) for k in ("brut", "glb"))
    if set(rb) != set(ro) or any(rb[n]["triangles"] != ro[n]["triangles"] for n in rb if n in ro):
        erreur("réimport : objets ou triangles différents entre le brut et l'optimisé")
    ec = max(abs(rb[n]["boite"][k][i] - ro[n]["boite"][k][i]) for n in rb if rb[n]["boite"] for k in (0, 1) for i in range(3))
    bas = min(ro[n]["boite"][0].z for n in ro if ro[n]["boite"])
    haut = max(ro[n]["boite"][1].z for n in ro if ro[n]["boite"])
    print(f"REIMPORT {len(ro)} objets · triangles identiques · boîtes englobantes : écart max {ec * 1000:.3f} mm · pieds à "
          f"{bas:+.4f} m, sommet à {haut:.4f} m")
    if ec > TOLERANCE_M or abs(haut - bas - voulu["hauteur_m"]) > cf["controles"]["tolerance_hauteur"]:
        erreur(f"réimport : écart {ec * 1000:.2f} mm, hauteur {haut - bas:.4f} m")


def main():
    a = arguments()
    print(f"VERIFICATION {a['piece']} : {a['glb']} (brut {a['brut']})")
    g, binaire = lire_glb(a["glb"])
    gb, _ = lire_glb(a["brut"])
    if a["piece"] == "personnage":                       # A06
        verifier_personnage(a, g, gb, binaire)
        print(f"VERIFICATION {a['piece']} : " + ("OK" if not erreurs else f"{len(erreurs)} ERREUR(S)"))
        if erreurs:
            raise SystemExit(1)
        return
    par_role = controler_contrat(g, a)
    controler_origines(g, gb, par_role)
    _, tailles, couleurs = controler_materiaux(g, binaire, a)
    controler_meubles(g, gb, a, par_role, tailles)
    controler_assises(g, a, par_role)
    controler_petits_objets(g, gb, a, par_role, tailles, couleurs)

    tri = {g["nodes"][i]["name"]: triangles_maillage(g, g["nodes"][i]["mesh"])
           for i in range(len(g["nodes"])) if "mesh" in g["nodes"][i]}
    structure = sum(v for k, v in tri.items() if k.split("__", 1)[1] in ROLES_STRUCTURE)
    print("TRIANGLES " + " · ".join(f"{k.split('__', 1)[1]} {v}" for k, v in tri.items())
          + f" · total {sum(tri.values())} · structure {structure} / budget {a['budget_structure']}")
    if structure > a["budget_structure"]:
        erreur(f"structure : {structure} triangles > {a['budget_structure']}")
    plafond = None if a["piece"] == "exterieur" or a["petits_objets"] == 0 else maison._brute(a["piece"]).get("budget_triangles")
    if plafond is not None:                              # A12 : plafond de la pièce entière, zones de clic non dessinées
        dessines = sum(v for k, v in tri.items() if "__zone_clic_" not in k)
        print(f"TRIANGLES dessinés (hors zones de clic) : {dessines} / plafond {plafond}")
        if dessines > plafond:
            erreur(f"{dessines} triangles dessinés > {plafond}")
        perso = os.path.join(os.path.dirname(a["glb"]), "personnage.glb")
        gp, bp = lire_glb(perso)
        mo = [memoire_textures(g, binaire) / 1e6, memoire_textures(gp, bp) / 1e6, memoire_geometrie(g) / 1e6, memoire_geometrie(gp) / 1e6]
        cible = maison.donnees()["personnage"]["details"]["budget"]["memoire_scene_mo"]
        print(f"MEMOIRE scène : {a['piece']} {mo[0]:.2f} Mo de textures + {mo[2]:.2f} Mo de géométrie · personnage {mo[1]:.2f} + "
              f"{mo[3]:.2f} Mo · textures {mo[0] + mo[1]:.2f} Mo · total {sum(mo):.2f} Mo / {cible:g} Mo")
        if sum(mo) > cible:
            erreur(f"mémoire de la scène {sum(mo):.2f} Mo > {cible:g}")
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
        for k, bm in ib.get("morphs", {}).items():       # A04 : forme fermée des rideaux
            bo = io.get("morphs", {}).get(k)
            if bo is None:
                erreur(f"réimport {nom} : shape key {k} absente de l'optimisé")
                continue
            e = max(max(abs(bm[j][i] - bo[j][i]) for i in range(3)) for j in (0, 1))
            print(f"REIMPORT {nom} shape key {k} : boîte {tuple(round(x, 3) for x in bo[0])} -> "
                  f"{tuple(round(x, 3) for x in bo[1])} · écart brut / optimisé {e * 1000:.3f} mm")
            if e > TOLERANCE_M:
                erreur(f"réimport {nom} : shape key {k} décalée de {e * 1000:.2f} mm")
        if "__anim_" in nom:
            e = (ib["origine"] - io["origine"]).length
            print(f"ORIGINE {nom} (réimport, repère Blender) : brut {tuple(round(x, 4) for x in ib['origine'])} · "
                  f"optimisé {tuple(round(x, 4) for x in io['origine'])} · écart {e * 1000:.3f} mm")
            if e > TOLERANCE_M:
                erreur(f"{nom} : origine déplacée au réimport ({e * 1000:.2f} mm)")
    controler_zones_et_ecran(g, a["piece"], r_opt)      # scène courante : l'optimisé réimporté
    controler_pose_fenetres(g, a["piece"], r_opt)
    print(f"REIMPORT {len(r_opt)} objets · triangles identiques · boîtes englobantes : écart max "
          f"{ecart_max * 1000:.3f} mm (tolérance {TOLERANCE_M * 1000:g} mm)")
    print(f"VERIFICATION {a['piece']} : " + ("OK" if not erreurs else f"{len(erreurs)} ERREUR(S)"))
    if erreurs:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
