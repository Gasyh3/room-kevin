"""A00b — socle v2 : trois pièces indépendantes en diorama « mur coupé » et une scène extérieure provisoire.

Produit (chemins relatifs à assets-3d/) :
  blend/a00b_test.blend                   scène de travail (non versionnée)
  blend/textures/<matériau>/*.png         textures répétables cuites (cache, non versionné, voir lib/materiaux.py)
  blend/ao_a00b/*.png                     AO cuites (non versionnées, embarquées dans les GLB)
  export/brut/salon_test.glb, bureau_test.glb, chambre_test.glb, exterieur_test.glb   exports bruts (+Y up, extras)
  apercus/a00b/plan_<pièce>.png, <pièce>.png, exterieur.png, led_jour.png, led_nuit.png

Lancement (voir reconstruire.sh et CONVENTIONS §1), depuis la racine du dépôt :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/a00b_test.py

Toutes les dimensions viennent de maison.json version 2 (lib/maison.py) : aucune n'est écrite ici. Les seules
valeurs du script sont celles des objets de test et des aperçus (zone de clic, décalage du second point de passage,
silhouette, étiquettes, lampes des aperçus).

Chaque pièce (contrat v2, CONVENTIONS §5) : <pièce>__racine, __statique (dalle + sol + deux murs de fond),
__chapeau, __led, __camera_cible, __wp_apparition, __wp_fond, __lumiere_led_nord, __lumiere_led_ouest,
__zone_clic_test. L'extérieur : exterieur__racine, __statique, __camera_cible, __entree_<pièce> ×3,
__ancre_enseigne.

Idempotent : repart d'une scène vide, vide puis reconstruit ses propres collections ; les trois pièces et
l'extérieur sont construits deux fois de suite et comparés (sommets, faces, matériaux : ligne IDEMPOTENCE).
"""

import hashlib
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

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
BLEND = os.path.join(ASSETS, "blend", "a00b_test.blend")
AO_DOSSIER = os.path.join(ASSETS, "blend", "ao_a00b")
BRUT = os.path.join(ASSETS, "export", "brut")
APERCUS = os.path.join(ASSETS, "apercus", "a00b")

SUFFIXE = "_test"                       # GLB de test : export/<pièce>_test.glb (les vrais viendront en A01…)
BUDGET_STRUCTURE = 3000
AO = dict(cuisson.AO_DEFAUT)
TAILLE_AO = 1024
TAILLE_APERCU = (1280, 720)             # 16:9, comme le cadre de l'application
EPS = 1e-4
COL_APERCU = "APERCU_A00B"
erreur = outils.erreur


def col_scene(nom):
    return "EXTERIEUR" if nom == "exterieur" else f"PIECE_{nom.upper()}"


# ====================================================================== matériaux

def creer_materiaux():
    s = maison.style()
    e = maison.donnees()["exterieur"]
    return {
        "brique": materiaux.pbr_materiau("MAT_mur_briques", textures=materiaux.textures("mur_briques")),
        "tuile": materiaux.pbr_materiau("MAT_toit_tuiles", textures=materiaux.textures("toit_tuiles")),
        "chapeau": materiaux.pbr_materiau("MAT_chapeau", couleur=s["chapeau"]["couleur"],
                                          rugosite=s["chapeau"]["rugosite"]),
        "sol": materiaux.pbr_materiau("MAT_sol_bois", couleur=s["sol"]["couleur"], rugosite=s["sol"]["rugosite"]),
        "dalle": materiaux.pbr_materiau("MAT_dalle", couleur=s["dalle"]["couleur_tranche"], rugosite=0.9),
        "led": materiaux.materiau_emissif("MAT_led", s["led"]["couleur"], s["led"]["intensite"]),
        "vitre": materiaux.pbr_materiau("MAT_vitre", couleur=e["vitre"]["couleur"], rugosite=e["vitre"]["rugosite"]),
        "porte": materiaux.pbr_materiau("MAT_porte", couleur=s["chapeau"]["couleur"], rugosite=0.7),
        "sol_provisoire": materiaux.pbr_materiau("MAT_sol_provisoire", couleur=e["sol_provisoire"]["couleur"],
                                                 rugosite=e["sol_provisoire"]["rugosite"]),
    }


# ====================================================================== géométrie (depuis maison.json)

