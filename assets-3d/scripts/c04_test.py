"""C04 — test de faisabilité : matériaux BlendKit cuits (variante A) ou aplats (variante B), occlusion ambiante
cuite, contour « encre » par coque inversée.

Produit (chemins relatifs à assets-3d/) :
  blend/c04_test.blend                       scène de travail (non versionnée)
  blend/cuisson_c04/*.png                    textures cuites (non versionnées, embarquées dans les GLB)
  export/brut/c04_A.glb, export/brut/c04_B.glb
  apercus/c04/blender_A.png, apercus/c04/blender_B.png   rendus Eevee de contrôle

Lancement, depuis la racine du dépôt (Blender Windows appelé depuis WSL, voir c04.sh) :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/c04_test.py

Idempotent : le script repart toujours d'une scène vide et reconstruit tout (collections C04_A, C04_B,
APERCU_C04). Cuisson Cycles sur CPU, graine 0 : résultat reproductible.

Géométrie (1 unité = 1 m, Z vers le haut) :
  - sol 3 × 3 m, dessus à z = 0, épaisseur 0,1 m ;
  - pan de mur 2 m (X) × 0,15 m (Y) × 2,5 m (Z), en planches à clin (8 planches de 31,25 cm, ressaut 2 cm) :
    les planches se lisent par la géométrie, donc aussi en aplats (variante B) ;
  - toit à deux pans, pente 35°, faîtage selon X, longueur 2,2 m (2 m + débord de 0,1 m à chaque pignon),
    débord de 0,525 m devant chaque face du mur, pans de 6 cm ;
  - chanfreins : Bevel 0,02 m, 1 segment, limite par angle (30°).

Cuisson :
  - UV « CUISSON » : dépliage unique (Smart UV Project), seule carte UV exportée (TEXCOORD_0) ;
  - UV « MONDE » : projection plane par face, en mètres, sans étirement ; sert seulement à lire les textures
    BlendKit répétées pendant la cuisson de la couleur (supprimée ensuite) ;
  - A : couleur de base cuite (bake EMIT) en 1024 px pour le mur et le toit ; le sol reste en aplat SOL_SABLE ;
  - A et B : occlusion ambiante cuite (bake AO) en 1024 px par objet, texture À PART (occlusionTexture glTF,
    même UV que la couleur) ; les deux variantes partagent la même cuisson d'AO (même géométrie, mêmes UV).
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "lib"))

import outils  # noqa: E402
import palette  # noqa: E402

ASSETS = os.path.dirname(ICI)
BLEND = os.path.join(ASSETS, "blend", "c04_test.blend")
CUISSON = os.path.join(ASSETS, "blend", "cuisson_c04")
BRUT = os.path.join(ASSETS, "export", "brut")
APERCUS = os.path.join(ASSETS, "apercus", "c04")
SOURCES = os.path.join(ASSETS, "sources")

# ------------------------------------------------------------------ réglages
SOL = {"cote": 3.0, "epaisseur": 0.1}
MUR = {"longueur": 2.0, "epaisseur": 0.15, "hauteur": 2.5, "planches": 8, "ressaut": 0.02}
TOIT = {"pente_deg": 35.0, "demi_portee": 0.6, "epaisseur": 0.06, "debord_pignon": 0.1}
BEVEL = 0.02

TAILLE_TEXTURE = 1024
MARGE_UV = 0.01                 # Smart UV Project, méthode « Scaled »
MARGE_CUISSON_PX = 8
AO = {"distance": 1.0, "echantillons": 128, "plancher": 0.4, "flou": 2}
ECHANTILLONS_COULEUR = 16

# Coque inversée (contour encre) : épaisseur négative = la coque part vers l'extérieur
CONTOUR = {"epaisseur": -0.025, "offset": -1.0}   # 1,5 cm au départ : ≈ 2 px dans la vue de test, trop fin

# Matériaux BlendKit : fichier, nom du matériau, taille d'une répétition de la texture (m), recoloration
BLENDKIT = {
    # Bardeau gris d'origine -> bois blanc ; une répétition = 9 rangs = 9 planches (rangs alignés sur les planches)
    "mur": {"fichier": "materiaux/mur_bardeau_bois_c04/mur_bardeau_bois_c04_1k.blend", "materiau": "Stylized Wooden Shingles", "repetition_m": 2.8125,
            "recolorer": ("#A99E8C", palette.BOIS_BLANC)},
    # Toit rouge d'origine -> violet : luminance remappée entre TOIT_VIOLET_SOMBRE et un violet clair
    "toit": {"fichier": "materiaux/toit_ardoise_rouge_c04/toit_ardoise_rouge_c04_2k.blend", "materiau": "Red stylized slate roof", "repetition_m": 1.0,
             "recolorer": (palette.TOIT_VIOLET_SOMBRE, "#9B7BC8")},
}
COULEURS_B = {"sol": palette.SOL_SABLE, "mur": palette.BOIS_BLANC, "toit": palette.TOIT_VIOLET}

ROTATION_CAMERA = (54.736, 0.0, 45.0)   # isométrique vraie, caméra côté +X / −Y
APERCU_TAILLE = (1280, 800)
TAILLE_MAX_PNG = 600 * 1000


def erreur(msg):
    print(f"ERREUR {msg}")
    raise SystemExit(1)


# ================================================================ géométrie

def prisme_x(nom, profil, longueur, col):
    """Prisme extrudé selon X à partir d'un profil (y, z) dans le sens trigonométrique vu depuis +X."""
    me = bpy.data.meshes.new(nom)
    bm = bmesh.new()
    gauche = [bm.verts.new((-longueur / 2, y, z)) for y, z in profil]
    droite = [bm.verts.new((longueur / 2, y, z)) for y, z in profil]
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


