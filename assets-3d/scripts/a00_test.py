"""A00 — socle des assets 3D : maquette de toute la maison et pièce test exportée selon le contrat.

Produit (chemins relatifs à assets-3d/) :
  blend/a00_test.blend                  scène de travail (non versionnée)
  blend/textures/<matériau>/*.png       textures répétables cuites (cache, non versionné, voir lib/materiaux.py)
  blend/ao_a00/*.png                    AO cuites de la pièce test (non versionnées, embarquées dans le GLB)
  export/brut/piece_test.glb            export brut de la pièce test (+Y up, extras, sans caméra ni lumière)
  apercus/a00/plan_rdc.png, plan_etage.png, maison.png, coupe_rdc.png, coupe_etage.png, piece_test.png

Lancement (voir reconstruire.sh et CONVENTIONS §1), depuis la racine du dépôt :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/a00_test.py

Toutes les dimensions de la maison viennent de maison.json (lib/maison.py) : aucune n'est écrite ici. Les seules
valeurs du script sont celles de la maquette et de la pièce test (taille de l'objet animé, décalage d'un point de
passage, taille des étiquettes des aperçus…).

Idempotent : repart d'une scène vide, vide puis reconstruit ses propres collections (MAQUETTE et ses PIECE_*,
PIECE_TEST, APERCU_A00) ; la maquette est même construite deux fois de suite et comparée (ligne IDEMPOTENCE).
Cycles CPU graine 0 pour les cuissons : mêmes fichiers à chaque exécution.
"""

import hashlib
import math
import os
import sys

import bmesh
import bpy

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "lib"))

import apercu  # noqa: E402
import cuisson  # noqa: E402
import export  # noqa: E402
import maison  # noqa: E402
import materiaux  # noqa: E402
import outils  # noqa: E402
import palette  # noqa: E402

ASSETS = os.path.dirname(ICI)
BLEND = os.path.join(ASSETS, "blend", "a00_test.blend")
AO_DOSSIER = os.path.join(ASSETS, "blend", "ao_a00")
BRUT = os.path.join(ASSETS, "export", "brut")
APERCUS = os.path.join(ASSETS, "apercus", "a00")

PIECE_TEST = "piece_test"
EMPRISE_TEST = "bureau"                  # la pièce test reprend l'emprise du bureau (consigne A00)
BUDGET_STRUCTURE = 3000                  # triangles de la structure d'une pièce (sol, plafond, murs)
AO = dict(cuisson.AO_DEFAUT)
TAILLE_AO = 1024
EPS = 1e-4

COL_MAQUETTE, COL_TEST, COL_APERCU = "MAQUETTE", "PIECE_TEST", "APERCU_A00"
erreur = outils.erreur


# ====================================================================== matériaux

def creer_materiaux():
    tex_mur = materiaux.textures("mur_briques")
    tex_toit = materiaux.textures("toit_tuiles")
    mats = {
        "brique": materiaux.pbr_materiau("MAT_mur_briques", textures=tex_mur),
        "tuile": materiaux.pbr_materiau("MAT_toit_tuiles", textures=tex_toit),
        "interieur": materiaux.pbr_materiau("MAT_interieur", couleur=palette.INTERIEUR_GRIS, rugosite=0.85),
        "marches": materiaux.pbr_materiau("MAT_marches", couleur="#9A7B5F", rugosite=0.6),
    }
    mats["marches_b"] = materiaux.pbr_materiau("MAT_marches_b", couleur="#7F6450", rugosite=0.6)
    for p in maison.pieces():
        mats[f"sol_{p['nom']}"] = materiaux.pbr_materiau(f"MAT_sol_{p['nom']}", couleur=p["couleur_plan"],
                                                         rugosite=0.7)
    for m in mats.values():
        ombre_faces_avant(m)
    return mats


def ombre_faces_avant(m):
    """Aperçus : seules les faces AVANT vues du soleil projettent une ombre (Eevee « Backface Culling Shadow »,
    équivalent de `material.shadowSide = THREE.FrontSide`, recommandé à P02, CONVENTIONS §12). Le plafond, surface
    à une face tournée vers le bas, ne masque donc pas le soleil dans une vue en coupe. Sans effet sur le GLB."""
    m.use_backface_culling_shadow = True
    return m


def materiaux_par_face(obj, mats):
    """Brique sur les faces posées sur le contour de la maison et tournées vers l'extérieur, gris ailleurs
    (tableaux des ouvertures, dessus des murs, faces intérieures)."""
    (ex0, ex1), (ey0, ey1) = maison.emprise()
    me = obj.data
    me.materials.clear()
    me.materials.append(mats["interieur"])
    me.materials.append(mats["brique"])
    for f in me.polygons:
        c, n = f.center, f.normal
        dehors = ((abs(c.x - ex0) < EPS and n.x < -0.99) or (abs(c.x - ex1) < EPS and n.x > 0.99)
                  or (abs(c.y - ey0) < EPS and n.y < -0.99) or (abs(c.y - ey1) < EPS and n.y > 0.99))
        f.material_index = 1 if dehors else 0


# ====================================================================== géométrie (depuis maison.json)