def boite(nom, b, col, materiau=None):
    return outils.boite(nom, b[0], b[1], col, chanfrein=0, materiau=materiau)


def prisme(nom, polygone, z0, z1, col, materiau=None):
    """Prisme vertical : polygone (x, y) parcouru dans le sens trigonométrique, extrudé de z0 à z1."""
    me = bpy.data.meshes.new(nom)
    bm = bmesh.new()
    bas = [bm.verts.new((x, y, z0)) for x, y in polygone]
    haut = [bm.verts.new((x, y, z1)) for x, y in polygone]
    bm.faces.new(haut)
    bm.faces.new(list(reversed(bas)))
    n = len(polygone)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bas[i], bas[j], haut[j], haut[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(nom, me)
    col.objects.link(o)
    if materiau is not None:
        me.materials.append(materiau)
    return o


def prisme_l(nom, b_ouest, b_nord, col, materiau):
    """Prisme en L des deux murs de fond (ou de leur chapeau, ou des bandes LED) : une seule pièce de maillage, donc
    l'angle nord-ouest est fermé, sans arête intérieure ni rainure de chanfrein dans l'angle. Les deux boîtes de
    maison.elements partagent leur bord ouest et se touchent en y = bord sud du mur nord."""
    (wx0, wy0, z0), (wx1, _, z1) = b_ouest
    (nx0, ny0, _), (nx1, ny1, _) = b_nord
    poly = [(wx0, wy0), (wx1, wy0), (wx1, ny0), (nx1, ny0), (nx1, ny1), (nx0, ny1)]
    return prisme(nom, poly, z0, z1, col, materiau)


def difference(obj, b, nom, outils_col):
    coupe = boite(f"OUTIL_{nom}", b, outils_col)
    coupe.hide_render = True
    mod = obj.modifiers.new(nom, "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = coupe
    outils.appliquer_modificateurs([obj])
    nettoyer_emplacements(obj)


def nettoyer_emplacements(obj):
    """Retire les emplacements de matériau vides (le booléen en ajoute un pour l'outil de découpe, sans matériau)
    et renumérote les faces ; les faces d'un emplacement vide prennent le premier matériau."""
    me = obj.data
    anciens = list(me.materials)
    gardes = [m for m in anciens if m is not None]
    if len(gardes) == len(anciens):
        return
    nouvel = {i: (gardes.index(m) if m is not None else 0) for i, m in enumerate(anciens)}
    indices = [nouvel.get(f.material_index, 0) for f in me.polygons]
    while len(me.materials):
        me.materials.pop()
    for m in gardes:
        me.materials.append(m)
    for f, i in zip(me.polygons, indices):
        f.material_index = i


def chanfreiner(obj, largeur, sauf_z=()):
    """Arêtes légèrement arrondies : Bevel d'un segment sur les arêtes marquées (poids de chanfrein 1). Ne sont PAS
    chanfreinées les arêtes dont les deux sommets sont à une altitude de `sauf_z` (arêtes posées sur ou sous un
    autre élément : pied des murs sur le sol, haut des murs sous le chapeau ; un chanfrein y creuserait une
    rainure)."""
    if largeur <= 0:
        return
    me = obj.data
    attr = me.attributes.get("bevel_weight_edge") or me.attributes.new("bevel_weight_edge", "FLOAT", "EDGE")
    for ed in me.edges:
        zs = [me.vertices[i].co.z for i in ed.vertices]
        posee = any(all(abs(z - s) < EPS for z in zs) for s in sauf_z)
        attr.data[ed.index].value = 0.0 if posee else 1.0
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = largeur
    mod.segments = 1
    mod.limit_method = "WEIGHT"
    mod.use_clamp_overlap = True
    mod.harden_normals = False
    outils.lisser(obj)
    outils.appliquer_modificateurs([obj])
    me = obj.data                          # l'application des modificateurs remplace le maillage
    if me.attributes.get("bevel_weight_edge") is not None:
        me.attributes.remove(me.attributes["bevel_weight_edge"])


def materiaux_dalle(obj, mats, z_sol):
    """Dalle : bois sur le dessus (sol fini), tranche sombre ailleurs (bords coupés, chanfreins, dessous)."""
    me = obj.data
    for m in list(me.materials):
        me.materials.pop()
    me.materials.append(mats["dalle"])
    me.materials.append(mats["sol"])
    for f in me.polygons:
        f.material_index = 1 if (f.normal.z > 0.99 and abs(f.center.z - z_sol) < EPS) else 0


def construire_piece(nom, mats):
    """Parties d'une pièce : statique (dalle + sol + murs de fond percés de leurs ouvertures), chapeau, LED."""
    col = outils.collection(col_scene(nom))
    outils_col = outils.collection("OUTILS_A00B")
    p = maison.piece(nom)
    s = maison.style()
    el = maison.elements(nom)
    dalle = boite(f"{nom}__dalle", el["dalle"], col)
    chanfreiner(dalle, s["dalle"]["chanfrein"], sauf_z=(el["dalle"][0][2],))
    materiaux_dalle(dalle, mats, p["sol_z"])
    murs = prisme_l(f"{nom}__murs", el["mur_ouest"], el["mur_nord"], col, mats["brique"])
    for o in maison.ouvertures(nom):
        difference(murs, o["decoupe"], f"{nom}_{o['nom']}", outils_col)
    chanfreiner(murs, s["mur"]["chanfrein"], sauf_z=(p["sol_z"], p["dessous_chapeau_z"]))
    chapeau = prisme_l(f"{nom}__chapeau", el["chapeau_ouest"], el["chapeau_nord"], col, mats["chapeau"])
    chanfreiner(chapeau, s["chapeau"]["chanfrein"], sauf_z=(p["dessous_chapeau_z"],))
    led = prisme_l(f"{nom}__led", el["led_ouest"], el["led_nord"], col, mats["led"])
    statique = outils.fusionner([dalle, murs], f"{nom}__statique")
    outils.vider_collection("OUTILS_A00B")
    return {"statique": statique, "chapeau": chapeau, "led": led}


def toit(nom, e, col, mats):
    """Toit à deux pans (prisme selon X, chanfrein léger) et volume des pignons en briques sous les pans."""
    t = e["toit"]
    (x0, x1) = e["emprise"]["x"]
    tg = math.tan(math.radians(t["pente_deg"]))
    W = t["demi_portee"] + t["debord_egout"]
    ep = t["epaisseur"] / math.cos(math.radians(t["pente_deg"]))
    cy = t["centre_y"]
    profil = [(cy + W, t["egout_z"]), (cy + W, t["egout_z"] + ep), (cy, t["faitage_z"] + ep),
              (cy - W, t["egout_z"] + ep), (cy - W, t["egout_z"]), (cy, t["faitage_z"])]
    pans = prisme_x(f"{nom}__pans", profil, t["x"][0], t["x"][1], col)
    pans.data.materials.append(mats["tuile"])
    if t["chanfrein"] > 0:
        mod = pans.modifiers.new("Bevel", "BEVEL")
        mod.width = t["chanfrein"]
        mod.segments = 1
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(30)
        mod.use_clamp_overlap = True
        outils.lisser(pans)
        outils.appliquer_modificateurs([pans])
    pignons = prisme_x(f"{nom}__pignons", [(cy - t["demi_portee"], t["appui_z"]), (cy + t["demi_portee"], t["appui_z"]),
                                            (cy, t["faitage_z"])], x0, x1, col)
    pignons.data.materials.append(mats["brique"])
    return [pans, pignons]


def prisme_x(nom, profil, xa, xb, col):
    """Prisme extrudé selon X, de xa à xb, à partir d'un profil (y, z) (C04, C09, A00)."""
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


def construire_exterieur(mats):
    """Volume provisoire de la maison (murs en briques, pignons, toit violet, vitres et porte en saillie) posé sur
    un sol plat provisoire, fusionnés dans exterieur__statique."""
    col = outils.collection(col_scene("exterieur"))
    e = maison.exterieur()
    murs = boite("exterieur__murs", e["murs"], col, mats["brique"])
    chanfreiner(murs, e["mur_chanfrein"], sauf_z=(e["murs"][0][2], e["murs"][1][2]))
    parties = [murs] + toit("exterieur", e, col, mats)
    for o in e["ouvertures"]:
        parties.append(boite(f"exterieur__{o['nom']}", o["boite"], col,
                             mats["porte" if o["type"] == "porte" else "vitre"]))
    parties.append(boite("exterieur__sol", e["sol"], col, mats["sol_provisoire"]))
    return {"statique": outils.fusionner(parties, "exterieur__statique")}


def construire_tout(mats):
    for nom in maison.pieces() + ["exterieur"]:
        outils.vider_collection(col_scene(nom))
    res = {nom: construire_piece(nom, mats) for nom in maison.pieces()}
    res["exterieur"] = construire_exterieur(mats)
    return res


def signature(res):
    """Empreinte : noms, sommets en coordonnées monde arrondis au 0,1 mm, faces (indices et matériau de chaque
    face) et matériaux de chaque objet. Deux constructions identiques -> même empreinte."""
    objets = sorted((o for parties in res.values() for o in parties.values()), key=lambda o: o.name)
    h = hashlib.sha256()
    for o in objets:
        h.update(o.name.encode())
        m = o.matrix_world
        for v in o.data.vertices:
            h.update(("%.4f,%.4f,%.4f;" % tuple(m @ v.co)).encode())
        for f in o.data.polygons:
            h.update(("%s/%d;" % (",".join(map(str, f.vertices)), f.material_index)).encode())
        h.update("|".join(s.material.name if s.material else "-" for s in o.material_slots).encode())
    tri = {k: outils.triangles(list(v.values())) for k, v in res.items()}
    return h.hexdigest()[:16], len(objets), tri


# ====================================================================== contrat (empties, AO, export)

def extras_camera(c):
    _, g = maison.vers_camera(c["azimut_deg"], c["elevation_deg"])
    return {"azimut_deg": c["azimut_deg"], "elevation_deg": c["elevation_deg"], "ortho_hauteur": c["ortho_hauteur"],
            "vers_camera": [round(v, 5) for v in g]}


def rotation_lumiere(direction):
    """Rotation (degrés, XYZ) d'un empty dont le +Z local glTF (= −Y local Blender) suit `direction` (Blender)."""
    q = (-Vector(direction)).to_track_quat("Y", "Z")
    return tuple(math.degrees(a) for a in q.to_euler("XYZ"))


def cuire_et_exporter(nom, parties, racine, vides, col, a_cuire):
    """UV (REPETE puis AO), AO propre à chaque objet de `a_cuire`, matériaux avec AO, comptes, export brut."""
    for o in parties.values():
        o.parent = racine
    for o in vides:
        if o.parent is None:
            o.parent = racine
    for o in a_cuire.values():
        cuisson.uv_repetees(o, materiaux.UV_REPETE, materiaux.REPETITION_M)
        cuisson.uv_uniques(o, materiaux.UV_AO, TAILLE_AO)
        noms = [u.name for u in o.data.uv_layers]
        if noms != [materiaux.UV_REPETE, materiaux.UV_AO]:
            erreur(f"couches UV de {o.name} : {noms}")
        o.data.uv_layers.active = o.data.uv_layers[materiaux.UV_REPETE]
    ao = cuisson.ao_objets(a_cuire, materiaux.UV_AO, nom, AO_DOSSIER, TAILLE_AO, AO, collections_visibles={col.name})
    for role, o in a_cuire.items():
        o.data.uv_layers.active = o.data.uv_layers[materiaux.UV_REPETE]
        for i, m in enumerate(list(o.data.materials)):      # jamais materials.clear() (indices des faces)
            o.data.materials[i] = materiaux.avec_ao(m, ao[role], f"__{nom}_{role}")
    structure = [parties[k] for k in ("statique", "chapeau", "led") if k in parties]
    outils.compter_triangles(structure, BUDGET_STRUCTURE, f"structure {nom} ({' + '.join(k for k in parties)})")
    for o in structure:
        utilises = sorted({o.data.materials[f.material_index].name for f in o.data.polygons})
        print(f"MATERIAUX {o.name} : {', '.join(utilises)}")
    objets = [racine] + list(racine.children)
    print(f"NOEUDS {nom} ({len(objets)}) : {', '.join(sorted(o.name for o in objets))}")
    export.glb(os.path.join(BRUT, f"{nom}{SUFFIXE}.glb"), objets)


def finaliser_piece(nom, parties):
    col = bpy.data.collections[col_scene(nom)]
    p = maison.piece(nom)
    s = maison.style()
    el = maison.elements(nom)
    c = maison.camera_piece(nom)
    print(f"CAMERA {nom} : cible {tuple(round(v, 3) for v in c['cible'])} · azimut {c['azimut_deg']:g}° · élévation "
          f"{c['elevation_deg']:g}° · occupé {c['occupe_l']:.3f} × {c['occupe_h']:.3f} m (largeur × hauteur, "
          f"symétrique autour de la cible) · limite {c['limite']} · ortho_hauteur {c['ortho_hauteur']} m")
    racine = outils.empty(f"{nom}__racine", col, proprietes={
        "piece": nom, "scene": nom, "maison_version": maison.version(), "type": "test",
        "emprise": {"x": list(p["x"]), "y": list(p["y"])}}, affichage="ARROWS", taille=0.5)
    led = s["led"]
    parties["led"]["led"] = True
    parties["led"]["led_intensite"] = maison.led_intensite(nom)
    parties["led"]["couleur"] = led["couleur"]
    parties["led"]["temperature_k"] = led["temperature_k"]
    parties["led"]["intensite"] = led["intensite"]
    (x0, x1), (y0, y1) = p["x"], p["y"]
    cx, cy = p["centre"]
    vides = [outils.empty(f"{nom}__camera_cible", col, c["cible"], proprietes=extras_camera(c))]
    # Points de passage : apparition au centre utile ; un second au fond (1 m des murs), voisins l'un de l'autre.
    vides += [
        outils.empty(f"{nom}__wp_apparition", col, (cx, cy, p["sol_z"]), proprietes={
            "wp": "apparition", "voisins": ["fond"]}, affichage="SINGLE_ARROW"),
        outils.empty(f"{nom}__wp_fond", col, (x0 + 1.0, y1 - 1.0, p["sol_z"]), proprietes={
            "wp": "fond", "voisins": ["apparition"]}, affichage="SINGLE_ARROW"),
    ]
    # Lumières temps réel de la LED (l'application les crée) : une par mur, au milieu de la bande, dirigée vers le
    # bas et l'intérieur de la pièce (60° sous l'horizontale) ; zone rectangulaire de la taille de la bande.
    for cote, (mi, ma), interieur in (("nord", el["led_nord"], (0.0, -1.0)), ("ouest", el["led_ouest"], (1.0, 0.0))):
        a = math.radians(led["lumiere"]["inclinaison_deg"])
        d = (interieur[0] * math.cos(a), interieur[1] * math.cos(a), -math.sin(a))
        longueur = max(ma[0] - mi[0], ma[1] - mi[1])
        vides.append(outils.empty(f"{nom}__lumiere_led_{cote}", col,
                                  tuple((mi[i] + ma[i]) / 2 for i in range(3)), rotation_deg=rotation_lumiere(d),
                                  proprietes={"type": led["lumiere"]["type"], "couleur": led["couleur"],
                                              "puissance": led["lumiere"]["puissance"],
                                              "unite": led["lumiere"]["unite"], "largeur_m": round(longueur, 3),
                                              "hauteur_m": led["hauteur"], "portee_m": led["lumiere"]["portee_m"], "ombres": False,
                                              "led": True, "led_intensite": maison.led_intensite(nom),
                                              "temperature_k": led["temperature_k"]},
                                  affichage="SINGLE_ARROW"))
    # Zone de clic de test : boîte simple (12 triangles) au fond de la pièce, sans matériau, jamais rendue.
    zone = outils.boite(f"{nom}__zone_clic_test", (x0 + 0.4, y1 - 1.6, p["sol_z"]), (x0 + 1.6, y1 - 0.4, 1.0), col,
                        chanfrein=0)
    zone["cliquable"] = True
    zone["cible"] = "test"
    zone.hide_render = True
    vides.append(zone)
    cuire_et_exporter(nom, parties, racine, vides, col, {"statique": parties["statique"],
                                                        "chapeau": parties["chapeau"]})
    return {"racine": racine, "vides": vides, "zone": zone, "camera": c}


def finaliser_exterieur(parties):
    nom = "exterieur"
    col = bpy.data.collections[col_scene(nom)]
    e = maison.exterieur()
    c = e["camera"]
    print(f"CAMERA {nom} : cible {tuple(round(v, 3) for v in c['cible'])} · azimut {c['azimut_deg']:g}° · élévation "
          f"{c['elevation_deg']:g}° · occupé {c['occupe_l']:.3f} × {c['occupe_h']:.3f} m · limite {c['limite']} · "
          f"ortho_hauteur {c['ortho_hauteur']} m")
    racine = outils.empty(f"{nom}__racine", col, proprietes={
        "piece": nom, "scene": nom, "maison_version": maison.version(), "type": "test",
        "emprise": {"x": list(e["emprise"]["x"]), "y": list(e["emprise"]["y"])}}, affichage="ARROWS", taille=0.5)
    vides = [outils.empty(f"{nom}__camera_cible", col, c["cible"], proprietes=extras_camera(c))]
    for o in e["ouvertures"]:
        if "piece" not in o:
            continue
        v = o["vue"]
        print(f"ENTREE {o['piece']} : {o['nom']} · façade {o['facade']} · position (Blender) "
              f"{tuple(round(x, 3) for x in o['milieu'])} · ortho_hauteur {v['ortho_hauteur']} m (limite {v['limite']})")
        vides.append(outils.empty(f"{nom}__entree_{o['piece']}", col, o["milieu"], proprietes={
            "piece": o["piece"], "ouverture": o["nom"], "azimut_deg": v["azimut_deg"],
            "elevation_deg": v["elevation_deg"], "ortho_hauteur": v["ortho_hauteur"]},
            affichage="SPHERE", taille=0.2))
    vides.append(outils.empty(f"{nom}__ancre_enseigne", col, e["enseigne_position"], proprietes={
        "ancre": "enseigne", "texte": "KEVIN HOUSE"}, affichage="SINGLE_ARROW"))
    cuire_et_exporter(nom, parties, racine, vides, col, {"statique": parties["statique"]})
    return {"racine": racine, "vides": vides, "camera": c}


# ====================================================================== aperçus

def materiau_apercu(nom, couleur, alpha=1.0, emission=0.0):
    m = bpy.data.materials.get(nom) or materiaux.pbr_materiau(nom, couleur=couleur, rugosite=0.6)
    m.use_backface_culling = False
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


def texte(nom, corps, col, position, taille=0.3, rotation_z=0.0, couleur="#2B2B2B"):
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


def silhouette(nom, col, position, hauteur=1.75):
    """Silhouette humaine provisoire (cylindre + sphère) de 1,75 m, pour juger l'échelle. Jamais exportée."""
    m = materiau_apercu("APERCU_silhouette", palette.SILHOUETTE)
    rayon_tete = 0.125
    corps_h = hauteur - 2 * rayon_tete
    me = bpy.data.meshes.new(nom)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.2, radius2=0.17, depth=corps_h)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, corps_h / 2))
    tete = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=rayon_tete)
    bmesh.ops.translate(bm, verts=tete["verts"], vec=(0, 0, hauteur - rayon_tete))
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(nom, me)
    o.location = position
    me.materials.append(m)
    col.objects.link(o)
    return o


