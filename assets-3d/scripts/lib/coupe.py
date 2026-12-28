"""Pièces en coupe (diorama « mur coupé ») : construction commune au salon, au bureau et à la chambre (A01).

Factorisé depuis scripts/a00b_test.py en A01 : le code est DÉPLACÉ tel quel (mêmes opérations, dans le même
ordre), a00b_test.py l'importe d'ici, et ses GLB et aperçus restent identiques au bit près (SHA-256 comparés en
A01). Ajouts d'A01, à la fin du module : plinthes, menuiserie et vitre d'une fenêtre, cuisson avec une taille
d'AO par objet, composition d'images côte à côte.

Toutes les dimensions viennent de maison.json (lib/maison.py) : aucune n'est écrite ici. Les seules valeurs du
module sont celles des aperçus (silhouette, étiquettes, flèche, lampes des aperçus), comme dans a00b_test.py.
"""

import hashlib
import math
import os
import struct
import zlib

import bmesh
import bpy
from mathutils import Vector

import cuisson
import export
import maison
import materiaux
import outils
import palette

EPS = 1e-4
erreur = outils.erreur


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


def structure_piece(nom, mats, col, outils_col):
    """Parties d'une pièce (dans cet ordre) : dalle (sol fini dessus), murs de fond en L percés de leurs
    ouvertures, chapeau, LED. L'appelant fusionne dalle et murs (et ce qu'il ajoute) dans __statique, puis vide
    la collection d'outils."""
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
    if "led_bas_nord" in el:                 # A12 : bande basse, dans le même nœud
        led = outils.fusionner([led, prisme_l(f"{nom}__led_bas", el["led_bas_ouest"], el["led_bas_nord"], col, mats["led"])],
                               f"{nom}__led")
    return {"dalle": dalle, "murs": murs, "chapeau": chapeau, "led": led}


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


def extras_led(led_obj, nom):
    """Extras du nœud __led (contrat v2, CONVENTIONS §5)."""
    led = maison.style()["led"]
    led_obj["led"] = True
    led_obj["led_intensite"] = maison.led_intensite(nom)
    led_obj["couleur"] = led["couleur"]
    led_obj["temperature_k"] = led["temperature_k"]
    led_obj["intensite"] = led["intensite"]


def lumieres_led(nom, col):
    """Lumières temps réel de la LED (l'application les crée) : une par mur, au milieu de la bande, dirigée vers le
    bas et l'intérieur de la pièce (inclinaison de maison.json) ; zone rectangulaire de la taille de la bande."""
    led = maison.style()["led"]
    el = maison.elements(nom)
    vides = []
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
    return vides