def rectangles_moins_trou(x, y, trou):
    """Rectangle [x0, x1] × [y0, y1] moins un trou rectangulaire (découpé en au plus 4 rectangles)."""
    (x0, x1), (y0, y1) = x, y
    if trou is None:
        return [((x0, x1), (y0, y1))]
    hx0, hx1 = max(x0, trou["x"][0]), min(x1, trou["x"][1])
    hy0, hy1 = max(y0, trou["y"][0]), min(y1, trou["y"][1])
    if hx1 <= hx0 + EPS or hy1 <= hy0 + EPS:
        return [((x0, x1), (y0, y1))]
    morceaux = [((x0, hx0), (y0, y1)), ((hx1, x1), (y0, y1)), ((hx0, hx1), (y0, hy0)), ((hx0, hx1), (hy1, y1))]
    return [m for m in morceaux if m[0][1] - m[0][0] > EPS and m[1][1] - m[1][0] > EPS]


def zone_dalle(p):
    """Emprise de la dalle d'une zone : entre les faces intérieures des murs extérieurs, et jusqu'à la limite exacte
    de la zone voisine (plateau ouvert) : les dalles de deux zones voisines se touchent sans se recouvrir."""
    return tuple(p["interieur"]["x"]), tuple(p["interieur"]["y"])


def tremie_de(p):
    """Trémie qui traverse la dalle (pièce de l'étage) ou le plafond (pièce du dessous) de la pièce `p`."""
    tr = maison.tremie()
    if p["niveau"] == tr["niveau"] and p["nom"] == tr["piece"]:
        return tr
    if p["niveau"] == tr["niveau"] - 1:
        x, y = p["interieur"]["x"], p["interieur"]["y"]
        if tr["x"][0] < x[1] and tr["x"][1] > x[0] and tr["y"][0] < y[1] and tr["y"][1] > y[0]:
            return tr
    return None