def profil_mur():
    """Planches à clin sur les deux faces : le bas de chaque planche ressort de `ressaut`."""
    h, n, d = MUR["hauteur"], MUR["planches"], MUR["ressaut"]
    ext = MUR["epaisseur"] / 2
    aff = ext - d
    zs = [h * k / n for k in range(n + 1)]
    pts = [(ext, 0.0)]
    for k in range(n):                       # face arrière (+Y), de bas en haut
        pts.append((aff, zs[k + 1]))
        if k < n - 1:
            pts.append((ext, zs[k + 1]))
    pts.append((-aff, h))                    # face avant (−Y), de haut en bas
    for k in range(n - 1, -1, -1):
        pts.append((-ext, zs[k]))
        if k > 0:
            pts.append((-aff, zs[k]))
    return pts


def profil_toit():
    t = math.tan(math.radians(TOIT["pente_deg"]))
    w = TOIT["demi_portee"]
    e = TOIT["epaisseur"] / math.cos(math.radians(TOIT["pente_deg"]))
    aff = MUR["epaisseur"] / 2 - MUR["ressaut"]
    z0 = MUR["hauteur"] - (w - aff) * t      # le dessous des pans s'appuie sur le haut du mur
    return [(w, z0), (w, z0 + e), (0.0, z0 + w * t + e), (-w, z0 + e), (-w, z0), (0.0, z0 + w * t)]


def boite(nom, dims, z_haut, col):
    dx, dy, dz = dims
    me = bpy.data.meshes.new(nom)
    bm = bmesh.new()
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res["verts"]:
        v.co = Vector((v.co.x * dx, v.co.y * dy, v.co.z * dz + z_haut - dz / 2))
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(nom, me)
    col.objects.link(obj)
    return obj


def biseauter(obj):
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = BEVEL
    mod.segments = 1
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(30)
    # Pas de harden_normals : avec des normales personnalisées, le Solidify « normales retournées » retourne
    # aussi les normales de coin de la surface d'origine (constaté en C04 : surface éclairée à l'envers).
    mod.harden_normals = False
    mod.use_clamp_overlap = True
    outils.lisser(obj)


def construire(prefixe, col):
    """Sol, mur et toit d'une variante, enfants d'un empty racine `prefixe`."""
    racine = bpy.data.objects.new(prefixe, None)
    racine.empty_display_type = "ARROWS"
    col.objects.link(racine)
    sol = boite(f"{prefixe}__sol", (SOL["cote"], SOL["cote"], SOL["epaisseur"]), 0.0, col)
    mur = prisme_x(f"{prefixe}__mur", profil_mur(), MUR["longueur"], col)
    toit = prisme_x(f"{prefixe}__toit", profil_toit(), MUR["longueur"] + 2 * TOIT["debord_pignon"], col)
    objets = {"sol": sol, "mur": mur, "toit": toit}
    for o in objets.values():
        biseauter(o)
        o.parent = racine
    outils.appliquer_modificateurs(list(objets.values()))
    return racine, objets


# ===================================================================== UV