def fleche_camera(nom, col, position, azimut_deg, taille=0.6):
    """Flèche posée au sol, pointée dans la direction de visée de la caméra (vers le nord-ouest pour 45°)."""
    me = bpy.data.meshes.new(nom)
    s = taille
    pts = [(0, 0.5 * s), (-0.35 * s, 0), (-0.12 * s, 0), (-0.12 * s, -0.6 * s), (0.12 * s, -0.6 * s),
           (0.12 * s, 0), (0.35 * s, 0)]
    me.from_pydata([(x, y, 0) for x, y in pts], [], [list(range(len(pts)))])
    o = bpy.data.objects.new(nom, me)
    o.location = position
    o.rotation_euler = (0, 0, math.radians(azimut_deg))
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


def camera_de(cam, c):
    """Caméra de l'aperçu = caméra de l'application : point visé, azimut, élévation, ortho_hauteur (16:9)."""
    vb, _ = maison.vers_camera(c["azimut_deg"], c["elevation_deg"])
    cam.rotation_euler = (math.radians(90.0 - c["elevation_deg"]), 0.0, math.radians(c["azimut_deg"]))
    cam.location = Vector(c["cible"]) + Vector(vb) * 40.0
    cam.data.ortho_scale = c["ortho_hauteur"] * TAILLE_APERCU[0] / TAILLE_APERCU[1]
    cam.data.sensor_fit = "AUTO"
    cam.data.clip_start = 0.1
    cam.data.clip_end = 100.0


