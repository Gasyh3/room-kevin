"""C09 — test de cuisson en style RÉALISTE : matériaux PBR répétables (mur en briques peintes, toit en tuiles
teinté violet), occlusion ambiante cuite par objet, export glTF PBR.

Produit (chemins relatifs à assets-3d/) :
  blend/c09_test.blend                     scène de travail (non versionnée)
  blend/cuisson_c09/*.png                  textures fabriquées (non versionnées, embarquées dans le GLB)
  export/brut/c09.glb                      export brut (+Y up, modificateurs appliqués, sans caméra ni lumière)
  apercus/c09/coutures_{mur,toit}.png, coutures_{mur,toit}_zoom.png   contrôle des coutures (2 × 2) et du relief
  apercus/c09/blender.png                  rendu Eevee de contrôle (caméra isométrique)

Lancement, depuis la racine du dépôt (voir c09.sh) :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/c09_test.py

Idempotent : repart d'une scène vide. Cycles CPU, graine 0 : résultat reproductible.

Géométrie (1 unité = 1 m, Z vers le haut), celle de C04 sans les planches à clin (la brique est dans la texture) :
  - sol 3 × 3 × 0,1 m (dessus à z = 0) ; pan de mur 2 (X) × 0,15 (Y) × 2,5 (Z) m ;
  - toit à deux pans, pente 35°, faîtage selon X, 2,2 m de long (débord de 0,1 m aux pignons), débord de
    0,525 m devant chaque face du mur, pans de 6 cm ; chanfreins Bevel 0,02 m, 1 segment, limite à 30°.

Textures (toutes en 1024², répétables, même échelle : une répétition = REPETITION_M = 3 m, soit 341 px/m) :
  - toit : images 2K de la source, réduites 2 × 2 → 1K en numpy (couleur moyennée en linéaire, normales
    renormalisées), couleur teintée violet en numpy (OKLab), moyenne calée sur palette.TOIT_VIOLET ;
  - mur : matériau procédural rendu PÉRIODIQUE (bruits 4D sur un tore plat, teinte par brique rendue périodique,
    vague recomposée), briques de 22,1 × 6,5 cm, joints de 1 cm, puis cuit sur un plan de 3 × 3 m ;
  - cartes : couleur de base (sRGB), normale OpenGL (tangente, +X +Y +Z), rugosité (canal G, carte
    metallicRoughness du glTF ; métal = 0 en constante).
UV : TEXCOORD_0 « REPETE » (projection plane par face, en mètres / 3 m : densité identique partout) ;
     TEXCOORD_1 « AO » (dépliage unique, Smart UV Project) pour l'occlusion ambiante cuite par objet (1024²).
Aucune lumière n'est cuite : couleur = passe DIFFUSE « couleur » (albédo), AO = occlusion géométrique.
"""

import math
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "lib"))

import cuisson  # noqa: E402
import outils  # noqa: E402
import palette  # noqa: E402
import pbr  # noqa: E402

ASSETS = os.path.dirname(ICI)
BLEND = os.path.join(ASSETS, "blend", "c09_test.blend")
CUISSON = os.path.join(ASSETS, "blend", "cuisson_c09")
BRUT = os.path.join(ASSETS, "export", "brut")
APERCUS = os.path.join(ASSETS, "apercus", "c09")
SOURCES = os.path.join(ASSETS, "sources", "materiaux")

# ------------------------------------------------------------------ réglages
SOL = {"cote": 3.0, "epaisseur": 0.1}
MUR = {"longueur": 2.0, "epaisseur": 0.15, "hauteur": 2.5}
TOIT = {"pente_deg": 35.0, "demi_portee": 0.6, "epaisseur": 0.06, "debord_pignon": 0.1}
BEVEL = 0.02

TAILLE_TEXTURE = 1024
REPETITION_M = 3.0                     # une répétition de texture = 3 × 3 m, pour le mur ET pour le toit
DENSITE_PX_M = TAILLE_TEXTURE / REPETITION_M
UV_REPETE, UV_AO = "REPETE", "AO"      # TEXCOORD_0, TEXCOORD_1

# Mur : nombre ENTIER de briques par répétition (pas de couture). Pas de 3 / 13 = 23,08 cm (brique 22,1 cm +
# joint 1 cm) ; rangs de 3 / 40 = 7,5 cm (brique 6,5 cm + joint 1 cm). 40 rangs : nombre pair (décalage d'une
# demi-brique un rang sur deux).
BRIQUES = {"par_rang": 13, "rangs": 40, "joint_m": 0.01}
# Mortier : la source pilote la demi-largeur du joint (Mortar Size) par une rampe 0 → 0,04 d'un bruit ; avec le
# lissage 2 de la source, le joint visible (largeur à mi-profondeur) vaut ≈ 0,7 × Mortar Size. Facteur appliqué
# à la rampe pour un joint moyen de 1 cm (mesuré à la cuisson, ligne [mur] joint).
MORTIER_FACTEUR = 0.72
# Vague « Damages 2 » de la source : coordonnées générées d'un objet de référence de 2 m (C08 : la source est
# réglée pour un plan de 2 m), soit p = 0,45 × position en mètres ; 9 rad/m arrondis à 4 périodes par répétition.
VAGUE = {"echelle_p": 0.45, "periodes": 4, "distorsion": 30.0, "detail": 9.0}