def uv_monde(obj, repetition):
    """Projection plane par face, en mètres / `repetition` : aucune déformation (chaque face est projetée
    dans son propre plan). u suit X (ou Y pour les pignons), v monte le long de la face."""
    me = obj.data
    couche = me.uv_layers.new(name="MONDE")
    bm = bmesh.new()
    bm.from_mesh(me)
    uv = bm.loops.layers.uv[couche.name]
    ax = Vector((1, 0, 0))
    for f in bm.faces:
        n = f.normal
        if abs(n.x) > 0.7:
            eu, ev = Vector((0, math.copysign(1, n.x), 0)), Vector((0, 0, 1))
        else:
            ev = ax.cross(n).normalized()
            if ev.z < -1e-6 or (abs(ev.z) <= 1e-6 and ev.y < 0):
                ev = -ev
            eu = ax
        for lp in f.loops:
            p = lp.vert.co
            lp[uv].uv = (p.dot(eu) / repetition, p.dot(ev) / repetition)
    bm.to_mesh(me)
    bm.free()


def uv_cuisson(obj):
    me = obj.data
    couche = me.uv_layers.new(name="CUISSON")
    me.uv_layers.active = couche
    couche.active_render = True
    outils.selectionner([obj])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(15), margin_method="SCALED", island_margin=MARGE_UV,
                             area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    couche = me.uv_layers["CUISSON"]   # la référence d'avant le mode Édition n'est plus valide
    # Contrôle : toutes les UV dans [0, 1]
    co = np.empty(len(me.loops) * 2, dtype=np.float32)
    couche.data.foreach_get("uv", co)
    if co.min() < -1e-4 or co.max() > 1 + 1e-4:
        erreur(f"UV CUISSON de {obj.name} hors de [0, 1] : {co.min():.4f} … {co.max():.4f}")
    # Étirement : rapport aire UV / aire 3D de chaque face, comparé à la médiane (Smart UV Project garde
    # une échelle unique par objet)
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv[couche.name]
    rapports, aires = [], []
    for f in bm.faces:
        a3 = f.calc_area()
        if a3 < 1e-6:
            continue
        pts = [lp[uvl].uv for lp in f.loops]
        a2 = 0.5 * abs(sum(pts[i].x * pts[i - 1].y - pts[i - 1].x * pts[i].y for i in range(len(pts))))
        rapports.append(a2 / a3)
        aires.append(a3)
    bm.free()
    rapports, aires = np.array(rapports), np.array(aires)
    med = float(np.median(rapports))
    ecarts = np.abs(rapports / med - 1)
    grandes = aires >= 0.001          # faces de plus de 10 cm² : les petits chanfreins sont tolérés
    ecart_grandes = float(ecarts[grandes].max())
    ecart_moyen = float((ecarts * aires).sum() / aires.sum())
    print(f"[uv] {obj.name} : {len(rapports)} faces · densité médiane {math.sqrt(med) * TAILLE_TEXTURE:.0f} px/m"
          f" · écart d'échelle max {ecarts.max():.1%} (faces > 10 cm² : {ecart_grandes:.1%}, moyenne pondérée"
          f" {ecart_moyen:.2%})")
    if ecart_grandes > 0.05 or ecart_moyen > 0.01:
        erreur(f"UV CUISSON de {obj.name} étirées ({ecart_grandes:.1%} / {ecart_moyen:.2%})")


# =============================================================== matériaux

def ajouter_blendkit(role):
    """Ajoute (append) le matériau BlendKit depuis assets-3d/sources/ (sans l'add-on BlendKit)."""
    info = BLENDKIT[role]
    chemin = os.path.join(SOURCES, info["fichier"])
    if not os.path.exists(chemin):
        erreur(f"source absente : {chemin}")
    with bpy.data.libraries.load(chemin, link=False) as (src, dst):
        if info["materiau"] not in src.materials:
            erreur(f"{info['materiau']} absent de {info['fichier']} : {list(src.materials)}")
        dst.materials = [info["materiau"]]
    m = dst.materials[0]
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image is not None and not n.image.packed_file:
            erreur(f"image non empaquetée dans {info['fichier']} : {n.image.filepath}")
    print(f"[blendkit] {role} : {m.name} ajouté depuis sources/{info['fichier']}")
    return m