def mur(nom, m, col, mats, outils_col):
    """Un mur (boîte de maison.murs) percé de ses ouvertures (Boolean exact, appliqué), arêtes vives."""
    obj = outils.boite(nom, m["mini"], m["maxi"], col, chanfrein=maison.donnees()["murs"]["chanfrein_structure"])
    for o in m["ouvertures"]:
        mini, maxi = maison.decoupe(m, o)
        coupe = outils.boite(f"OUTIL_{nom}_{o['nom']}", mini, maxi, outils_col, chanfrein=0)
        coupe.hide_render = True
        mod = obj.modifiers.new(o["nom"], "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = coupe
    outils.appliquer_modificateurs([obj])
    materiaux_par_face(obj, mats)
    obj["cote"] = m["cote"]
    return obj


def sol(nom, p, col, mats):
    """Dalle de la pièce (dessus = sol fini), percée de la trémie s'il y a lieu ; face du dessous omise (jamais
    vue : sous la maison, ou confondue avec le plafond du dessous)."""
    x, y = zone_dalle(p)
    morceaux = []
    for i, (rx, ry) in enumerate(rectangles_moins_trou(x, y, tremie_de(p) if p["niveau"] > 0 else None)):
        morceaux.append(outils.boite(f"{nom}_{i}", (rx[0], ry[0], p["sol_z"] - p["dalle"]),
                                     (rx[1], ry[1], p["sol_z"]), col, chanfrein=0, faces_omises=("-z",),
                                     materiau=mats[f"sol_{p['nom']}"]))
    return outils.fusionner(morceaux, nom) if len(morceaux) > 1 else _renommer(morceaux[0], nom)


def plafond(nom, p, col, mats):
    """Plafond : surface à une face tournée vers le bas (faces arrière masquées : invisible vue d'au-dessus), entre
    les faces des murs, percée de la trémie au-dessus de l'escalier."""
    me = bpy.data.meshes.new(nom)
    bm = bmesh.new()
    z = p["plafond_z"]
    for rx, ry in rectangles_moins_trou(p["interieur"]["x"], p["interieur"]["y"], tremie_de(p)
                                        if p["niveau"] < maison.tremie()["niveau"] else None):
        v = [bm.verts.new(c) for c in ((rx[0], ry[0], z), (rx[0], ry[1], z), (rx[1], ry[1], z), (rx[1], ry[0], z))]
        bm.faces.new(v)                                   # ordre choisi : normale vers −Z
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(nom, me)
    col.objects.link(obj)
    me.materials.append(mats["interieur"])
    return obj


def marches(nom, col, mats):
    """Volée droite en marches pleines (une boîte par giron), d'après maison.escalier()."""
    e = maison.escalier()
    sol_z = maison.piece(e["piece"])["sol_z"]
    blocs = [outils.boite(f"{nom}_{m['i']:02d}", (m["x"][0], e["y"][0], sol_z), (m["x"][1], e["y"][1], m["z"]), col,
                          chanfrein=0, faces_omises=("-z",), materiau=mats["marches" if m["i"] % 2 else "marches_b"])
             for m in e["marches"]]
    return outils.fusionner(blocs, nom)


def toit(nom, col, mats):
    """Toit à deux pans (prisme selon X, chanfrein léger) et pignons est / ouest en briques (maison.toit())."""
    t = maison.toit()
    (ex0, ex1), _ = maison.emprise()
    pente = math.radians(t["pente_deg"])
    tg = math.tan(pente)
    W = t["demi_portee"] + t["debord_egout"]
    e = t["epaisseur"] / math.cos(pente)
    cy = t["centre_y"]
    z_egout = t["appui_z"] - t["debord_egout"] * tg   # dessous des pans : passe par l'arête haute extérieure du mur
    z_faitage = t["faitage_z"]
    profil = [(cy + W, z_egout), (cy + W, z_egout + e), (cy, z_faitage + e), (cy - W, z_egout + e),
              (cy - W, z_egout), (cy, z_faitage)]
    pans = prisme_x(f"{nom}__pans", profil, -t["longueur"] / 2 + (ex0 + ex1) / 2, t["longueur"] / 2 + (ex0 + ex1) / 2,
                    col)
    if t["chanfrein"] > 0:
        mod = pans.modifiers.new("Bevel", "BEVEL")
        mod.width = t["chanfrein"]
        mod.segments = 1
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(30)
        mod.use_clamp_overlap = True
        outils.lisser(pans)
        outils.appliquer_modificateurs([pans])
    pans.data.materials.append(mats["tuile"])
    ep = maison.donnees()["murs"]["exterieur_epaisseur"]
    triangle = [(cy - t["demi_portee"], t["appui_z"]), (cy + t["demi_portee"], t["appui_z"]), (cy, z_faitage)]
    pignons = []
    for cote, (xa, xb) in (("ouest", (ex0, ex0 + ep)), ("est", (ex1 - ep, ex1))):
        pg = prisme_x(f"{nom}__pignon_{cote}", triangle, xa, xb, col)
        materiaux_par_face(pg, mats)
        pignons.append(pg)
    return [pans] + pignons


def prisme_x(nom, profil, xa, xb, col):
    """Prisme extrudé selon X, de xa à xb, à partir d'un profil (y, z) (C04, C09)."""
    me = bpy.data.meshes.new(nom)
    bm = bmesh.new()
    gauche = [bm.verts.new((xa, y, z)) for y, z in profil]
    droite = [bm.verts.new((xb, y, z)) for y, z in profil]
    n = len(profil)
    bm.faces.new(droite)
    bm.faces.new(list(reversed(gauche)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((gauche[i], gauche[j], droite[j], droite[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(nom, me)
    col.objects.link(obj)
    return obj


def _renommer(obj, nom):
    obj.name = nom
    obj.data.name = nom
    return obj


def garde_corps(nom, col, mats):
    """Garde-corps de la trémie (maison.garde_corps) : volume plein, une boîte par côté, fusionnées. Proposition A00,
    à valider à l'œil par Kévin."""
    g = maison.garde_corps()
    blocs = [outils.boite(f"{nom}_{c}", mini, maxi, col, chanfrein=0, faces_omises=("-z",),
                          materiau=mats["interieur"]) for c, (mini, maxi) in g["boites"].items()]
    return outils.fusionner(blocs, nom) if len(blocs) > 1 else _renommer(blocs[0], nom)


def construire_piece(nom_piece, prefixe, col, mats, outils_col):
    """Toutes les parties d'une zone, chacune un objet : sol, plafond, tronçons de murs extérieurs (par côté),
    marches, garde-corps."""
    p = maison.piece(nom_piece)
    parties = {"sol": sol(f"{prefixe}__sol", p, col, mats), "plafond": plafond(f"{prefixe}__plafond", p, col, mats)}
    for m in maison.murs(nom_piece):
        parties[f"mur_{m['cote']}"] = mur(f"{prefixe}__mur_{m['cote']}", m, col, mats, outils_col)
    if nom_piece == maison.escalier()["piece"]:
        parties["marches"] = marches(f"{prefixe}__marches", col, mats)
    if nom_piece == maison.garde_corps()["piece"]:
        parties["garde_corps"] = garde_corps(f"{prefixe}__garde_corps", col, mats)
    for o in parties.values():
        o["piece"] = nom_piece
        o["niveau"] = p["niveau"]
    return p, parties


# ====================================================================== maquette

def maquette(mats):
    outils.vider_collection(COL_MAQUETTE)
    racine = outils.collection(COL_MAQUETTE)
    outils_col = outils.collection("OUTILS_A00")
    res = {}
    for p in maison.pieces():
        col = outils.collection(f"PIECE_{p['nom'].upper()}", racine)
        _, parties = construire_piece(p["nom"], f"m_{p['nom']}", col, mats, outils_col)
        res[p["nom"]] = parties
    col = outils.collection("PIECE_TOIT", racine)
    res["toit"] = {o.name.split("__")[1]: o for o in toit("m_toit", col, mats)}
    for o in res["toit"].values():
        o["piece"], o["niveau"] = "toit", len(maison.niveaux())
    outils.vider_collection("OUTILS_A00")
    for parties in res.values():
        for o in parties.values():
            cuisson.uv_repetees(o, materiaux.UV_REPETE, materiaux.REPETITION_M)
    return res


def raccords(res):
    """Raccords des zones sur la géométrie construite (plateaux ouverts) : par niveau, les faces du dessus des sols
    et les plafonds doivent paver exactement l'intérieur (aire attendue, aucun chevauchement : pas de z-fighting,
    pas de jour). Complète maison.controle_plan(), qui fait le même calcul sur le plan."""
    lignes, ok = maison.controle_plan()
    for ligne in lignes:
        print(f"PLAN {ligne}")
    if not ok:
        erreur("plan : raccords des zones non conformes")
    (ex0, ex1), (ey0, ey1) = maison.emprise()
    ep = maison.donnees()["murs"]["exterieur_epaisseur"]
    interieur = (ex1 - ex0 - 2 * ep) * (ey1 - ey0 - 2 * ep)
    tr = maison.tremie()
    trou = (tr["x"][1] - tr["x"][0]) * (tr["y"][1] - tr["y"][0])
    for n in maison.niveaux():
        for role, z, sens in (("sol", n["sol_z"], 1), ("plafond", n["sol_z"] + n["hauteur_sous_plafond"], -1)):
            rects = []
            for parties in res.values():
                o = parties.get(role)
                if o is None or o["niveau"] != n["id"]:
                    continue
                m = o.matrix_world
                for f in o.data.polygons:
                    if abs((m @ f.center).z - z) < EPS and f.normal.z * sens > 0.99:
                        xs = [(m @ o.data.vertices[i].co).x for i in f.vertices]
                        ys = [(m @ o.data.vertices[i].co).y for i in f.vertices]
                        rects.append(((min(xs), max(xs)), (min(ys), max(ys)), f.area))
            aire = sum(r[2] for r in rects)
            chev = 0.0
            for i, a in enumerate(rects):
                for b in rects[i + 1:]:
                    dx = min(a[0][1], b[0][1]) - max(a[0][0], b[0][0])
                    dy = min(a[1][1], b[1][1]) - max(a[1][0], b[1][0])
                    if dx > EPS and dy > EPS:
                        chev += dx * dy
            # trémie : percée dans le sol de l'étage et dans le plafond du dessous
            perce = (role == "sol" and n["id"] == tr["niveau"]) or (role == "plafond" and n["id"] == tr["niveau"] - 1)
            attendu = interieur - (trou if perce else 0.0)
            bon = abs(aire - attendu) < 1e-3 and chev < 1e-6
            print(f"RACCORDS niveau {n['id']} {role}s : {len(rects)} faces · aire {aire:.4f} / attendu {attendu:.4f} m²"
                  f" · chevauchement {chev:.6f} m² -> {'OK' if bon else 'ERREUR'}")
            if not bon:
                erreur(f"raccords des {role}s du niveau {n['id']}")


def signature(res):
    """Empreinte de la maquette : noms, sommets en coordonnées monde arrondis au 0,1 mm, faces (indices et
    matériau de chaque face) et matériaux de chaque objet. Deux constructions identiques -> même empreinte."""
    objets = sorted((o for parties in res.values() for o in parties.values()), key=lambda o: o.name)
    h = hashlib.sha256()
    for o in objets:
        h.update(o.name.encode())
        if o.type == "MESH":
            m = o.matrix_world
            for v in o.data.vertices:
                h.update(("%.4f,%.4f,%.4f;" % tuple(m @ v.co)).encode())
            for f in o.data.polygons:
                h.update(("%s/%d;" % (",".join(map(str, f.vertices)), f.material_index)).encode())
            h.update("|".join(s.material.name if s.material else "-" for s in o.material_slots).encode())
    tri = {k: outils.triangles(list(v.values())) for k, v in res.items()}
    return h.hexdigest()[:16], len(objets), tri


# ====================================================================== pièce test (contrat §5)

def piece_test(mats):
    outils.vider_collection(COL_TEST)
    col = outils.collection(COL_TEST)
    outils_col = outils.collection("OUTILS_A00")
    p, parties = construire_piece(EMPRISE_TEST, PIECE_TEST, col, mats, outils_col)
    outils.vider_collection("OUTILS_A00")
    cam = maison.donnees()["camera_interieure"]
    pref = PIECE_TEST

    racine = outils.empty(f"{pref}__racine", col, proprietes={
        "piece": PIECE_TEST, "niveau": p["niveau"], "maison_version": maison.version(),
        "emprise": {"x": list(p["x"]), "y": list(p["y"])}, "type": "test",
        "emprise_de": EMPRISE_TEST}, affichage="ARROWS", taille=0.5)

    # Structure : sol, plafond, garde-corps et tronçons de murs de fond (nord, ouest) fusionnés, s'il y en a (la
    # zone du bureau n'en a pas) ; tronçons côté caméra (sud, est) séparés et masquables.
    fond = [parties[k] for k in ("sol", "plafond", "garde_corps", "marches") if k in parties]
    fond += [parties[f"mur_{c}"] for c in p["murs_de_fond"] if f"mur_{c}" in parties]
    statique = outils.fusionner(fond, f"{pref}__statique")
    masquables = {}
    for c in p["murs_masquables"]:
        if f"mur_{c}" not in parties:
            continue
        o = parties[f"mur_{c}"]
        o["masquable"] = True
        o["cote"] = c
        masquables[c] = o
    for o in [statique] + list(masquables.values()):
        for k in ("piece", "niveau"):
            if k in o.keys():
                del o[k]

    ix, iy = p["interieur"]["x"], p["interieur"]["y"]
    cx, cy = (ix[0] + ix[1]) / 2, (iy[0] + iy[1]) / 2
    diag = math.hypot(ix[1] - ix[0], iy[1] - iy[0])
    vides = [
        outils.empty(f"{pref}__camera_cible", col, (cx, cy, p["sol_z"] + 1.0), proprietes={
            "vers_camera": cam["vers_camera_gltf"], "vue": "interieure_isometrique",
            "cadrage_m": round(diag * 1.1, 3)}),
        outils.empty(f"{pref}__lumiere_plafond", col, (cx, cy, p["plafond_z"] - 0.3), proprietes={
            "type": "point", "couleur": "#FFD8A8", "puissance": 25.0, "unite": "cd", "portee_m": 6.0,
            "ombres": False}),
    ]
    # Point de passage d'entrée : plateau ouvert, sans porte ; 0,45 m à l'intérieur de la limite ouest (côté
    # salon), au milieu de la zone. `zone_voisine` dit vers quelle zone il mène.
    vides += [
        outils.empty(f"{pref}__wp_entree", col, (ix[0] + 0.45, cy, p["sol_z"]), proprietes={
            "wp": "entree", "voisins": ["centre"], "zone_voisine": "salon"}, affichage="SINGLE_ARROW"),
        outils.empty(f"{pref}__wp_centre", col, (cx, cy, p["sol_z"]), proprietes={
            "wp": "centre", "voisins": ["entree"]}, affichage="SINGLE_ARROW"),
    ]

    # Objet animé : panneau de 0,5 × 0,03 × 0,9 m près de la limite nord ; origine = charnière (arête
    # verticale gauche, au sol), PAS au centre de sa base : c'est ce que la quantification déplacerait.
    charniere = (ix[0] + 0.6, iy[1] - 0.05, p["sol_z"])
    me = bpy.data.meshes.new(f"{pref}__anim_test")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = (v.co.x + 0.5) * 0.5
        v.co.y = (v.co.y - 0.5) * 0.03
        v.co.z = (v.co.z + 0.5) * 0.9
    bm.to_mesh(me)
    bm.free()
    anim = bpy.data.objects.new(f"{pref}__anim_test", me)
    col.objects.link(anim)
    anim.location = charniere
    me.materials.append(materiaux.pbr_materiau("MAT_anim_test", couleur="#7A5C8E", rugosite=0.5))
    for k, v in {"anim": "rotation", "axe_gltf": "y", "amplitude_deg": 100.0,
                 "pivot": "charnière : arête verticale gauche, au sol"}.items():
        anim[k] = v

    # Zone de clic : boîte simple autour du panneau (12 triangles), sans matériau (l'application ne la
    # dessine pas), cachée au rendu et à la cuisson.
    zone = outils.boite(f"{pref}__zone_clic", (charniere[0] - 0.05, charniere[1] - 0.6, p["sol_z"]),
                        (charniere[0] + 0.55, charniere[1] + 0.02, p["sol_z"] + 1.0), col, chanfrein=0)
    zone["cliquable"] = True
    zone["cible"] = "anim_test"
    zone.hide_render = True

    for o in [statique, *masquables.values(), anim, zone, *vides]:
        o.parent = racine

    # UV : REPETE (TEXCOORD_0, densité 341,3 px/m) puis AO (TEXCOORD_1, unique par objet).
    a_cuire = {"statique": statique, **{f"mur_{c}": o for c, o in masquables.items()}, "anim_test": anim}
    for o in a_cuire.values():
        cuisson.uv_repetees(o, materiaux.UV_REPETE, materiaux.REPETITION_M)
    for o in a_cuire.values():
        cuisson.uv_uniques(o, materiaux.UV_AO, TAILLE_AO)
        noms = [u.name for u in o.data.uv_layers]
        if noms != [materiaux.UV_REPETE, materiaux.UV_AO]:
            erreur(f"couches UV de {o.name} : {noms}")
        o.data.uv_layers.active = o.data.uv_layers[materiaux.UV_REPETE]
    ao = cuisson.ao_objets(a_cuire, materiaux.UV_AO, pref, AO_DOSSIER, TAILLE_AO, AO,
                           collections_visibles={COL_TEST})
    for role, o in a_cuire.items():
        o.data.uv_layers.active = o.data.uv_layers[materiaux.UV_REPETE]
        for i, m in enumerate(list(o.data.materials)):      # jamais materials.clear() (indices des faces)
            o.data.materials[i] = materiaux.avec_ao(m, ao[role], f"__{role}")

    structure = outils.compter_triangles([statique, *masquables.values()], BUDGET_STRUCTURE,
                                         f"structure {pref} (statique + murs masquables)")
    outils.compter_triangles(outils.objets_de(col), None, f"{pref} complet (zone de clic et objet animé compris)")
    for o in [statique, *masquables.values(), anim]:
        utilises = sorted({o.data.materials[f.material_index].name for f in o.data.polygons})
        print(f"MATERIAUX {o.name} : {', '.join(utilises)}")
    for c, o in masquables.items():
        if maison.exterieur(EMPRISE_TEST, c) and not any("briques" in o.data.materials[f.material_index].name
                                                          for f in o.data.polygons):
            erreur(f"{o.name} : mur extérieur sans face en briques")
    objets = [racine] + list(racine.children)
    export.glb(os.path.join(BRUT, f"{pref}.glb"), objets)
    return {"racine": racine, "statique": statique, "masquables": masquables, "anim": anim, "zone": zone,
            "vides": vides, "structure": structure}


# ====================================================================== aperçus

def materiau_apercu(nom, couleur, alpha=1.0, emission=0.0):
    m = bpy.data.materials.get(nom) or materiaux.pbr_materiau(nom, couleur=couleur, rugosite=0.6)
    m.use_backface_culling = False
    ombre_faces_avant(m)
    bsdf = m.node_tree.nodes["BSDF"]
    if alpha < 1:
        bsdf.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except (AttributeError, TypeError):
            m.blend_method = "BLEND"
    if emission > 0:
        bsdf.inputs["Emission Color"].default_value = palette.hex_vers_lineaire(couleur)
        bsdf.inputs["Emission Strength"].default_value = emission
    return m


def texte(nom, corps, col, position, taille=0.4, rotation_z=0.0, couleur="#2B2B2B"):
    cu = bpy.data.curves.new(nom, "FONT")
    cu.body = corps
    cu.size = taille
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    o = bpy.data.objects.new(nom, cu)
    o.location = position
    o.rotation_euler = (0.0, 0.0, math.radians(rotation_z))
    col.objects.link(o)
    cu.materials.append(materiau_apercu(f"APERCU_encre_{couleur[1:]}", couleur))
    return o


def silhouette(col, position, hauteur=1.75):
    """Silhouette humaine provisoire (cylindre + sphère) de 1,75 m, pour juger l'échelle. Jamais exportée."""
    m = materiau_apercu("APERCU_silhouette", palette.SILHOUETTE)
    rayon_tete = 0.125
    corps_h = hauteur - 2 * rayon_tete
    me = bpy.data.meshes.new("APERCU_silhouette")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.2, radius2=0.17, depth=corps_h)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, corps_h / 2))
    tete = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=rayon_tete)
    bmesh.ops.translate(bm, verts=tete["verts"], vec=(0, 0, hauteur - rayon_tete))
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("APERCU_silhouette", me)
    o.location = position
    me.materials.append(m)
    col.objects.link(o)
    return o


def fleche_camera(col, position, taille=0.6):
    """Flèche posée au sol, au sud-est, pointée vers le nord-ouest : direction de la caméra intérieure."""
    me = bpy.data.meshes.new("APERCU_fleche")
    s = taille
    pts = [(0, 0.5 * s), (-0.35 * s, 0), (-0.12 * s, 0), (-0.12 * s, -0.6 * s), (0.12 * s, -0.6 * s),
           (0.12 * s, 0), (0.35 * s, 0)]
    me.from_pydata([(x, y, 0) for x, y in pts], [], [list(range(len(pts)))])
    o = bpy.data.objects.new("APERCU_fleche", me)
    o.location = position
    o.rotation_euler = (0, 0, math.radians(45))       # pointe vers −X +Y : la caméra regarde vers le nord-ouest
    me.materials.append(materiau_apercu("APERCU_rouge", "#D0364B"))
    col.objects.link(o)
    return o


def ao_dans_couleur(objets):
    """Aperçu Blender seulement (après l'export) : couleur × AO (Eevee ignore le groupe glTF), comme C09."""
    for o in objets:
        for m in o.data.materials:
            nt = m.node_tree
            if "AO" not in nt.nodes or "APERCU_mul" in nt.nodes:
                continue
            bsdf, ao = nt.nodes["BSDF"], nt.nodes["AO"]
            mul = nt.nodes.new("ShaderNodeMix")
            mul.name = "APERCU_mul"
            mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
            mul.inputs["Factor"].default_value = 1.0
            if "COULEUR" in nt.nodes:
                nt.links.new(nt.nodes["COULEUR"].outputs["Color"], materiaux.prise(mul.inputs, "A_Color"))
            else:
                materiaux.prise(mul.inputs, "A_Color").default_value = bsdf.inputs["Base Color"].default_value
            nt.links.new(ao.outputs["Color"], materiaux.prise(mul.inputs, "B_Color"))
            nt.links.new(materiaux.prise(mul.outputs, "Result_Color"), bsdf.inputs["Base Color"])


class CoupeDePlan:
    """Pendant les plans : faces arrière visibles et sombres (la caméra est dans l'épaisseur des murs et des
    marches coupés : on voit l'intérieur de leurs boîtes, rendu en gris foncé comme une coupe d'architecte),
    faces avant inchangées (appuis de fenêtre, seuils, dessus des marches sous la coupe)."""

    SOMBRE = "#3C3C40"

    def __init__(self, mats):
        self.mats = mats

    def __enter__(self):
        for m in self.mats:
            nt = m.node_tree
            bsdf = nt.nodes["BSDF"]
            geo = nt.nodes.new("ShaderNodeNewGeometry")
            geo.name = "PLAN_geo"
            mix = nt.nodes.new("ShaderNodeMix")
            mix.name = "PLAN_mix"
            mix.data_type = "RGBA"
            liens = list(bsdf.inputs["Base Color"].links)
            if liens:
                nt.links.new(liens[0].from_socket, materiaux.prise(mix.inputs, "A_Color"))
            else:
                materiaux.prise(mix.inputs, "A_Color").default_value = bsdf.inputs["Base Color"].default_value
            materiaux.prise(mix.inputs, "B_Color").default_value = palette.hex_vers_lineaire(self.SOMBRE)
            nt.links.new(geo.outputs["Backfacing"], mix.inputs["Factor"])
            nt.links.new(materiaux.prise(mix.outputs, "Result_Color"), bsdf.inputs["Base Color"])
            m.use_backface_culling = False
        return self

    def __exit__(self, *exc):
        for m in self.mats:
            nt = m.node_tree
            bsdf, mix = nt.nodes["BSDF"], nt.nodes["PLAN_mix"]
            liens = list(materiaux.prise(mix.inputs, "A_Color").links)
            if liens:
                nt.links.new(liens[0].from_socket, bsdf.inputs["Base Color"])
            else:
                for lien in list(bsdf.inputs["Base Color"].links):
                    nt.links.remove(lien)
                bsdf.inputs["Base Color"].default_value = materiaux.prise(mix.inputs, "A_Color").default_value
            nt.nodes.remove(mix)
            nt.nodes.remove(nt.nodes["PLAN_geo"])
            m.use_backface_culling = True


def apercus(maq, test, mats):
    scene = bpy.context.scene
    outils.vider_collection(COL_APERCU)
    col = outils.collection(COL_APERCU)
    apercu.regler_rendu(scene)
    apercu.monde(scene)
    soleil_iso = apercu.soleil("APERCU_soleil_iso", col)                       # vient du sud-est (C09)
    soleil_haut = apercu.soleil("APERCU_soleil_haut", col, energie=3.5, rotation_deg=(0.0, 0.0, 0.0))  # plans
    cam_iso = apercu.camera("APERCU_camera_iso", col, apercu.ROTATION_ISO)
    cam_dessus = apercu.camera("APERCU_camera_dessus", col, apercu.ROTATION_DESSUS)

    salon = maison.piece("salon")
    sx, sy = salon["interieur"]["x"], salon["interieur"]["y"]
    humain = silhouette(col, ((sx[0] + sx[1]) / 2 + 1.0, (sy[0] + sy[1]) / 2 - 1.0, salon["sol_z"]))
    entree = next(o for o in maison.ouvertures() if o["nom"] == "porte_entree")
    humain_dehors = silhouette(col, (entree["centre"] + 1.2, entree["plan"]["valeur"] - 1.5, salon["sol_z"]))
    (ex0, ex1), (ey0, ey1) = maison.emprise()
    terrain = outils.boite("APERCU_sable", (ex0 - 15, ey0 - 15, -0.06), (ex1 + 15, ey1 + 15, -0.01), col, chanfrein=0,
                           materiau=materiau_apercu("APERCU_sable", palette.SABLE_COMPARAISON))

    par_niveau = {}
    for nom, parties in maq.items():
        for o in parties.values():
            par_niveau.setdefault(o["niveau"], []).append(o)
    tous = [o for parties in maq.values() for o in parties.values()]
    masquables = {o for parties in maq.values() for k, o in parties.items()
                  if k.startswith("mur_") and k[4:] in maison.donnees()["camera_interieure"]["murs_masquables"]}

    # Étiquettes des plans : nom des pièces, ouvertures, caméra, échelle.
    etiquettes = {}
    for p in maison.pieces():
        ix, iy = p["interieur"]["x"], p["interieur"]["y"]
        cx, cy = (ix[0] + ix[1]) / 2, (iy[0] + iy[1]) / 2
        if p["nom"] == "escalier":
            cy = (iy[0] + maison.escalier()["y"][0]) / 2
        z = p["sol_z"] + 0.02
        corps = f"{p['nom'].upper()}\n{p['x'][1] - p['x'][0]:g} x {p['y'][1] - p['y'][0]:g} m"
        etiquettes.setdefault(p["niveau"], []).append(texte(f"APERCU_txt_{p['nom']}", corps, col, (cx, cy, z)))
    for o in maison.ouvertures():
        n = maison.niveau(o["niveau"])
        axe, v = o["plan"]["axe"], o["plan"]["valeur"]
        dehors = {"x": (ex0, ex1), "y": (ey0, ey1)}[axe]
        # étiquette hors de la maison (toutes les ouvertures sont dans des murs extérieurs)
        decal = -0.45 if abs(v - dehors[0]) < EPS else 0.45
        corps = o["nom"].replace("_", " ")
        if axe == "y":
            pos, rot = (o["centre"], v + decal, n["sol_z"] + 0.02), 0.0
        else:
            pos, rot = (v + decal, o["centre"], n["sol_z"] + 0.02), 90.0
        etiquettes.setdefault(o["niveau"], []).append(
            texte(f"APERCU_txt_{o['nom']}", corps, col, pos, taille=0.2, rotation_z=rot, couleur="#1F4E8C"))
    tr = maison.tremie()
    etiquettes[tr["niveau"]].append(texte("APERCU_txt_tremie", "tremie", col,
                                          ((tr["x"][0] + tr["x"][1]) / 2, (tr["y"][0] + tr["y"][1]) / 2,
                                           maison.niveau(tr["niveau"])["sol_z"] + 0.02), taille=0.25,
                                          couleur="#8C1F3A"))
    for n in maison.niveaux():
        f = fleche_camera(col, (ex1 + 0.7, ey0 - 0.7, n["sol_z"] + 0.02))
        t = texte(f"APERCU_txt_camera_{n['id']}", "camera", col, (ex1 + 0.7, ey0 - 1.25, n["sol_z"] + 0.02),
                  taille=0.22, couleur="#D0364B")
        etiquettes[n["id"]] += [f, t]
        etiquettes[n["id"]].append(texte(f"APERCU_txt_nord_{n['id']}", "N ^", col,
                                         (ex0 - 0.7, ey1 + 0.4, n["sol_z"] + 0.02), taille=0.3))
    texte_cadre = {n: etiquettes[n] for n in etiquettes}

    # 1. Plans : vue de dessus, coupe horizontale à 1,5 m au-dessus du sol du niveau, sans plafonds.
    plafonds = {o for parties in maq.values() for k, o in parties.items() if k == "plafond"}
    with CoupeDePlan([mats[k] for k in ("interieur", "brique", "marches", "marches_b")]):
        for n in maison.niveaux():
            visibles = [o for o in par_niveau.get(n["id"], []) if o not in plafonds] + texte_cadre[n["id"]]
            if n["id"] > 0:
                # escalier vu par la trémie : sols et marches du dessous seulement (le dessus des murs du dessous
                # est confondu avec le pied des murs du niveau, en conflit dans une coupe de plan)
                visibles += [o for nom, parties in maq.items() for k, o in parties.items()
                             if o["niveau"] == n["id"] - 1 and k in ("sol", "marches")]
            apercu.cadrer(cam_dessus, par_niveau[n["id"]] + texte_cadre[n["id"]], coupe_z=n["sol_z"] + 1.5)
            nom = "plan_rdc.png" if n["id"] == 0 else "plan_etage.png"
            apercu.rendre(scene, cam_dessus, os.path.join(APERCUS, nom), visibles + [soleil_haut])

    # 2. Maison entière, extérieur isométrique, sur un sable de comparaison.
    apercu.cadrer(cam_iso, tous)
    apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "maison.png"), tous + [terrain, humain_dehors, soleil_iso])

    # 3. Coupes : vue intérieure, étages au-dessus et murs sud / est masqués (comme l'application).
    rdc = [o for o in par_niveau[0] if o not in masquables]
    apercu.cadrer(cam_iso, par_niveau[0])
    apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "coupe_rdc.png"), rdc + [humain, soleil_iso])
    etage = [o for o in par_niveau[1] if o not in masquables] + par_niveau[0]
    apercu.cadrer(cam_iso, par_niveau[1] + par_niveau[0])
    apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "coupe_etage.png"), etage + [soleil_iso])

    # 4. Pièce test : murs masquables cachés, repères (points de passage verts, lumière jaune, cible de caméra
    #    rouge), zone de clic translucide, objet animé ; AO multipliée dans la couleur pour l'aperçu seulement.
    ao_dans_couleur([test["statique"], *test["masquables"].values(), test["anim"]])
    reperes = []
    couleurs = {"wp": "#2E9E5B", "lumiere": "#F2C230", "camera": "#D0364B"}
    for v in test["vides"]:
        role = v.name.split("__")[1].split("_")[0]
        me = bpy.data.meshes.new(f"APERCU_repere_{v.name}")
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=0.09)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(f"APERCU_repere_{v.name}", me)
        o.location = v.matrix_world.translation
        me.materials.append(materiau_apercu(f"APERCU_{role}", couleurs[role], emission=2.0))
        col.objects.link(o)
        reperes.append(o)
    zone = test["zone"]
    zone.data.materials.append(materiau_apercu("APERCU_zone_clic", "#3A7BD5", alpha=0.3))
    zone.hide_render = False
    objets_test = [test["statique"], test["anim"], zone] + reperes
    apercu.cadrer(cam_iso, [test["statique"], *test["masquables"].values()])
    apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "piece_test.png"), objets_test + [soleil_iso])
    zone.hide_render = True
    zone.data.materials.pop()