def lampes_led(fin, col, puissance_w_m=40.0, ecart=0.04):
    """Lampes rectangulaires Blender aux empties __lumiere_led_* (aperçu de ce que l'application créera),
    avancées de `ecart` dans leur direction : posées au centre de la bande (volume fermé), elles s'y occulteraient."""
    lampes = []
    for v in fin["vides"]:
        if "__lumiere_led_" not in v.name:
            continue
        ld = bpy.data.lights.new(f"APERCU_{v.name}", "AREA")
        ld.shape = "RECTANGLE"
        ld.size = v["largeur_m"]
        ld.size_y = 0.05
        ld.color = palette.hex_vers_lineaire(v["couleur"])[:3]
        ld.energy = puissance_w_m * v["largeur_m"]
        lo = bpy.data.objects.new(f"APERCU_{v.name}", ld)
        bpy.context.view_layer.update()
        d = v.matrix_world.to_quaternion() @ Vector((0, -1, 0))   # +Z local glTF = −Y local Blender
        lo.rotation_euler = (-d).to_track_quat("Z", "Y").to_euler()  # une lampe de zone éclaire selon son −Z
        lo.location = v.matrix_world.translation + d.normalized() * ecart
        col.objects.link(lo)
        lampes.append(lo)
    return lampes


class LedAmbiance:
    """Le temps d'un rendu : force émissive de la LED et puissance des lampes multipliées par `facteur`
    (comme le fera l'application avec led_intensite), puis valeurs d'origine rétablies."""

    def __init__(self, mat, lampes, facteur):
        self.bsdf = mat.node_tree.nodes["BSDF"]
        self.lampes, self.facteur = lampes, facteur

    def __enter__(self):
        self.force = self.bsdf.inputs["Emission Strength"].default_value
        self.energies = [lo.data.energy for lo in self.lampes]
        self.bsdf.inputs["Emission Strength"].default_value = self.force * self.facteur
        for lo, en in zip(self.lampes, self.energies):
            lo.data.energy = en * self.facteur
        return self

    def __exit__(self, *exc):
        self.bsdf.inputs["Emission Strength"].default_value = self.force
        for lo, en in zip(self.lampes, self.energies):
            lo.data.energy = en