def source_couleur(m):
    """Prise qui alimente la couleur de base du Principled BSDF. Si c'est un Mix piloté par « Shader to RGB »
    (astuce Eevee du toit, non prise en charge par Cycles), on prend l'entrée A (texture de couleur)."""
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    lien = bsdf.inputs["Base Color"].links[0]
    noeud = lien.from_node
    if noeud.type == "MIX":
        def depend_shader_to_rgb(n, vus=None):
            vus = vus or set()
            if n.name in vus:
                return False
            vus.add(n.name)
            return n.type == "SHADERTORGB" or any(depend_shader_to_rgb(l.from_node, vus)
                                                  for i in n.inputs for l in i.links)
        if depend_shader_to_rgb(noeud.inputs[0].links[0].from_node if noeud.inputs[0].links else noeud):
            a = next(i for i in noeud.inputs if i.identifier == "A_Color")
            return a.links[0].from_socket
    return lien.from_socket


def materiau_cuisson_couleur(role, m_source, image):
    """Copie du matériau BlendKit : couleur de base (recolorée si demandé) -> Emission, lue avec l'UV MONDE ;
    nœud image cible actif (UV CUISSON)."""
    info = BLENDKIT[role]
    m = m_source.copy()
    m.name = f"CUISSON_couleur_{role}"
    nt = m.node_tree
    sortie_couleur = source_couleur(m)
    for n in list(nt.nodes):
        if n.type == "TEX_COORD":
            uvmap = nt.nodes.new("ShaderNodeUVMap")
            uvmap.uv_map = "MONDE"
            for l in list(n.outputs["UV"].links):
                nt.links.new(uvmap.outputs["UV"], l.to_socket)
            nt.nodes.remove(n)
        elif n.type == "MAPPING":
            n.inputs["Scale"].default_value = (1.0, 1.0, 1.0)   # répétition gérée par l'UV MONDE
            for l in list(n.inputs["Scale"].links):
                nt.links.remove(l)
    if info["recolorer"]:
        sombre, clair = info["recolorer"]
        gris = nt.nodes.new("ShaderNodeRGBToBW")
        rampe = nt.nodes.new("ShaderNodeValToRGB")
        rampe.color_ramp.elements[0].position = 0.15
        rampe.color_ramp.elements[0].color = palette.hex_vers_lineaire(sombre)
        rampe.color_ramp.elements[1].position = 0.55
        rampe.color_ramp.elements[1].color = palette.hex_vers_lineaire(clair)
        nt.links.new(sortie_couleur, gris.inputs["Color"])
        nt.links.new(gris.outputs["Val"], rampe.inputs["Fac"])
        sortie_couleur = rampe.outputs["Color"]
    emission = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(sortie_couleur, emission.inputs["Color"])
    sortie = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    for l in list(sortie.inputs["Displacement"].links):
        nt.links.remove(l)
    nt.links.new(emission.outputs["Emission"], sortie.inputs["Surface"])
    cible = nt.nodes.new("ShaderNodeTexImage")
    cible.image = image
    nt.nodes.active = cible
    return m


def materiau_cuisson_ao(nom, image):
    """Diffus blanc opaque avec nœud image cible actif. Leçon des projets frères : une cuisson d'AO sur des
    matériaux transparents ou non éclairés donne AO = 1 partout ; on pose donc des opaques de remplacement."""
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    sortie = nt.nodes.new("ShaderNodeOutputMaterial")
    diffus = nt.nodes.new("ShaderNodeBsdfDiffuse")
    nt.links.new(diffus.outputs["BSDF"], sortie.inputs["Surface"])
    cible = nt.nodes.new("ShaderNodeTexImage")
    cible.image = image
    nt.nodes.active = cible
    return m


def groupe_gltf():
    """Groupe « glTF Material Output » reconnu par l'exporteur de Blender : son entrée Occlusion donne
    l'occlusionTexture du glTF."""
    ng = bpy.data.node_groups.get("glTF Material Output")
    if ng is None:
        ng = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        ng.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        ng.interface.new_socket("Thickness", in_out="INPUT", socket_type="NodeSocketFloat")
        ng.nodes.new("NodeGroupInput")
    return ng