def cuire_et_exporter(nom, parties, racine, vides, col, a_cuire, tailles_ao, dossier_ao, chemin_brut, budget,
                      reglages_ao=None, roles_structure=("statique", "chapeau", "led"), masques=(),
                      repetitions=None, uv_existantes=(), avant_export=None):
    """UV (REPETE puis AO), AO propre à chaque objet de `a_cuire` (taille par rôle : `tailles_ao`), matériaux avec
    AO, comptes, export brut.
    - Les objets de même taille d'AO sont cuits ensemble, dans l'ordre de `a_cuire` ; tous les objets de la
      collection `col` s'occultent entre eux, sauf ceux de `masques` (vitres : jamais cuites, jamais occultantes),
      masqués au rendu le temps de la cuisson.
    - En A00b, une seule taille (1024) : un seul appel, exactement comme avant la factorisation.
    - A02 : `repetitions` (rôle -> m) : répétition des UV REPETE d'un rôle (meubles : 1,5 m ; sinon
      materiaux.REPETITION_M) ; `uv_existantes` : rôles dont la couche REPETE est déjà faite (tapis : UV propres).
    - A03 : `avant_export` (fonction sans argument, facultative) appelée après la pose des AO propres et avant les
      comptes et l'export : AO commune des petits objets (masqués, dans `masques`, pendant la cuisson des AO
      propres : la cuisson de la structure et des meubles n'est pas refaite pour eux)."""
    reglages_ao = dict(cuisson.AO_DEFAUT) if reglages_ao is None else reglages_ao
    for o in parties.values():
        o.parent = racine
    for o in vides:
        if o.parent is None:
            o.parent = racine
    for role, o in a_cuire.items():
        if role not in uv_existantes:
            cuisson.uv_repetees(o, materiaux.UV_REPETE, (repetitions or {}).get(role, materiaux.REPETITION_M))
        cuisson.uv_uniques(o, materiaux.UV_AO, tailles_ao[role])
        noms = [u.name for u in o.data.uv_layers]
        if noms != [materiaux.UV_REPETE, materiaux.UV_AO]:
            erreur(f"couches UV de {o.name} : {noms}")
        o.data.uv_layers.active = o.data.uv_layers[materiaux.UV_REPETE]
    etats = [(o, o.hide_render) for o in masques]
    for o in masques:
        o.hide_render = True
    groupes = {}
    for role, o in a_cuire.items():
        groupes.setdefault(tailles_ao[role], {})[role] = o
    ao = {}
    for taille, objets in groupes.items():
        ao.update(cuisson.ao_objets(objets, materiaux.UV_AO, nom, dossier_ao, taille, reglages_ao,
                                    collections_visibles={col.name}))
    for o, h in etats:
        o.hide_render = h
    for role, o in a_cuire.items():
        o.data.uv_layers.active = o.data.uv_layers[materiaux.UV_REPETE]
        for i, m in enumerate(list(o.data.materials)):      # jamais materials.clear() (indices des faces)
            o.data.materials[i] = materiaux.avec_ao(m, ao[role], f"__{nom}_{role}")
    if avant_export is not None:
        avant_export()
    structure = [parties[k] for k in roles_structure if k in parties]
    outils.compter_triangles(structure, budget, f"structure {nom} ({' + '.join(k for k in parties if k in roles_structure)})")
    for o in structure:
        utilises = sorted({o.data.materials[f.material_index].name for f in o.data.polygons})
        print(f"MATERIAUX {o.name} : {', '.join(utilises)}")
    objets = [racine] + list(racine.children)
    print(f"NOEUDS {nom} ({len(objets)}) : {', '.join(sorted(o.name for o in objets))}")
    export.glb(chemin_brut, objets)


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


def camera_de(cam, c, taille):
    """Caméra de l'aperçu = caméra de l'application : point visé, azimut, élévation, ortho_hauteur (16:9)."""
    vb, _ = maison.vers_camera(c["azimut_deg"], c["elevation_deg"])
    cam.rotation_euler = (math.radians(90.0 - c["elevation_deg"]), 0.0, math.radians(c["azimut_deg"]))
    cam.location = Vector(c["cible"]) + Vector(vb) * 40.0
    cam.data.ortho_scale = c["ortho_hauteur"] * taille[0] / taille[1]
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


# ====================================================================== A01 (ajouts) : finitions d'une pièce