ECHANTILLONS_TEXTURE = 8               # anticrénelage des cuissons de texture du mur
AO = dict(cuisson.AO_DEFAUT)

MATERIAUX = {
    "mur": {"fichier": "mur_briques_peintes/mur_briques_peintes_procedural.blend",
            "materiau": "Proceural Painted Brick Wall"},
    "toit": {"fichier": "toit_tuiles_terre_cuite/toit_tuiles_terre_cuite_2k.blend", "materiau": "Roof"},
}
TOIT_IMAGES = {"couleur": "roof_BaseColor.jpg", "normale": "roof_Normal.jpg",
               "rugosite": "roof_Roughness.jpg", "hauteur": "roof_Displacement.jpg"}
SOL_COULEUR, SOL_RUGOSITE = palette.SOL_SABLE, 0.9

ROTATION_CAMERA = (54.736, 0.0, 45.0)   # isométrique vraie, caméra côté +X / −Y
APERCU_TAILLE = (1280, 800)
TAILLE_MAX_PNG = 600 * 1000

erreur = cuisson.erreur


# ================================================================ géométrie

def prisme_x(nom, profil, longueur, col):
    """Prisme extrudé selon X à partir d'un profil (y, z) dans le sens trigonométrique vu depuis +X (C04)."""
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


def profil_toit():
    t = math.tan(math.radians(TOIT["pente_deg"]))
    w = TOIT["demi_portee"]
    e = TOIT["epaisseur"] / math.cos(math.radians(TOIT["pente_deg"]))
    aff = MUR["epaisseur"] / 2
    z0 = MUR["hauteur"] - (w - aff) * t      # le dessous des pans s'appuie sur le haut du mur
    return [(w, z0), (w, z0 + e), (0.0, z0 + w * t + e), (-w, z0 + e), (-w, z0), (0.0, z0 + w * t)]


def biseauter(obj):
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = BEVEL
    mod.segments = 1
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(30)
    mod.harden_normals = False
    mod.use_clamp_overlap = True
    outils.lisser(obj)


def construire(col):
    racine = bpy.data.objects.new("c09", None)
    racine.empty_display_type = "ARROWS"
    col.objects.link(racine)
    sol = boite("c09__sol", (SOL["cote"], SOL["cote"], SOL["epaisseur"]), 0.0, col)
    mur = boite("c09__mur", (MUR["longueur"], MUR["epaisseur"], MUR["hauteur"]), MUR["hauteur"], col)
    toit = prisme_x("c09__toit", profil_toit(), MUR["longueur"] + 2 * TOIT["debord_pignon"], col)
    objets = {"sol": sol, "mur": mur, "toit": toit}
    for o in objets.values():
        biseauter(o)
        o.parent = racine
    outils.appliquer_modificateurs(list(objets.values()))
    return racine, objets


def faire_uv(objets):
    """REPETE (TEXCOORD_0) puis AO (TEXCOORD_1), dans cet ordre (l'exporteur suit l'ordre des couches)."""
    for role, o in objets.items():
        cuisson.uv_repetees(o, UV_REPETE, REPETITION_M)
        dens, aires = cuisson.densite_texels(o, UV_REPETE, TAILLE_TEXTURE)
        print(f"[uv] {o.name} {UV_REPETE} : densité {dens.min():.1f} … {dens.max():.1f} px/m "
              f"(médiane {np.median(dens):.1f}, cible {DENSITE_PX_M:.1f}) sur {len(dens)} faces > 10 cm²")
        if np.abs(dens / DENSITE_PX_M - 1).max() > 0.005:
            erreur(f"densité de texels non homogène sur {o.name}")
    for o in objets.values():
        cuisson.uv_uniques(o, UV_AO, TAILLE_TEXTURE)
    for o in objets.values():
        noms = [u.name for u in o.data.uv_layers]
        if noms != [UV_REPETE, UV_AO]:
            erreur(f"couches UV de {o.name} : {noms}")


# =============================================================== sources

def ajouter_materiau(role):
    """Ajoute (append) le matériau source depuis sources/materiaux/ (sans add-on)."""
    info = MATERIAUX[role]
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
    print(f"[source] {role} : « {m.name} » ajouté depuis sources/materiaux/{info['fichier']}")
    return m


# ============================================================ toit (images)