def materiau_final(nom, couleur, image_ao, image_couleur=None):
    """Principled BSDF (éclairé, pas d'unlit) : couleur = aplat ou texture cuite (UV CUISSON),
    occlusion = texture cuite à part (UV CUISSON)."""
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    nt.nodes.clear()
    sortie = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.name = "BSDF"
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], sortie.inputs["Surface"])
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "CUISSON"
    if image_couleur is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.name = "COULEUR"
        tex.image = image_couleur
        nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = palette.hex_vers_lineaire(couleur)
    ao = nt.nodes.new("ShaderNodeTexImage")
    ao.name = "AO"
    ao.image = image_ao
    nt.links.new(uv.outputs["UV"], ao.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(ao.outputs["Color"], sep.inputs["Color"])
    g = nt.nodes.new("ShaderNodeGroup")
    g.node_tree = groupe_gltf()
    nt.links.new(sep.outputs["Red"], g.inputs["Occlusion"])
    return m


def materiau_encre():
    m = bpy.data.materials.get("MAT_encre")
    if m:
        return m
    m = bpy.data.materials.new("MAT_encre")
    m.use_nodes = True
    m.use_backface_culling = True       # glTF doubleSided = false : seule la face arrière de la coque se voit
    # La coque fermée entoure tout l'objet : sans ceci, elle porte ombre sur lui et le soleil ne passe plus
    # (rendu Eevee). Côté Three.js : castShadow = false sur les maillages MAT_encre.
    m.use_backface_culling_shadow = True
    m["contour"] = "coque_inversee"
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = palette.hex_vers_lineaire(palette.ENCRE)
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    m.diffuse_color = palette.hex_vers_lineaire(palette.ENCRE)
    return m


# ================================================================= cuisson

def regler_cycles(scene, echantillons):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = echantillons
    scene.cycles.seed = 0
    scene.cycles.use_denoising = False
    scene.render.bake.margin = MARGE_CUISSON_PX
    scene.render.bake.margin_type = "EXTEND"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("CUISSON_monde")
    scene.world.light_settings.distance = AO["distance"]


def image(nom, non_couleur):
    img = bpy.data.images.new(nom, TAILLE_TEXTURE, TAILLE_TEXTURE, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color" if non_couleur else "sRGB"
    return img


def enregistrer(img, nom_fichier):
    os.makedirs(CUISSON, exist_ok=True)
    chemin = os.path.join(CUISSON, nom_fichier)
    img.filepath_raw = chemin
    img.file_format = "PNG"
    img.save()
    return chemin


def cuire(objets, type_cuisson):
    outils.selectionner(objets)
    with bpy.context.temp_override(selected_objects=objets, selected_editable_objects=objets,
                                   active_object=objets[0], object=objets[0]):
        bpy.ops.object.bake(type=type_cuisson, target="IMAGE_TEXTURES", use_clear=True,
                            margin=MARGE_CUISSON_PX, margin_type="EXTEND", save_mode="INTERNAL")


def traiter_ao(img):
    """Remappage plancher + (1 − plancher) × AO puis léger flou (bruit de cuisson)."""
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    ao = px[:, :, 0].astype(np.float64)
    for _ in range(AO["flou"]):
        p = np.pad(ao, 1, mode="edge")
        ao = sum(p[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9.0
    ao = AO["plancher"] + (1.0 - AO["plancher"]) * ao
    px[:, :, 0] = px[:, :, 1] = px[:, :, 2] = ao
    px[:, :, 3] = 1.0
    img.pixels.foreach_set(px.ravel())
    return float(ao.min()), float(ao.mean())


def cuire_ao(objets):
    """AO des trois objets ensemble (ils s'occultent entre eux), un objet à la fois."""
    regler_cycles(bpy.context.scene, AO["echantillons"])
    images, temporaires = {}, []
    for role, o in objets.items():
        img = image(f"c04_{role}_ao", non_couleur=True)
        m = materiau_cuisson_ao(f"CUISSON_ao_{role}", img)
        o.data.materials.clear()
        o.data.materials.append(m)
        images[role] = img
        temporaires.append(m)
    for role, o in objets.items():
        cuire([o], "AO")
        mini, moy = traiter_ao(images[role])
        chemin = enregistrer(images[role], f"c04_{role}_ao.png")
        print(f"[cuisson] AO {role} : min {mini:.3f} moyenne {moy:.3f} -> {os.path.relpath(chemin, ASSETS)}")
        if mini > 0.95:
            erreur(f"AO {role} uniforme (min {mini:.3f}) : rayons non occultés ?")
    for m in temporaires:
        bpy.data.materials.remove(m)
    return images


def cuire_couleur(objets):
    regler_cycles(bpy.context.scene, ECHANTILLONS_COULEUR)
    images = {}
    for role in ("mur", "toit"):
        o = objets[role]
        source = ajouter_blendkit(role)
        uv_monde(o, BLENDKIT[role]["repetition_m"])
        o.data.uv_layers.active = o.data.uv_layers["CUISSON"]
        img = image(f"c04_A_{role}_couleur", non_couleur=False)
        m = materiau_cuisson_couleur(role, source, img)
        o.data.materials.clear()
        o.data.materials.append(m)
        cuire([o], "EMIT")
        chemin = enregistrer(img, f"c04_A_{role}_couleur.png")
        print(f"[cuisson] couleur {role} ({source.name}) -> {os.path.relpath(chemin, ASSETS)}")
        o.data.uv_layers.remove(o.data.uv_layers["MONDE"])
        bpy.data.materials.remove(m)
        images[role] = img
    return images


# ======================================================== coque inversée

def ajouter_coque(obj):
    """Contour encre : Solidify à épaisseur négative (coque vers l'extérieur), normales retournées, matériau
    décalé sur MAT_encre, sans bordure. Appliqué à l'export (export_apply)."""
    obj.data.materials.append(materiau_encre())
    mod = obj.modifiers.new("Contour", "SOLIDIFY")
    mod.thickness = CONTOUR["epaisseur"]
    mod.offset = CONTOUR["offset"]
    mod.use_flip_normals = True
    mod.use_even_offset = True
    mod.use_rim = False
    mod.material_offset = 1
    mod.material_offset_rim = 1


def profil_substitut_mur():
    """Silhouette du mur sans les ressauts (rectangle à l'aplomb du bas des planches)."""
    ext, h = MUR["epaisseur"] / 2, MUR["hauteur"]
    return [(ext, 0.0), (ext, h), (-ext, h), (-ext, 0.0)]


def coque_par_substitut(obj, profil, longueur):
    """Coque inversée calculée sur un substitut simplifié puis fusionnée dans `obj` (faces MAT_encre seules).

    Pourquoi (constaté en C04) : sur le mur en planches à clin, la coque décalée vers l'extérieur se replie aux
    angles rentrants des ressauts et ressort en pointillés noirs sur la face du mur. La silhouette du mur n'a pas
    besoin des ressauts : on décale donc un pavé biseauté de mêmes dimensions extérieures.
    """
    col = obj.users_collection[0]
    sub = prisme_x(f"{obj.name}__substitut", profil, longueur, col)
    biseauter(sub)
    outils.appliquer_modificateurs([sub])
    sub.data.materials.append(obj.data.materials[0])
    ajouter_coque(sub)
    controler_coque(sub)
    outils.appliquer_modificateurs([sub])
    bm = bmesh.new()
    bm.from_mesh(sub.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == 0], context="FACES")
    bm.to_mesh(sub.data)
    bm.free()
    obj.data.materials.append(materiau_encre())
    outils.selectionner([obj, sub], obj)
    with bpy.context.temp_override(active_object=obj, object=obj, selected_objects=[obj, sub],
                                   selected_editable_objects=[obj, sub]):
        bpy.ops.object.join()
    encre = sum(1 for p in obj.data.polygons if p.material_index == 1)
    print(f"[contour] {obj.name} : coque du substitut fusionnée ({encre} faces encre)")


def controler_coque(obj):
    """Contrôle face à face (Solidify simple : faces d'origine puis leurs copies, dans le même ordre) :
    chaque face MAT_encre est retournée (normale opposée) et décalée vers l'extérieur de la face d'origine."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    orig = [p for p in me.polygons if p.material_index == 0]
    coque = [p for p in me.polygons if p.material_index == 1]
    if len(orig) != len(coque):
        ev.to_mesh_clear()
        erreur(f"coque de {obj.name} : {len(coque)} faces encre pour {len(orig)} faces d'origine")
    if me.has_custom_normals:
        ev.to_mesh_clear()
        erreur(f"{obj.name} a des normales personnalisées (le Solidify les retournerait)")
    # Normales de coin (celles qui sont exportées) de la surface d'origine : dans le sens de la face
    cn = me.corner_normals
    coins_inverses = sum(1 for p in orig for i in p.loop_indices if cn[i].vector.dot(p.normal) < 0)
    if coins_inverses:
        ev.to_mesh_clear()
        erreur(f"{obj.name} : {coins_inverses} normales de coin de la surface d'origine retournées")
    retournees = dehors = total = 0.0
    nb_non_retournees = 0
    for a, b in zip(orig, coque):
        total += a.area
        if a.normal.dot(b.normal) < -0.5:
            retournees += a.area
        else:
            nb_non_retournees += 1
        dehors += a.area * ((Vector(b.center) - Vector(a.center)).dot(a.normal) > 0)
    ev.to_mesh_clear()
    n = len(orig)
    # Aux angles rentrants (ressauts des planches), la coque décalée vers l'extérieur se replie sur de petites
    # faces : on contrôle donc en proportion de l'aire.
    print(f"[contour] {obj.name} : {n} faces encre · retournées {retournees / total:.1%} de l'aire "
          f"({nb_non_retournees} petites faces repliées) · vers l'extérieur {dehors / total:.1%}")
    if retournees / total < 0.95 or dehors / total < 0.95:
        erreur(f"coque inversée mal orientée sur {obj.name}")


# ================================================================== export

def exporter(racine, objets, chemin):
    tous = [racine] + list(objets.values())
    outils.selectionner(tous, racine)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=chemin, export_format="GLB", use_selection=True, use_active_scene=True, export_yup=True,
        export_extras=True, export_apply=True, export_cameras=False, export_lights=False,
        export_materials="EXPORT", export_image_format="AUTO", export_texcoords=True, export_normals=True,
        export_tangents=False, export_vertex_color="NONE", export_animations=False)
    print(f"[export] {os.path.relpath(chemin, ASSETS)} ({os.path.getsize(chemin)} octets)")


# ================================================================== aperçu

def eevee(scene):
    items = {i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    for nom in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        if nom in items:
            scene.render.engine = nom
            return
    erreur("Eevee introuvable")


def ao_dans_couleur(actif):
    """Pour le rendu Blender seulement : multiplie la couleur par l'AO (l'exporteur, lui, lit l'AO à part)."""
    for m in bpy.data.materials:
        if not m.name.startswith("MAT_") or m.name == "MAT_encre":
            continue
        nt = m.node_tree
        bsdf, ao = nt.nodes["BSDF"], nt.nodes["AO"]
        if actif:
            mul = nt.nodes.new("ShaderNodeMix")
            mul.name = "APERCU_mul"
            mul.data_type = "RGBA"
            mul.blend_type = "MULTIPLY"
            mul.inputs[0].default_value = 1.0
            if "COULEUR" in nt.nodes:
                nt.links.new(nt.nodes["COULEUR"].outputs["Color"], mul.inputs[6])   # A_Color
            else:
                mul.inputs[6].default_value = bsdf.inputs["Base Color"].default_value
            nt.links.new(ao.outputs["Color"], mul.inputs[7])
            nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
        else:
            mul = nt.nodes.get("APERCU_mul")
            if mul:
                nt.nodes.remove(mul)
            if "COULEUR" in nt.nodes:
                nt.links.new(nt.nodes["COULEUR"].outputs["Color"], bsdf.inputs["Base Color"])


def rendre_apercu(scene, col_visible, objets, chemin):
    eevee(scene)
    r = scene.render
    r.resolution_x, r.resolution_y = APERCU_TAILLE
    r.resolution_percentage = 100
    r.film_transparent = False
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 100
    r.dither_intensity = 0.0
    # A00 : pas de métadonnées variables (Date, RenderTime…) dans le PNG, sinon son SHA-256 change à chaque
    # rendu (constaté en C09). Sans effet sur les GLB : le rendu a lieu après l'export.
    for nom in dir(r):
        if nom.startswith("use_stamp"):
            setattr(r, nom, False)
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    try:
        scene.eevee.taa_render_samples = 32
    except AttributeError:
        pass
    # Monde : ciel de jour, soleil (ambiance JOUR de la page de test, approximative)
    # Fond bleu vu par la caméra, mais éclairage d'ambiance neutre (sinon le ciel teinte tout en bleu)
    w = bpy.data.worlds.get("APERCU_monde") or bpy.data.worlds.new("APERCU_monde")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    sortie = nt.nodes.new("ShaderNodeOutputWorld")
    ciel = nt.nodes.new("ShaderNodeBackground")
    ciel.inputs["Color"].default_value = palette.hex_vers_lineaire("#9FD3F0")
    ambiance = nt.nodes.new("ShaderNodeBackground")
    ambiance.inputs["Color"].default_value = palette.hex_vers_lineaire("#E8EEF5")
    ambiance.inputs["Strength"].default_value = 0.45
    rayon = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(rayon.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(ambiance.outputs["Background"], mix.inputs[1])
    nt.links.new(ciel.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], sortie.inputs["Surface"])
    scene.world = w
    col = outils.collection("APERCU_C04")
    if "APERCU_soleil" not in bpy.data.objects:
        sd = bpy.data.lights.new("APERCU_soleil", "SUN")
        sd.energy = 4.5   # W/m² : radiance = albédo × E / π
        sd.color = palette.hex_vers_srgb("#FFF6E0")
        soleil = bpy.data.objects.new("APERCU_soleil", sd)
        soleil.rotation_euler = Euler((math.radians(50), 0, math.radians(25)), "XYZ")   # vient de +X / −Y
        col.objects.link(soleil)
        cd = bpy.data.cameras.new("APERCU_camera")
        cd.type = "ORTHO"
        cam = bpy.data.objects.new("APERCU_camera", cd)
        cam.rotation_euler = Euler([math.radians(a) for a in ROTATION_CAMERA], "XYZ")
        col.objects.link(cam)
    cam = bpy.data.objects["APERCU_camera"]
    scene.camera = cam
    # Cadrage sur les objets visés
    rot = cam.rotation_euler.to_matrix()
    droite, haut, avant = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0)), rot @ Vector((0, 0, -1))
    pts = [o.matrix_world @ Vector(c) for o in objets for c in o.bound_box]
    us, vs, ws = [p.dot(droite) for p in pts], [p.dot(haut) for p in pts], [p.dot(avant) for p in pts]
    cam.data.ortho_scale = max(max(us) - min(us), (max(vs) - min(vs)) * APERCU_TAILLE[0] / APERCU_TAILLE[1]) * 1.1
    cam.location = droite * (min(us) + max(us)) / 2 + haut * (min(vs) + max(vs)) / 2 + avant * (min(ws) - 10)
    cam.data.clip_end = max(ws) - min(ws) + 20
    for c in bpy.context.scene.collection.children:
        c.hide_render = c.name not in (col_visible, "APERCU_C04")
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    r.filepath = chemin
    bpy.ops.render.render(write_still=True)
    for c in bpy.context.scene.collection.children:
        c.hide_render = False
    taille = os.path.getsize(chemin)
    print(f"[apercu] {os.path.relpath(chemin, ASSETS)} ({taille} octets)")
    if taille > TAILLE_MAX_PNG:
        erreur(f"aperçu trop lourd : {chemin} {taille} > {TAILLE_MAX_PNG}")


# ==================================================================== main

def main():
    print(f"[c04] Blender {bpy.app.version_string}")
    scene = outils.nouvelle_scene()

    col_a = outils.collection("C04_A")
    col_b = outils.collection("C04_B")
    racine_a, objets_a = construire("c04_A", col_a)
    racine_b, objets_b = construire("c04_B", col_b)
    racine_a["variante"], racine_b["variante"] = "A", "B"
    for r in (racine_a, racine_b):
        r["etape"] = "C04"
        r["contour"] = "coque_inversee"
        r["contour_epaisseur_m"] = abs(CONTOUR["epaisseur"])

    for o in list(objets_a.values()) + list(objets_b.values()):
        uv_cuisson(o)

    # Cuisson sur A seulement (B a exactement la même géométrie et les mêmes UV) : B est masqué au rendu.
    col_b.hide_render = True
    ao = cuire_ao(objets_a)
    couleur = cuire_couleur(objets_a)
    col_b.hide_render = False
    for o in objets_b.values():
        o.data.uv_layers.active = o.data.uv_layers["CUISSON"]

    # Matériaux finaux
    for role, o in objets_a.items():
        o.data.materials.clear()
        o.data.materials.append(materiau_final(f"MAT_A_{role}", palette.SOL_SABLE, ao[role], couleur.get(role)))
    for role, o in objets_b.items():
        o.data.materials.clear()
        o.data.materials.append(materiau_final(f"MAT_B_{role}", COULEURS_B[role], ao[role]))

    # Contours
    for objets in (objets_a, objets_b):
        for role, o in objets.items():
            if role == "mur":
                coque_par_substitut(o, profil_substitut_mur(), MUR["longueur"])
            else:
                ajouter_coque(o)
                controler_coque(o)

    for nom, objs in (("C04_A", objets_a), ("C04_B", objets_b)):
        print(f"TRIANGLES {nom} : {outils.triangles(objs.values())} (coque comprise) · "
              + " · ".join(f"{k} {outils.triangles([v])}" for k, v in objs.items()))

    exporter(racine_a, objets_a, os.path.join(BRUT, "c04_A.glb"))
    exporter(racine_b, objets_b, os.path.join(BRUT, "c04_B.glb"))

    ao_dans_couleur(True)
    rendre_apercu(scene, "C04_A", list(objets_a.values()), os.path.join(APERCUS, "blender_A.png"))
    rendre_apercu(scene, "C04_B", list(objets_b.values()), os.path.join(APERCUS, "blender_B.png"))
    ao_dans_couleur(False)

    outils.sauvegarder(BLEND)
    print("[c04] terminé")


if __name__ == "__main__":
    main()