def prisme_y(nom, profil, ya, yb, col):
    """Prisme extrudé selon Y, de ya à yb, à partir d'un profil (x, z)."""
    me = bpy.data.meshes.new(nom)
    bm = bmesh.new()
    sud = [bm.verts.new((x, ya, z)) for x, z in profil]
    nord = [bm.verts.new((x, yb, z)) for x, z in profil]
    n = len(profil)
    bm.faces.new(nord)
    bm.faces.new(list(reversed(sud)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((sud[i], sud[j], nord[j], nord[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(nom, me)
    col.objects.link(obj)
    return obj


def plinthes(nom, col, materiau):
    """Plinthes des deux murs de fond (maison.plinthes) : prismes dont seule l'arête haute côté pièce est
    chanfreinée (profil à cinq côtés) ; pas d'arête chanfreinée contre le mur ni sur le sol (pas de rainure)."""
    res = []
    for pl in maison.plinthes(nom):
        if pl["axe"] == "x":
            o = prisme_x(f"{nom}__plinthe_{pl['mur']}", pl["profil"], pl["de"], pl["a"], col)
        else:
            o = prisme_y(f"{nom}__plinthe_{pl['mur']}", pl["profil"], pl["de"], pl["a"], col)
        o.data.materials.append(materiau)
        res.append(o)
    return res


def menuiserie(nom, col, materiau, chanfrein):
    """Menuiseries des fenêtres de la pièce (maison.menuiseries) : dormant, battants et appui intérieur, en boîtes
    chanfreinées (Bevel d'un segment, 30°), à fusionner dans <pièce>__fenetre. Renvoie la liste des objets."""
    res = []
    for f in maison.menuiseries(nom):
        for i, (cle, b) in enumerate(f["boites"]):
            res.append(outils.boite(f"{nom}__fen_{f['nom']}_{i:02d}_{cle}", b[0], b[1], col, chanfrein=chanfrein,
                                    materiau=materiau))
    return res


def vitres(nom, col, materiau):
    """Vitres des fenêtres (maison.menuiseries) : un quadrilatère par battant, normal vers l'intérieur de la pièce
    (seule face vue par la caméra ; matériau sans face arrière), à fusionner dans <pièce>__vitre."""
    res = []
    for f in maison.menuiseries(nom):
        for i, quad in enumerate(f["vitres"]):
            me = bpy.data.meshes.new(f"{nom}__vit_{f['nom']}_{i:02d}")
            me.from_pydata(quad, [], [(0, 1, 2, 3)])
            me.update()
            o = bpy.data.objects.new(me.name, me)
            col.objects.link(o)
            me.materials.append(materiau)
            res.append(o)
    return res


# ====================================================================== A01 (ajouts) : images des aperçus

def lire_png_srgb(chemin):
    """Pixels (h, w, 3) d'un PNG 8 bits, valeurs encodées telles quelles, ligne 0 = HAUT de l'image."""
    img = bpy.data.images.load(chemin, check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    import numpy as np
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1, :, :3].astype(np.float64)


def ecrire_png(chemin, px):
    """PNG RGB 8 bits écrit à la main (zlib niveau 9) : aucune métadonnée, octets identiques d'une exécution à
    l'autre. `px` : (h, w, 3) dans [0, 1], ligne 0 = haut."""
    import numpy as np
    h, w, _ = px.shape
    octets = np.clip(np.round(px * 255.0), 0, 255).astype(np.uint8)
    brut = b"".join(b"\x00" + octets[y].tobytes() for y in range(h))

    def bloc(type_, donnees):
        return (struct.pack(">I", len(donnees)) + type_ + donnees
                + struct.pack(">I", zlib.crc32(type_ + donnees) & 0xFFFFFFFF))
    png = (b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + bloc(b"IDAT", zlib.compress(brut, 9)) + bloc(b"IEND", b""))
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "wb") as f:
        f.write(png)
    print(f"[apercu] {os.path.basename(os.path.dirname(chemin))}/{os.path.basename(chemin)} ({len(png)} octets)")
    return chemin


def cote_a_cote(chemin, gauche, droite, separation=8):
    """Deux images de même taille réduites de moitié (moyenne 2 × 2 en lumière linéaire) et posées côte à côte
    sur un fond blanc, séparées de `separation` px : comparaison à même caméra (1280 × 720 -> 1288 × 360)."""
    import numpy as np
    import pbr
    a, b = lire_png_srgb(gauche), lire_png_srgb(droite)
    if a.shape != b.shape:
        erreur(f"comparaison : tailles {a.shape} et {b.shape}")
    ra = pbr.reduire_2x(a, "srgb")
    rb = pbr.reduire_2x(b, "srgb")
    h, w = ra.shape[:2]
    out = np.ones((h, 2 * w + separation, 3))
    out[:, :w] = ra
    out[:, w + separation:] = rb
    return ecrire_png(chemin, out)