def textures_toit():
    """Toit : réduction 2K → 1K (moyenne 2 × 2, exacte et sans couture) et teinte violette, en numpy.

    Pourquoi en numpy plutôt qu'en nœuds puis cuisson : les sources sont déjà des images répétables ; un calcul
    direct est exact (aucun bruit d'échantillonnage, aucune marge), reproductible, et permet de MESURER la couleur
    moyenne et de la caler sur la cible par itérations."""
    m = ajouter_materiau("toit")
    images = {n.image.name: n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image}
    for nom in TOIT_IMAGES.values():
        if nom not in images:
            erreur(f"image {nom} absente du matériau du toit : {sorted(images)}")
    src = {k: pbr.lire_pixels(images[v]) for k, v in TOIT_IMAGES.items()}
    for k, px in src.items():
        if px.shape[:2] != (2 * TAILLE_TEXTURE, 2 * TAILLE_TEXTURE):
            erreur(f"toit {k} : {px.shape[1]}×{px.shape[0]}, attendu 2048²")
    couleur = pbr.reduire_2x(src["couleur"], "srgb")
    normale = pbr.reduire_2x(src["normale"], "normale")
    rugosite = pbr.reduire_2x(src["rugosite"], "lineaire")
    hauteur = pbr.reduire_2x(src["hauteur"], "lineaire")

    cr, cg, conv = pbr.convention_normale(normale, hauteur)
    print(f"[toit] normale source : corrélation R {cr:+.2f} G {cg:+.2f} -> {conv}")
    if conv != "OpenGL":
        erreur(f"normale du toit {conv} : à convertir (canal vert) avant export")

    violet, infos = pbr.teinter_vers(couleur, palette.TOIT_VIOLET)
    lin_avant, srgb_avant = pbr.moyenne_couleur(couleur)
    lin_apres, srgb_apres = pbr.moyenne_couleur(violet)
    print(f"[toit] couleur moyenne avant : {lin_avant} (moyenne linéaire) / {srgb_avant} (moyenne des valeurs sRGB)")
    print(f"[toit] couleur moyenne après : {lin_apres} (moyenne linéaire) / {srgb_apres} (moyenne des valeurs sRGB)"
          f" · cible {palette.TOIT_VIOLET} · écart OKLab {infos['ecart_oklab']:.4f}")
    print(f"[toit] détail : corrélation des clartés {infos['correlation_clarte']:.4f} · contraste relatif "
          f"{infos['contraste_relatif_avant']:.3f} -> {infos['contraste_relatif_apres']:.3f} · écart de chroma moyen "
          f"{infos['ecart_chroma_avant']:.4f} -> {infos['ecart_chroma_apres']:.4f} · pixels écrêtés "
          f"{infos['pixels_ecretes']:.2%}")
    j_avant, j_apres = pbr.contraste_joints(couleur, hauteur), pbr.contraste_joints(violet, hauteur)
    print(f"[toit] contraste des joints (luminance joints / tuiles) : {j_avant:.3f} -> {j_apres:.3f}")
    if infos["correlation_clarte"] < 0.98 or abs(j_apres - j_avant) > 0.05 or infos["pixels_ecretes"] > 0.01:
        erreur("la teinte violette abîme le détail des tuiles (voir les lignes [toit])")

    sorties = {}
    for cle, px, non_couleur in (("couleur", violet, False), ("normale", normale, True),
                                 ("rugosite", rugosite, True), ("hauteur", hauteur, True)):
        img = cuisson.image(f"c09_toit_{cle}", TAILLE_TEXTURE, non_couleur)
        pbr.ecrire_pixels(img, px)
        cuisson.enregistrer(img, CUISSON, f"c09_toit_{cle}.png")
        sorties[cle] = img
    bpy.data.materials.remove(m)
    return sorties


# ======================================================== mur (procédural)

def prise(prises, identifiant):
    """Prise d'un nœud par identifiant : le nœud Mix a plusieurs prises « A » (réel, vecteur, couleur)."""
    return next(s for s in prises if s.identifier == identifiant)