def apercus(res, fins, mats):
    scene = bpy.context.scene
    outils.vider_collection(COL_APERCU)
    col = outils.collection(COL_APERCU)
    apercu.regler_rendu(scene, taille=TAILLE_APERCU)
    apercu.monde(scene)
    soleil_iso = apercu.soleil("APERCU_soleil_iso", col)
    soleil_haut = apercu.soleil("APERCU_soleil_haut", col, energie=3.5, rotation_deg=(0.0, 0.0, 0.0))
    cam_iso = apercu.camera("APERCU_camera_iso", col)
    cam_dessus = apercu.camera("APERCU_camera_dessus", col, apercu.ROTATION_DESSUS)
    for nom, parties in res.items():
        a_ao = [parties["statique"]] + ([parties["chapeau"]] if "chapeau" in parties else [])
        ao_dans_couleur(a_ao)

    for nom in maison.pieces():
        p = maison.piece(nom)
        parties = list(res[nom].values())
        (x0, x1), (y0, y1) = p["x"], p["y"]
        cx, cy = p["centre"]
        humain = silhouette(f"APERCU_silhouette_{nom}", col, (cx + 0.6, cy - 0.6, p["sol_z"]))
        # Plan : vue de dessus, sans coupe (rien au-dessus des murs) ; étiquettes, caméra, nord.
        textes = [texte(f"APERCU_txt_{nom}", f"{nom.upper()}\n{p['largeur']:g} x {p['profondeur']:g} m", col,
                        (cx, cy + 1.0, 0.02), taille=0.4)]
        for o in maison.ouvertures(nom):
            if o["mur"] == "ouest":
                pos, rot = (x0 - 0.75, o["centre"], 0.02), 90.0
            else:
                pos, rot = (o["centre"], y1 + 0.75, 0.02), 0.0
            textes.append(texte(f"APERCU_txt_{o['nom']}", o["nom"].replace("_", " "), col, pos, taille=0.2,
                                rotation_z=rot, couleur="#1F4E8C"))
        az = maison.donnees()["camera_interieure"]["azimut_deg"]
        textes.append(fleche_camera(f"APERCU_fleche_{nom}", col, (x1 + 0.6, y0 - 0.6, 0.02), az))
        textes.append(texte(f"APERCU_txt_camera_{nom}", "camera", col, (x1 + 0.6, y0 - 1.15, 0.02), taille=0.22,
                            couleur="#D0364B"))
        textes.append(texte(f"APERCU_txt_nord_{nom}", "N ^", col, (x0 - 0.7, y1 + 0.75, 0.02), taille=0.3))
        apercu.cadrer(cam_dessus, parties + textes, taille=TAILLE_APERCU)
        apercu.rendre(scene, cam_dessus, os.path.join(APERCUS, f"plan_{nom}.png"),
                      parties + textes + [humain, soleil_haut])
        # Vue de la pièce par sa caméra (cadre 16:9 de l'application).
        camera_de(cam_iso, fins[nom]["camera"])
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, f"{nom}.png"), parties + [humain, soleil_iso])
        if nom == "salon":
            humain_salon = humain

    # Extérieur : vue d'ensemble par exterieur__camera_cible, silhouette devant la porte.
    e = maison.exterieur()
    porte = next(o for o in e["ouvertures"] if o["type"] == "porte")
    humain_dehors = silhouette("APERCU_silhouette_exterieur", col, (porte["centre"] + 0.9, porte["milieu"][1] - 1.2,
                                                                     0.0))
    camera_de(cam_iso, fins["exterieur"]["camera"])
    apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "exterieur.png"),
                  list(res["exterieur"].values()) + [humain_dehors, soleil_iso])

    # LED par ambiance (salon) : force émissive et puissance des lampes × facteur led_intensite de l'ambiance.
    lampes = lampes_led(fins["salon"], col)
    facteurs = maison.led_intensite("salon")
    camera_de(cam_iso, fins["salon"]["camera"])
    # Jour : éclairage des aperçus (ciel, soleil du sud-est) + LED au facteur « jour ».
    with LedAmbiance(mats["led"], lampes, facteurs["jour"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "led_jour.png"),
                      list(res["salon"].values()) + [humain_salon, soleil_iso] + lampes)
    # Nuit : salon avec seulement la LED (matériau émissif + lampes de zone aux empties __lumiere_led_*).
    apercu.monde(scene, ciel="#0B0F1C", ambiance="#0B0F1C", force=0.02)
    with LedAmbiance(mats["led"], lampes, facteurs["nuit"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "led_nuit.png"),
                      list(res["salon"].values()) + [humain_salon] + lampes)
    apercu.monde(scene)