# ====================================================================== principal

def main():
    print(f"[a00] Blender {bpy.app.version_string} · maison.json version {maison.version()}")
    outils.nouvelle_scene()
    for c in (COL_MAQUETTE, COL_TEST, COL_APERCU, "OUTILS_A00"):
        outils.vider_collection(c)

    e = maison.escalier()
    print(f"ESCALIER {e['contremarches']} contremarches de {e['hauteur_marche'] * 100:.2f} cm · {e['girons']} girons "
          f"de {e['giron'] * 100:.1f} cm · 2h + g = {e['blondel']:.3f} m (confort {e['blondel_min']:.2f} … "
          f"{e['blondel_max']:.2f}) · volée {e['longueur_volee']:.3f} m de X = {e['depart_x']:g} à "
          f"{e['x_arrivee']:.3f} · reste à l'arrivée {e['reste_arrivee']:.3f} m · échappée au bord de la trémie "
          f"{e['echappee_bord_tremie']:.3f} m (min {e['echappee_min']:g} ; bord ouest de la trémie ≤ "
          f"{e['bord_tremie_max']:.3f}) · contrôles {e['controles']}")
    if not all(e["controles"].values()):
        erreur(f"escalier non conforme : {e['controles']}")

    mats = creer_materiaux()

    maq = maquette(mats)
    sig1 = signature(maq)
    maq = maquette(mats)                       # vidée puis reconstruite : doit donner exactement la même chose
    sig2 = signature(maq)
    print(f"IDEMPOTENCE maquette : 1re construction {sig1[0]} ({sig1[1]} objets, {sum(sig1[2].values())} triangles)"
          f" · 2e {sig2[0]} ({sig2[1]} objets, {sum(sig2[2].values())} triangles) -> "
          + ("identiques" if sig1 == sig2 else "DIFFÉRENTES"))
    if sig1 != sig2:
        erreur("maquette non idempotente")
    raccords(maq)
    for nom, parties in maq.items():
        outils.compter_triangles(list(parties.values()), None, f"maquette {nom}")
    outils.compter_triangles([o for p in maq.values() for o in p.values()], None, "maquette complète")

    test = piece_test(mats)
    noeuds = sorted([test["racine"].name] + [o.name for o in test["racine"].children])
    print(f"NOEUDS {PIECE_TEST} ({len(noeuds)}) : {', '.join(noeuds)}")

    apercus(maq, test, mats)
    outils.sauvegarder(BLEND)
    print("[a00] terminé")


if __name__ == "__main__":
    main()