class Graphe:
    """Petit utilitaire pour ajouter des nœuds Math à un arbre de nœuds."""

    def __init__(self, nt):
        self.nt = nt

    def noeud(self, type_, **proprietes):
        n = self.nt.nodes.new(type_)
        for k, v in proprietes.items():
            setattr(n, k, v)
        return n

    def lier(self, sortie, entree):
        self.nt.links.new(sortie, entree)

    def math(self, op, a, b=None, c=None):
        n = self.noeud("ShaderNodeMath", operation=op)
        for i, x in enumerate((a, b, c)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = float(x)
            else:
                self.lier(x, n.inputs[i])
        return n.outputs[0]


def rendre_mur_periodique(g):
    """Rend le groupe de nœuds du mur périodique sur REPETITION_M (en X et en Y, coordonnées objet en mètres).

    - Bruits (Noise ×2, Voronoi, White Noise) passés en 4D et lus sur un TORE PLAT : (R cos θ, R sin θ, R cos φ,
      R sin φ) avec θ = 2πx/L, φ = 2πy/L, R = L/2π. Ce tore de Clifford est isométrique au plan : même échelle
      locale que la source, et périodique de L dans les deux directions.
    - Brique : échelle 1 (mètres), pas de L/13 × L/40 ; la teinte aléatoire de chaque brique (hachage interne de
      Blender, non périodique) est recalculée par brique avec un indice pris modulo 13 et 40.
    - Vague « Damages 2 » (pas de 4D dans Blender) : recomposée en nœuds, 0,5 + 0,5 sin(k·φ + d·(2·bruit4D − 1)).
    - Ajoute au groupe les sorties « Rugosite » (entrée Roughness du Principled), « Hauteur » (entrée de la
      Displacement) et « Mortier » (facteur de joint de la brique), cuites en émission."""
    L = REPETITION_M
    G = Graphe(g)
    N = g.nodes
    brique = N["Brick Texture"]
    # --- coordonnées : plan (x, y) en mètres et tore
    coord = G.noeud("ShaderNodeTexCoord")
    sep = G.noeud("ShaderNodeSeparateXYZ")
    G.lier(coord.outputs["Object"], sep.inputs["Vector"])
    x, y = sep.outputs["X"], sep.outputs["Y"]
    R = L / (2 * math.pi)
    theta = G.math("MULTIPLY", x, 2 * math.pi / L)
    phi = G.math("MULTIPLY", y, 2 * math.pi / L)
    tore = G.noeud("ShaderNodeCombineXYZ")
    G.lier(G.math("MULTIPLY", G.math("COSINE", theta), R), tore.inputs["X"])
    G.lier(G.math("MULTIPLY", G.math("SINE", theta), R), tore.inputs["Y"])
    G.lier(G.math("MULTIPLY", G.math("COSINE", phi), R), tore.inputs["Z"])
    w4 = G.math("MULTIPLY", G.math("SINE", phi), R)

    def en_4d(noeud):
        if noeud.type == "TEX_VORONOI":
            noeud.voronoi_dimensions = "4D"
        else:
            noeud.noise_dimensions = "4D"
        for l in list(noeud.inputs["Vector"].links):
            g.links.remove(l)
        G.lier(tore.outputs["Vector"], noeud.inputs["Vector"])
        G.lier(w4, noeud.inputs["W"])

    for nom in ("Noise Texture", "Noise Texture.001", "Voronoi Texture", "White Noise Texture"):
        en_4d(N[nom])

    # --- flou de la source (Mix « Blur » : coordonnées tirées vers un bruit blanc de 0,0004) : gardé comme un
    # petit tremblé périodique p + 0,0004 × (bruit − 0,5), sans le facteur d'échelle 0,9996 qui casserait la période
    plan = G.noeud("ShaderNodeCombineXYZ")
    G.lier(x, plan.inputs["X"])
    G.lier(y, plan.inputs["Y"])
    trem = G.noeud("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    G.lier(N["White Noise Texture"].outputs["Color"], trem.inputs[0])
    trem.inputs[1].default_value = (0.0004, 0.0004, 0.0)
    G.lier(plan.outputs["Vector"], trem.inputs[2])
    centre = G.noeud("ShaderNodeVectorMath", operation="SUBTRACT")
    G.lier(trem.outputs["Vector"], centre.inputs[0])
    centre.inputs[1].default_value = (0.0002, 0.0002, 0.0)
    vec_brique = centre.outputs["Vector"]
    for l in list(brique.inputs["Vector"].links):
        g.links.remove(l)
    G.lier(vec_brique, brique.inputs["Vector"])

    # --- échelle des briques (en mètres)
    largeur, hauteur_rang = L / BRIQUES["par_rang"], L / BRIQUES["rangs"]
    for entree, valeur in (("Scale", 1.0), ("Brick Width", largeur), ("Row Height", hauteur_rang)):
        for l in list(brique.inputs[entree].links):
            g.links.remove(l)
        brique.inputs[entree].default_value = valeur
    lien_mortier = brique.inputs["Mortar Size"].links[0]
    G.lier(G.math("MULTIPLY", lien_mortier.from_socket, MORTIER_FACTEUR), brique.inputs["Mortar Size"])

    # --- teinte par brique, périodique (même formule que Cycles : rang = ⌊y/h⌋, décalage d'une demi-brique
    # quand le rang est pair, colonne = ⌊(x + décalage)/l⌋ ; ici indice = (rang mod 40) × 13 + (colonne mod 13))
    sv = G.noeud("ShaderNodeSeparateXYZ")
    G.lier(vec_brique, sv.inputs["Vector"])
    rang = G.math("FLOOR", G.math("DIVIDE", sv.outputs["Y"], hauteur_rang))
    pair = G.math("SUBTRACT", 1.0, G.math("FLOORED_MODULO", rang, 2.0))
    decal = G.math("MULTIPLY", pair, 0.5 * largeur)
    colonne = G.math("FLOOR", G.math("DIVIDE", G.math("ADD", sv.outputs["X"], decal), largeur))
    indice = G.math("MULTIPLY_ADD", G.math("FLOORED_MODULO", rang, float(BRIQUES["rangs"])),
                    float(BRIQUES["par_rang"]), G.math("FLOORED_MODULO", colonne, float(BRIQUES["par_rang"])))
    hasard = G.noeud("ShaderNodeTexWhiteNoise", noise_dimensions="1D")
    G.lier(indice, hasard.inputs["W"])
    teinte = G.math("ADD", hasard.outputs["Value"], brique.inputs["Bias"].default_value)
    teinte.node.use_clamp = True
    couleur_brique = G.noeud("ShaderNodeMix", data_type="RGBA", blend_type="MIX")
    G.lier(teinte, couleur_brique.inputs["Factor"])
    prise(couleur_brique.inputs, "A_Color").default_value = brique.inputs["Color1"].default_value
    prise(couleur_brique.inputs, "B_Color").default_value = brique.inputs["Color2"].default_value
    couleur_finale = G.noeud("ShaderNodeMix", data_type="RGBA", blend_type="MIX")
    G.lier(brique.outputs["Fac"], couleur_finale.inputs["Factor"])
    G.lier(prise(couleur_brique.outputs, "Result_Color"), prise(couleur_finale.inputs, "A_Color"))
    prise(couleur_finale.inputs, "B_Color").default_value = brique.inputs["Mortar"].default_value
    for l in list(brique.outputs["Color"].links):
        G.lier(prise(couleur_finale.outputs, "Result_Color"), l.to_socket)   # remplace le lien existant

    # --- vague recomposée et périodique
    vague = N["Wave Texture"]
    echelle_detail = vague.inputs["Detail Scale"].links[0].from_socket      # couleur de brique (comme la source)
    bruit = G.noeud("ShaderNodeTexNoise", noise_dimensions="4D", noise_type="FBM", normalize=True)
    bruit.inputs["Detail"].default_value = VAGUE["detail"]
    bruit.inputs["Lacunarity"].default_value = 2.0
    bruit.inputs["Distortion"].default_value = 0.0
    G.lier(echelle_detail, bruit.inputs["Roughness"])
    G.lier(G.math("MULTIPLY", echelle_detail, VAGUE["echelle_p"]), bruit.inputs["Scale"])
    G.lier(tore.outputs["Vector"], bruit.inputs["Vector"])
    G.lier(w4, bruit.inputs["W"])
    perturbation = G.math("MULTIPLY", G.math("MULTIPLY_ADD", bruit.outputs["Fac"], 2.0, -1.0), VAGUE["distorsion"])
    n_vague = G.math("MULTIPLY_ADD", phi, float(VAGUE["periodes"]), perturbation)
    profil = G.math("MULTIPLY_ADD", G.math("SINE", G.math("SUBTRACT", n_vague, math.pi / 2)), 0.5, 0.5)
    rampe = N["Color Ramp.003"]
    G.lier(profil, rampe.inputs["Fac"])
    g.nodes.remove(vague)

    # --- sorties de contrôle
    for nom in ("Rugosite", "Hauteur", "Mortier"):
        if nom not in [i.name for i in g.interface.items_tree]:
            g.interface.new_socket(nom, in_out="OUTPUT", socket_type="NodeSocketFloat")
    sortie = next(n for n in g.nodes if n.type == "GROUP_OUTPUT")
    G.lier(N["Displacement"].inputs["Height"].links[0].from_socket, sortie.inputs["Hauteur"])
    G.lier(brique.outputs["Fac"], sortie.inputs["Mortier"])
    bsdf = next(n for n in g.nodes if n.type == "BSDF_PRINCIPLED")
    G.lier(bsdf.inputs["Roughness"].links[0].from_socket, sortie.inputs["Rugosite"])


def plan_de_cuisson(nom, col, repetitions=1, cote=REPETITION_M):
    """Plan carré de `cote` m, coin en (0, 0, 0), UV de 0 à `repetitions` (couche REPETE)."""
    me = bpy.data.meshes.new(nom)
    me.from_pydata([(0, 0, 0), (cote, 0, 0), (cote, cote, 0), (0, cote, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name=UV_REPETE)
    for i, (u, v) in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[i].uv = (u * repetitions, v * repetitions)
    obj = bpy.data.objects.new(nom, me)
    col.objects.link(obj)
    return obj


def textures_mur():
    source = ajouter_materiau("mur")
    m = source.copy()
    m.name = "CUISSON_mur"
    m.displacement_method = "BUMP"          # la source est en « BOTH » : sur un plan, rien ne doit bouger
    groupe = next(n for n in m.node_tree.nodes if n.type == "GROUP")
    groupe.node_tree = groupe.node_tree.copy()
    rendre_mur_periodique(groupe.node_tree)
    nt = m.node_tree
    sortie = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    lien_surface = sortie.inputs["Surface"].links[0].from_socket

    col = outils.collection("CUISSON_C09")
    plan = plan_de_cuisson("CUISSON_plan_mur", col)
    plan.data.materials.append(m)
    cible = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = cible
    emission = nt.nodes.new("ShaderNodeEmission")
    cuisson.regler_cycles(bpy.context.scene, ECHANTILLONS_TEXTURE)

    # Le relief (bump de la sortie Displacement) n'est branché que pour la normale : sinon Cycles réévalue tout le
    # graphe de hauteur (3 fois par point) pour la couleur aussi. Rugosité, hauteur et mortier : une seule cuisson
    # EMIT empaquetée (R, G, B), séparée ensuite en numpy.
    lien_relief = sortie.inputs["Displacement"].links[0].from_socket
    paquet = nt.nodes.new("ShaderNodeCombineColor")
    for entree, sortie_groupe in (("Red", "Rugosite"), ("Green", "Hauteur"), ("Blue", "Mortier")):
        nt.links.new(groupe.outputs[sortie_groupe], paquet.inputs[entree])
    nt.links.new(paquet.outputs["Color"], emission.inputs["Color"])
    cuites = {}
    passes = [
        ("couleur", False, "DIFFUSE", {"pass_filter": {"COLOR"}}, False),
        ("paquet", True, "EMIT", {}, False),
        ("normale", True, "NORMAL", {"normal_space": "TANGENT", "normal_r": "POS_X", "normal_g": "POS_Y",
                                     "normal_b": "POS_Z"}, True),
    ]
    for cle, non_couleur, type_, options, relief in passes:
        img = cuisson.image(f"c09_mur_{cle}", TAILLE_TEXTURE, non_couleur)
        cible.image = img
        if type_ == "EMIT":
            nt.links.new(emission.outputs["Emission"], sortie.inputs["Surface"])
        else:
            nt.links.new(lien_surface, sortie.inputs["Surface"])
        if relief:
            nt.links.new(lien_relief, sortie.inputs["Displacement"])
        else:
            for l in list(sortie.inputs["Displacement"].links):
                nt.links.remove(l)
        t0 = time.time()
        cuisson.cuire([plan], type_, **options)
        print(f"[cuisson] mur {cle} ({type_}) : {time.time() - t0:.0f} s")
        cuites[cle] = img
    sorties = {"couleur": cuites["couleur"], "normale": cuites["normale"]}
    paquet_px = pbr.lire_pixels(cuites["paquet"])
    for i, cle in enumerate(("rugosite", "hauteur", "mortier")):
        img = cuisson.image(f"c09_mur_{cle}", TAILLE_TEXTURE, non_couleur=True)
        canal = paquet_px[:, :, i]
        pbr.ecrire_pixels(img, np.dstack([canal, canal, canal]))   # gris : rugosité lue dans le canal G
        sorties[cle] = img
    bpy.data.images.remove(cuites["paquet"])
    for cle, img in sorties.items():
        cuisson.enregistrer(img, CUISSON, f"c09_mur_{cle}.png")

    # Contrôles du mur
    px = {k: pbr.lire_pixels(v) for k, v in sorties.items()}
    cr, cg, conv = pbr.convention_normale(px["normale"], px["hauteur"])
    print(f"[mur] normale cuite : corrélation R {cr:+.2f} G {cg:+.2f} -> {conv}")
    if conv != "OpenGL":
        erreur(f"normale du mur {conv}")
    mortier = px["mortier"][:, :, 0]
    hauteur = px["hauteur"][:, :, 0]
    joints, briques = mortier > 0.25, mortier < 0.02
    creux = float(hauteur[joints].mean() - hauteur[briques].mean())
    print(f"[mur] hauteur moyenne des joints − briques : {creux:+.4f} (négatif = joints en creux)")
    if creux >= 0:
        erreur("les joints du mur ne sont pas en creux")
    # Largeur du joint : part de surface en joint a = 1 − (l − j)(h − j)/(l h)  ->  j
    a = float(joints.mean())
    l, h = REPETITION_M / BRIQUES["par_rang"], REPETITION_M / BRIQUES["rangs"]
    j = ((l + h) - math.sqrt((l + h) ** 2 - 4 * a * l * h)) / 2
    print(f"[mur] briques : pas {l * 100:.2f} × {h * 100:.2f} cm · joint visible ≈ {j * 100:.2f} cm "
          f"(part de surface en joint {a:.1%}) · brique visible ≈ {(l - j) * 100:.1f} × {(h - j) * 100:.1f} cm · "
          f"{BRIQUES['par_rang']} briques × {BRIQUES['rangs']} rangs par répétition de {REPETITION_M:g} m")
    lin, srgb = pbr.moyenne_couleur(px["couleur"])
    print(f"[mur] couleur moyenne : {lin} (moyenne linéaire) / {srgb} (moyenne des valeurs sRGB) · rugosité "
          f"moyenne {px['rugosite'][:, :, 1].mean():.3f} ({px['rugosite'][:, :, 1].min():.3f} … "
          f"{px['rugosite'][:, :, 1].max():.3f})")

    bpy.data.objects.remove(plan)
    bpy.data.materials.remove(m)
    bpy.data.materials.remove(source)
    return sorties


def controle_raccords(textures):
    for role, imgs in textures.items():
        for cle in ("couleur", "normale", "rugosite"):
            rx, ry = pbr.indice_raccord(pbr.lire_pixels(imgs[cle]))
            print(f"[raccord] {role} {cle} : indice x {rx:.2f} · y {ry:.2f} (≤ 1 : couture pas plus marquée "
                  f"que les joints intérieurs)")
            if max(rx, ry) > 1.3:
                erreur(f"couture probable sur {role} {cle} (indice {max(rx, ry):.2f})")


# ============================================================ matériaux finaux

def groupe_gltf():
    """Groupe « glTF Material Output » reconnu par l'exporteur : son entrée Occlusion donne l'occlusionTexture."""
    ng = bpy.data.node_groups.get("glTF Material Output")
    if ng is None:
        ng = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        ng.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        ng.interface.new_socket("Thickness", in_out="INPUT", socket_type="NodeSocketFloat")
        ng.nodes.new("NodeGroupInput")
    return ng


def materiau_pbr(nom, textures=None, couleur=None, rugosite=None, image_ao=None):
    """Principled BSDF standard (exporté en PBR glTF métal/rugosité, pas d'unlit) :
    couleur, rugosité (canal G) et normale (tangente, OpenGL) sur UV REPETE ; AO (canal R) sur UV AO."""
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    nt.nodes.clear()
    sortie = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.name = "BSDF"
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], sortie.inputs["Surface"])
    if textures:
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = UV_REPETE
        noeuds = {}
        for cle in ("couleur", "normale", "rugosite"):
            t = nt.nodes.new("ShaderNodeTexImage")
            t.name = cle.upper()
            t.image = textures[cle]
            nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
            noeuds[cle] = t
        nt.links.new(noeuds["couleur"].outputs["Color"], bsdf.inputs["Base Color"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(noeuds["rugosite"].outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.space = "TANGENT"
        nmap.uv_map = UV_REPETE
        nt.links.new(noeuds["normale"].outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        bsdf.inputs["Base Color"].default_value = palette.hex_vers_lineaire(couleur)
        bsdf.inputs["Roughness"].default_value = rugosite
    if image_ao is not None:
        uv_ao = nt.nodes.new("ShaderNodeUVMap")
        uv_ao.uv_map = UV_AO
        ao = nt.nodes.new("ShaderNodeTexImage")
        ao.name = "AO"
        ao.image = image_ao
        nt.links.new(uv_ao.outputs["UV"], ao.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(ao.outputs["Color"], sep.inputs["Color"])
        g = nt.nodes.new("ShaderNodeGroup")
        g.node_tree = groupe_gltf()
        nt.links.new(sep.outputs["Red"], g.inputs["Occlusion"])
    return m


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


# ================================================================== aperçus

def eevee(scene):
    items = {i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    for nom in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        if nom in items:
            scene.render.engine = nom
            return
    erreur("Eevee introuvable")


def regler_rendu(scene, taille):
    eevee(scene)
    r = scene.render
    r.resolution_x, r.resolution_y = taille
    r.resolution_percentage = 100
    r.film_transparent = False
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 100
    r.dither_intensity = 0.0
    # Pas de métadonnées variables (date, durée de rendu…) : PNG identiques d'une exécution à l'autre
    # (constaté en C09 : les PNG de C04 ne diffèrent que par les blocs tEXt Date et RenderTime).
    for nom in dir(r):
        if nom.startswith("use_stamp"):
            setattr(r, nom, False)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "None"
    try:
        scene.eevee.taa_render_samples = 32
    except AttributeError:
        pass


def monde_apercu(scene, ciel, ambiance, force):
    """Fond vu par la caméra = `ciel` ; éclairage d'ambiance neutre (sinon le ciel teinte tout)."""
    w = bpy.data.worlds.get("APERCU_monde") or bpy.data.worlds.new("APERCU_monde")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    sortie = nt.nodes.new("ShaderNodeOutputWorld")
    fond = nt.nodes.new("ShaderNodeBackground")
    fond.inputs["Color"].default_value = palette.hex_vers_lineaire(ciel)
    amb = nt.nodes.new("ShaderNodeBackground")
    amb.inputs["Color"].default_value = palette.hex_vers_lineaire(ambiance)
    amb.inputs["Strength"].default_value = force
    rayon = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(rayon.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(amb.outputs["Background"], mix.inputs[1])
    nt.links.new(fond.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], sortie.inputs["Surface"])
    scene.world = w


def soleil(nom, col, energie, rotation_deg):
    if nom in bpy.data.objects:
        o = bpy.data.objects[nom]
    else:
        sd = bpy.data.lights.new(nom, "SUN")
        o = bpy.data.objects.new(nom, sd)
        col.objects.link(o)
    o.data.energy = energie
    o.data.color = (1.0, 0.97, 0.92)
    o.data.angle = math.radians(1.0)
    o.rotation_euler = Euler([math.radians(a) for a in rotation_deg], "XYZ")
    return o


def camera_ortho(nom, col, rotation_deg):
    if nom in bpy.data.objects:
        return bpy.data.objects[nom]
    cd = bpy.data.cameras.new(nom)
    cd.type = "ORTHO"
    cam = bpy.data.objects.new(nom, cd)
    cam.rotation_euler = Euler([math.radians(a) for a in rotation_deg], "XYZ")
    col.objects.link(cam)
    return cam


def cadrer(cam, objets, taille, marge=1.1):
    rot = cam.rotation_euler.to_matrix()
    droite, haut, avant = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0)), rot @ Vector((0, 0, -1))
    pts = [o.matrix_world @ Vector(c) for o in objets for c in o.bound_box]
    us, vs, ws = [p.dot(droite) for p in pts], [p.dot(haut) for p in pts], [p.dot(avant) for p in pts]
    cam.data.ortho_scale = max(max(us) - min(us), (max(vs) - min(vs)) * taille[0] / taille[1]) * marge
    cam.location = droite * (min(us) + max(us)) / 2 + haut * (min(vs) + max(vs)) / 2 + avant * (min(ws) - 10)
    cam.data.clip_end = max(ws) - min(ws) + 20


def rendre(scene, collections_visibles, chemin):
    for c in scene.collection.children:
        c.hide_render = c.name not in collections_visibles
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    scene.render.filepath = chemin
    bpy.ops.render.render(write_still=True)
    for c in scene.collection.children:
        c.hide_render = False
    taille = os.path.getsize(chemin)
    print(f"[apercu] {os.path.relpath(chemin, ASSETS)} ({taille} octets)")
    if taille > TAILLE_MAX_PNG:
        erreur(f"aperçu trop lourd : {chemin} {taille} > {TAILLE_MAX_PNG}")


def rendre_coutures(scene, textures):
    """Chaque texture répétable sur un plan, répétée 2 × 2, vue de dessus, soleil rasant (35° de hauteur) venant
    du HAUT de l'image : une couture de couleur ou de relief se verrait en croix au milieu de l'image.
    coutures_<rôle>.png : les 2 × 2 répétitions entières (2 × 3 m) ; coutures_<rôle>_zoom.png : 0,5 m autour du
    croisement des coutures, pour juger le relief : un joint EN CREUX a son bord haut dans l'ombre (sous la brique
    du dessus) et son bord bas éclairé (dessus de la brique du dessous)."""
    col = outils.collection("APERCU_COUTURES")
    taille = (800, 800)
    regler_rendu(scene, taille)
    monde_apercu(scene, "#808080", "#E8EEF5", 0.35)
    soleil("APERCU_soleil_rasant", col, 3.0, (55.0, 0.0, 180.0))
    cam = camera_ortho("APERCU_camera_dessus", col, (0.0, 0.0, 0.0))
    scene.camera = cam
    for role, imgs in textures.items():
        plan = plan_de_cuisson(f"APERCU_plan_{role}", col, repetitions=2, cote=2.0)
        plan.data.materials.append(materiau_pbr(f"APERCU_{role}", textures=imgs))
        for o in col.objects:
            if o.type == "MESH":
                o.hide_render = o is not plan
        for suffixe, echelle in (("", 2.0), ("_zoom", 2.0 * 0.5 / REPETITION_M)):
            cam.data.ortho_scale = echelle
            cam.location = (1.0, 1.0, 5.0)
            rendre(scene, {"APERCU_COUTURES"}, os.path.join(APERCUS, f"coutures_{role}{suffixe}.png"))


def ao_dans_couleur(objets):
    """Pour le rendu Blender seulement (après l'export) : couleur × AO (Eevee ignore le groupe glTF)."""
    for o in objets:
        m = o.data.materials[0]
        nt = m.node_tree
        bsdf, ao = nt.nodes["BSDF"], nt.nodes["AO"]
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        if "COULEUR" in nt.nodes:
            nt.links.new(nt.nodes["COULEUR"].outputs["Color"], prise(mul.inputs, "A_Color"))
        else:
            prise(mul.inputs, "A_Color").default_value = bsdf.inputs["Base Color"].default_value
        nt.links.new(ao.outputs["Color"], prise(mul.inputs, "B_Color"))
        nt.links.new(prise(mul.outputs, "Result_Color"), bsdf.inputs["Base Color"])


def rendre_blender(scene, objets):
    col = outils.collection("APERCU_C09")
    regler_rendu(scene, APERCU_TAILLE)
    monde_apercu(scene, "#9FD3F0", "#E8EEF5", 0.45)
    soleil("APERCU_soleil", col, 4.5, (50.0, 0.0, 25.0))     # vient de +X / −Y, comme C04
    cam = camera_ortho("APERCU_camera", col, ROTATION_CAMERA)
    scene.camera = cam
    cadrer(cam, list(objets.values()), APERCU_TAILLE)
    rendre(scene, {"C09", "APERCU_C09"}, os.path.join(APERCUS, "blender.png"))


# ==================================================================== main

def main():
    print(f"[c09] Blender {bpy.app.version_string}")
    scene = outils.nouvelle_scene()
    col = outils.collection("C09")
    racine, objets = construire(col)
    racine["etape"] = "C09"
    racine["repetition_m"] = REPETITION_M
    racine["densite_px_m"] = round(DENSITE_PX_M, 2)
    racine["uv"] = {"TEXCOORD_0": "repete (m / repetition_m)", "TEXCOORD_1": "ao (unique)"}
    faire_uv(objets)

    textures = {"mur": textures_mur(), "toit": textures_toit()}
    controle_raccords(textures)

    ao = cuisson.cuire_ao(objets, UV_AO, "c09", CUISSON, TAILLE_TEXTURE, AO)

    for role, o in objets.items():
        o.data.uv_layers.active = o.data.uv_layers[UV_REPETE]
        o.data.materials.clear()
        if role == "sol":
            m = materiau_pbr("MAT_sol", couleur=SOL_COULEUR, rugosite=SOL_RUGOSITE, image_ao=ao[role])
        else:
            m = materiau_pbr(f"MAT_{role}", textures=textures[role], image_ao=ao[role])
        o.data.materials.append(m)
    print(f"TRIANGLES C09 : {outils.triangles(objets.values())} · "
          + " · ".join(f"{k} {outils.triangles([v])}" for k, v in objets.items()))

    exporter(racine, objets, os.path.join(BRUT, "c09.glb"))

    ao_dans_couleur(objets.values())
    rendre_blender(scene, objets)
    rendre_coutures(scene, textures)

    outils.sauvegarder(BLEND)
    print("[c09] terminé")


if __name__ == "__main__":
    main()