# ====================================================================== principal

def main():
    print(f"[a00b] Blender {bpy.app.version_string} · maison.json version {maison.version()}")
    if maison.version() != 2:
        erreur(f"maison.json version {maison.version()} (2 attendue)")
    outils.nouvelle_scene()
    for c in [col_scene(n) for n in maison.pieces() + ["exterieur"]] + [COL_APERCU, "OUTILS_A00B"]:
        outils.vider_collection(c)
    tout_ok = True
    for nom in maison.pieces():
        lignes, ok = maison.controler(nom)
        for ligne in lignes:
            print(f"CONTROLE {nom} : {ligne}")
        tout_ok &= ok
    if not tout_ok:
        erreur("contrôles géométriques des pièces")

    mats = creer_materiaux()
    res = construire_tout(mats)
    sig1 = signature(res)
    res = construire_tout(mats)                  # vidée puis reconstruite : doit donner exactement la même chose
    sig2 = signature(res)
    print(f"IDEMPOTENCE : 1re construction {sig1[0]} ({sig1[1]} objets, {sum(sig1[2].values())} triangles)"
          f" · 2e {sig2[0]} ({sig2[1]} objets, {sum(sig2[2].values())} triangles) -> "
          + ("identiques" if sig1 == sig2 else "DIFFÉRENTES"))
    if sig1 != sig2:
        erreur("construction non idempotente")
    for nom, n in sig2[2].items():
        print(f"TRIANGLES {nom} (statique + chapeau + led) : {n}")

    fins = {nom: finaliser_piece(nom, res[nom]) for nom in maison.pieces()}
    fins["exterieur"] = finaliser_exterieur(res["exterieur"])
    apercus(res, fins, mats)
    outils.sauvegarder(BLEND)
    print("[a00b] terminé")


if __name__ == "__main__":
    main()
