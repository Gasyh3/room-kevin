"""Matériaux PBR du décor (A00) : sources sans add-on, textures répétables à densité fixe, teinte, cache.

Méthode de C09 (docs/rapports/C09.md §4), reprise ici sous forme de bibliothèque. Le code de C09 est RECOPIÉ et
paramétré, pas déplacé : scripts/c09_test.py garde le sien (ses GLB restent identiques, SHA-256 comparés en A00).

Textures répétables (TEXCOORD_0, couche UV « REPETE ») : 1024 px pour REPETITION_M = 3 m, soit 341,3 px/m, pour
les murs, sols et toits. Cartes : couleur de base (sRGB), normale tangente OpenGL (+X +Y +Z), rugosité (canal G),
hauteur et masque de mortier (contrôles seulement, jamais exportés). Aucune lumière n'est cuite.

Matériaux disponibles (`textures(nom)`) :
  - "mur_briques" : mur_briques_peintes (procédural rendu périodique, cuit), teinté vers palette.MUR_BLANC_CASSE ;
  - "toit_tuiles" : toit_tuiles_terre_cuite (images 2K réduites en 1K), teinté vers palette.TOIT_VIOLET.

Cache (blend/textures/<nom>/, non versionné, régénérable) : les PNG finaux et `cle.txt`. La clé est le SHA-256 de
la source .blend, des réglages, du code de ce module, de pbr.py et de cuisson.py, et de la version de Blender. Si
la clé change ou qu'un fichier manque, tout est recalculé. Les images sont TOUJOURS relues depuis les PNG du cache
(même après un calcul) : l'export ne voit donc jamais de différence entre une exécution qui cuit et une qui lit.
"""

import hashlib
import json
import math
import os
import time

import bpy
import numpy as np

import cuisson
import outils
import palette
import pbr

ICI = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(ICI, "..", ".."))
SOURCES = os.path.join(ASSETS, "sources", "materiaux")
CACHE = os.path.join(ASSETS, "blend", "textures")

TAILLE_TEXTURE = 1024
REPETITION_M = 3.0
DENSITE_PX_M = TAILLE_TEXTURE / REPETITION_M
UV_REPETE, UV_AO = "REPETE", "AO"            # TEXCOORD_0, TEXCOORD_1 (ordre des couches = ordre d'export)
CARTES_EXPORTEES = ("couleur", "normale", "rugosite")

# Réglages de chaque matériau (entrent dans la clé du cache).
REGLAGES = {
    "mur_briques": {
        "fichier": "mur_briques_peintes/mur_briques_peintes_procedural.blend",
        "materiau": "Proceural Painted Brick Wall",
        "teinte": palette.MUR_BLANC_CASSE,
        # 13 briques × 40 rangs par répétition de 3 m : pas 23,08 × 7,50 cm, brique ≈ 22,1 × 6,5 cm, joint ≈ 1 cm
        "briques": {"par_rang": 13, "rangs": 40},
        "mortier_facteur": 0.72,
        "vague": {"echelle_p": 0.45, "periodes": 4, "distorsion": 30.0, "detail": 9.0},
        "echantillons": 8,
    },
    "toit_tuiles": {
        "fichier": "toit_tuiles_terre_cuite/toit_tuiles_terre_cuite_2k.blend",
        "materiau": "Roof",
        "teinte": palette.TOIT_VIOLET,
        "images": {"couleur": "roof_BaseColor.jpg", "normale": "roof_Normal.jpg",
                   "rugosite": "roof_Roughness.jpg", "hauteur": "roof_Displacement.jpg"},
    },
}
# Contrôles de la teinte (C09) : le détail doit survivre.
SEUIL_CORRELATION_CLARTE = 0.98
SEUIL_ECART_JOINTS = 0.05
SEUIL_PIXELS_ECRETES = 0.01

erreur = outils.erreur


# ====================================================================== sources

def ajouter_source(fichier, nom_materiau):
    """Ajoute (append) un matériau depuis sources/materiaux/ (sans add-on) ; images empaquetées exigées."""
    chemin = os.path.join(SOURCES, fichier)
    if not os.path.exists(chemin):
        erreur(f"source absente : {chemin}")
    with bpy.data.libraries.load(chemin, link=False) as (src, dst):
        if nom_materiau not in src.materials:
            erreur(f"{nom_materiau} absent de {fichier} : {list(src.materials)}")
        dst.materials = [nom_materiau]
    m = dst.materials[0]
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image is not None and not n.image.packed_file:
            erreur(f"image non empaquetée dans {fichier} : {n.image.filepath}")
    print(f"[source] « {m.name} » ajouté depuis sources/materiaux/{fichier}")
    return m


def _sha256_fichier(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def cle_cache(nom):
    r = REGLAGES[nom]
    h = hashlib.sha256()
    h.update(_sha256_fichier(os.path.join(SOURCES, r["fichier"])).encode())
    h.update(json.dumps(r, sort_keys=True).encode())
    h.update(json.dumps([TAILLE_TEXTURE, REPETITION_M]).encode())
    for module in ("materiaux.py", "pbr.py", "cuisson.py"):
        h.update(_sha256_fichier(os.path.join(ICI, module)).encode())
    h.update(bpy.app.version_string.encode())
    return h.hexdigest()


# ====================================================================== nœuds (repris de C09)

def prise(prises, identifiant):
    """Prise d'un nœud par identifiant : le nœud Mix a plusieurs prises « A » (réel, vecteur, couleur)."""
    return next(s for s in prises if s.identifier == identifiant)


class Graphe:
    """Petit utilitaire pour ajouter des nœuds Math à un arbre de nœuds (C09)."""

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


def rendre_mur_periodique(g, r):
    """Rend le groupe de nœuds du mur périodique sur REPETITION_M (C09, détail dans c09_test.py) : bruits en 4D
    sur un tore plat, briques à l'échelle du mètre avec un nombre entier par répétition, teinte par brique
    recalculée modulo, vague « Damages 2 » recomposée ; sorties Rugosite, Hauteur, Mortier ajoutées."""
    L = REPETITION_M
    G = Graphe(g)
    N = g.nodes
    brique = N["Brick Texture"]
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
        for lien in list(noeud.inputs["Vector"].links):
            g.links.remove(lien)
        G.lier(tore.outputs["Vector"], noeud.inputs["Vector"])
        G.lier(w4, noeud.inputs["W"])

    for nom in ("Noise Texture", "Noise Texture.001", "Voronoi Texture", "White Noise Texture"):
        en_4d(N[nom])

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
    for lien in list(brique.inputs["Vector"].links):
        g.links.remove(lien)
    G.lier(vec_brique, brique.inputs["Vector"])

    par_rang, rangs = r["briques"]["par_rang"], r["briques"]["rangs"]
    largeur, hauteur_rang = L / par_rang, L / rangs
    for entree, valeur in (("Scale", 1.0), ("Brick Width", largeur), ("Row Height", hauteur_rang)):
        for lien in list(brique.inputs[entree].links):
            g.links.remove(lien)
        brique.inputs[entree].default_value = valeur
    lien_mortier = brique.inputs["Mortar Size"].links[0]
    G.lier(G.math("MULTIPLY", lien_mortier.from_socket, r["mortier_facteur"]), brique.inputs["Mortar Size"])

    sv = G.noeud("ShaderNodeSeparateXYZ")
    G.lier(vec_brique, sv.inputs["Vector"])
    rang = G.math("FLOOR", G.math("DIVIDE", sv.outputs["Y"], hauteur_rang))
    pair = G.math("SUBTRACT", 1.0, G.math("FLOORED_MODULO", rang, 2.0))
    decal = G.math("MULTIPLY", pair, 0.5 * largeur)
    colonne = G.math("FLOOR", G.math("DIVIDE", G.math("ADD", sv.outputs["X"], decal), largeur))
    indice = G.math("MULTIPLY_ADD", G.math("FLOORED_MODULO", rang, float(rangs)),
                    float(par_rang), G.math("FLOORED_MODULO", colonne, float(par_rang)))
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
    for lien in list(brique.outputs["Color"].links):
        G.lier(prise(couleur_finale.outputs, "Result_Color"), lien.to_socket)

    vague = N["Wave Texture"]
    v = r["vague"]
    echelle_detail = vague.inputs["Detail Scale"].links[0].from_socket
    bruit = G.noeud("ShaderNodeTexNoise", noise_dimensions="4D", noise_type="FBM", normalize=True)
    bruit.inputs["Detail"].default_value = v["detail"]
    bruit.inputs["Lacunarity"].default_value = 2.0
    bruit.inputs["Distortion"].default_value = 0.0
    G.lier(echelle_detail, bruit.inputs["Roughness"])
    G.lier(G.math("MULTIPLY", echelle_detail, v["echelle_p"]), bruit.inputs["Scale"])
    G.lier(tore.outputs["Vector"], bruit.inputs["Vector"])
    G.lier(w4, bruit.inputs["W"])
    perturbation = G.math("MULTIPLY", G.math("MULTIPLY_ADD", bruit.outputs["Fac"], 2.0, -1.0), v["distorsion"])
    n_vague = G.math("MULTIPLY_ADD", phi, float(v["periodes"]), perturbation)
    profil = G.math("MULTIPLY_ADD", G.math("SINE", G.math("SUBTRACT", n_vague, math.pi / 2)), 0.5, 0.5)
    rampe = N["Color Ramp.003"]
    G.lier(profil, rampe.inputs["Fac"])
    g.nodes.remove(vague)

    for nom in ("Rugosite", "Hauteur", "Mortier"):
        if nom not in [i.name for i in g.interface.items_tree]:
            g.interface.new_socket(nom, in_out="OUTPUT", socket_type="NodeSocketFloat")
    sortie = next(n for n in g.nodes if n.type == "GROUP_OUTPUT")
    G.lier(N["Displacement"].inputs["Height"].links[0].from_socket, sortie.inputs["Hauteur"])
    G.lier(brique.outputs["Fac"], sortie.inputs["Mortier"])
    bsdf = next(n for n in g.nodes if n.type == "BSDF_PRINCIPLED")
    G.lier(bsdf.inputs["Roughness"].links[0].from_socket, sortie.inputs["Rugosite"])


def plan_carre(nom, col, repetitions=1, cote=REPETITION_M):
    """Plan carré de `cote` m, coin en (0, 0, 0), UV de 0 à `repetitions` (couche REPETE) : support de cuisson."""
    me = bpy.data.meshes.new(nom)
    me.from_pydata([(0, 0, 0), (cote, 0, 0), (cote, cote, 0), (0, cote, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name=UV_REPETE)
    for i, (u, v) in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[i].uv = (u * repetitions, v * repetitions)
    obj = bpy.data.objects.new(nom, me)
    col.objects.link(obj)
    return obj


# ====================================================================== fabrication

def _cuire_mur(nom):
    """Cuisson Cycles du mur procédural (3 passes, C09) -> tableaux numpy (couleur sRGB, normale, rugosité,
    hauteur, mortier)."""
    r = REGLAGES[nom]
    source = ajouter_source(r["fichier"], r["materiau"])
    m = source.copy()
    m.name = f"CUISSON_{nom}"
    m.displacement_method = "BUMP"
    groupe = next(n for n in m.node_tree.nodes if n.type == "GROUP")
    groupe.node_tree = groupe.node_tree.copy()
    rendre_mur_periodique(groupe.node_tree, r)
    nt = m.node_tree
    sortie = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    lien_surface = sortie.inputs["Surface"].links[0].from_socket

    col = outils.collection("CUISSON_TEXTURES")
    plan = plan_carre(f"CUISSON_plan_{nom}", col)
    plan.data.materials.append(m)
    cible = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = cible
    emission = nt.nodes.new("ShaderNodeEmission")
    cuisson.regler_cycles(bpy.context.scene, r["echantillons"])
    lien_relief = sortie.inputs["Displacement"].links[0].from_socket
    paquet = nt.nodes.new("ShaderNodeCombineColor")
    for entree, sortie_groupe in (("Red", "Rugosite"), ("Green", "Hauteur"), ("Blue", "Mortier")):
        nt.links.new(groupe.outputs[sortie_groupe], paquet.inputs[entree])
    nt.links.new(paquet.outputs["Color"], emission.inputs["Color"])
    # Seule la collection de cuisson est rendue (la scène de l'appelant peut contenir d'autres objets).
    caches = [c for c in bpy.context.scene.collection.children if c is not col and not c.hide_render]
    for c in caches:
        c.hide_render = True
    passes = [
        ("couleur", False, "DIFFUSE", {"pass_filter": {"COLOR"}}, False),
        ("paquet", True, "EMIT", {}, False),
        ("normale", True, "NORMAL", {"normal_space": "TANGENT", "normal_r": "POS_X", "normal_g": "POS_Y",
                                     "normal_b": "POS_Z"}, True),
    ]
    px = {}
    for cle, non_couleur, type_, options, relief in passes:
        img = cuisson.image(f"CUISSON_{nom}_{cle}", TAILLE_TEXTURE, non_couleur)
        cible.image = img
        if type_ == "EMIT":
            nt.links.new(emission.outputs["Emission"], sortie.inputs["Surface"])
        else:
            nt.links.new(lien_surface, sortie.inputs["Surface"])
        if relief:
            nt.links.new(lien_relief, sortie.inputs["Displacement"])
        else:
            for lien in list(sortie.inputs["Displacement"].links):
                nt.links.remove(lien)
        t0 = time.time()
        cuisson.cuire([plan], type_, **options)
        print(f"[cuisson] {nom} {cle} ({type_}) : {time.time() - t0:.0f} s")
        px[cle] = pbr.lire_pixels(img)
        bpy.data.images.remove(img)
    for c in caches:
        c.hide_render = False
    paquet_px = px.pop("paquet")
    for i, cle in enumerate(("rugosite", "hauteur", "mortier")):
        canal = paquet_px[:, :, i]
        px[cle] = np.dstack([canal, canal, canal])
    bpy.data.objects.remove(plan)
    bpy.data.materials.remove(m)
    bpy.data.materials.remove(source)
    outils.vider_collection("CUISSON_TEXTURES")
    return {k: v[:, :, :3] for k, v in px.items()}


def _lire_toit(nom):
    """Images 2K de la source réduites en 1K (moyenne 2 × 2 exacte, sans couture), en numpy (C09)."""
    r = REGLAGES[nom]
    m = ajouter_source(r["fichier"], r["materiau"])
    images = {n.image.name: n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image}
    for cle, fichier in r["images"].items():
        if fichier not in images:
            erreur(f"image {fichier} absente de {r['materiau']} : {sorted(images)}")
    src = {k: pbr.lire_pixels(images[v]) for k, v in r["images"].items()}
    for k, p in src.items():
        if p.shape[:2] != (2 * TAILLE_TEXTURE, 2 * TAILLE_TEXTURE):
            erreur(f"{nom} {k} : {p.shape[1]}×{p.shape[0]}, attendu {2 * TAILLE_TEXTURE}²")
    px = {"couleur": pbr.reduire_2x(src["couleur"], "srgb"), "normale": pbr.reduire_2x(src["normale"], "normale"),
          "rugosite": pbr.reduire_2x(src["rugosite"], "lineaire"),
          "hauteur": pbr.reduire_2x(src["hauteur"], "lineaire")}
    for img in images.values():
        bpy.data.images.remove(img)
    bpy.data.materials.remove(m)
    return px


def teinter(nom, px):
    """Teinte la couleur vers la moyenne visée (OKLab, C09) et contrôle que le détail survit (variations,
    joints, écrêtage). Renvoie la couleur teintée et les mesures."""
    r = REGLAGES[nom]
    couleur = px["couleur"]
    teinte, infos = pbr.teinter_vers(couleur, r["teinte"])
    lin_avant, srgb_avant = pbr.moyenne_couleur(couleur)
    lin_apres, srgb_apres = pbr.moyenne_couleur(teinte)
    j_avant, j_apres = pbr.contraste_joints(couleur, px["hauteur"]), pbr.contraste_joints(teinte, px["hauteur"])
    print(f"[teinte] {nom} : moyenne avant {lin_avant} (linéaire) / {srgb_avant} (valeurs sRGB) -> après "
          f"{lin_apres} / {srgb_apres} · cible {r['teinte']} · écart OKLab {infos['ecart_oklab']:.4f}")
    print(f"[teinte] {nom} : corrélation des clartés {infos['correlation_clarte']:.4f} · contraste relatif "
          f"{infos['contraste_relatif_avant']:.3f} -> {infos['contraste_relatif_apres']:.3f} · écart de chroma "
          f"moyen {infos['ecart_chroma_avant']:.4f} -> {infos['ecart_chroma_apres']:.4f} · pixels écrêtés "
          f"{infos['pixels_ecretes']:.2%} · contraste des joints (joints / briques) {j_avant:.3f} -> {j_apres:.3f}")
    if (infos["correlation_clarte"] < SEUIL_CORRELATION_CLARTE or abs(j_apres - j_avant) > SEUIL_ECART_JOINTS
            or infos["pixels_ecretes"] > SEUIL_PIXELS_ECRETES):
        erreur(f"la teinte de {nom} abîme le détail (voir les lignes [teinte])")
    infos.update({"moyenne_lineaire": lin_apres, "moyenne_srgb": srgb_apres, "moyenne_avant": lin_avant,
                  "joints_avant": j_avant, "joints_apres": j_apres})
    return teinte, infos


def _controler(nom, px):
    cr, cg, conv = pbr.convention_normale(px["normale"], px["hauteur"])
    print(f"[controle] {nom} normale : corrélation R {cr:+.2f} G {cg:+.2f} -> {conv}")
    if conv != "OpenGL":
        erreur(f"normale de {nom} {conv} (OpenGL attendu)")
    for cle in CARTES_EXPORTEES:
        rx, ry = pbr.indice_raccord(px[cle])
        print(f"[raccord] {nom} {cle} : indice x {rx:.2f} · y {ry:.2f}")
        if max(rx, ry) > 1.3:
            erreur(f"couture probable sur {nom} {cle} (indice {max(rx, ry):.2f})")
    if "mortier" in px:
        r = REGLAGES[nom]
        mortier, hauteur = px["mortier"][:, :, 0], px["hauteur"][:, :, 0]
        joints, briques = mortier > 0.25, mortier < 0.02
        creux = float(hauteur[joints].mean() - hauteur[briques].mean())
        a = float(joints.mean())
        lb, hb = REPETITION_M / r["briques"]["par_rang"], REPETITION_M / r["briques"]["rangs"]
        j = ((lb + hb) - math.sqrt((lb + hb) ** 2 - 4 * a * lb * hb)) / 2
        print(f"[controle] {nom} : joints − briques (hauteur) {creux:+.4f} · joint ≈ {j * 100:.2f} cm · brique ≈ "
              f"{(lb - j) * 100:.1f} × {(hb - j) * 100:.1f} cm · {r['briques']['par_rang']} × "
              f"{r['briques']['rangs']} par répétition de {REPETITION_M:g} m")
        if creux >= 0:
            erreur(f"joints de {nom} pas en creux")


def _ecrire_png(dossier, nom_fichier, px, non_couleur):
    img = cuisson.image("TMP_ecriture", TAILLE_TEXTURE, non_couleur)
    pbr.ecrire_pixels(img, px)
    cuisson.enregistrer(img, dossier, nom_fichier)
    bpy.data.images.remove(img)


def textures(nom):
    """Textures répétables finales du matériau `nom`, relues depuis le cache (calculées si besoin).
    Renvoie {"couleur", "normale", "rugosite", "hauteur", (+ "mortier")} -> images Blender."""
    if nom not in REGLAGES:
        erreur(f"matériau inconnu : {nom}")
    dossier = os.path.join(CACHE, nom)
    cles = list(CARTES_EXPORTEES) + ["hauteur"] + (["mortier"] if "briques" in REGLAGES[nom] else [])
    cle = cle_cache(nom)
    fichier_cle = os.path.join(dossier, "cle.txt")
    present = os.path.exists(fichier_cle) and open(fichier_cle).read().strip() == cle and all(
        os.path.exists(os.path.join(dossier, f"{nom}_{k}.png")) for k in cles)
    if present:
        print(f"[cache] {nom} : textures lues dans blend/textures/{nom}/ (clé {cle[:12]})")
    else:
        print(f"[cache] {nom} : calcul (clé {cle[:12]})")
        px = _cuire_mur(nom) if "briques" in REGLAGES[nom] else _lire_toit(nom)
        px["couleur_source"] = px["couleur"]
        px["couleur"], _ = teinter(nom, px)
        _controler(nom, px)
        os.makedirs(dossier, exist_ok=True)
        for k in cles + ["couleur_source"]:
            _ecrire_png(dossier, f"{nom}_{k}.png", px[k], non_couleur=k not in ("couleur", "couleur_source"))
        with open(fichier_cle, "w") as f:
            f.write(cle + "\n")
    res = {}
    for k in cles:
        img = bpy.data.images.load(os.path.join(dossier, f"{nom}_{k}.png"), check_existing=False)
        img.name = f"{nom}_{k}"
        img.colorspace_settings.name = "sRGB" if k == "couleur" else "Non-Color"
        res[k] = img
    lin, srgb = pbr.moyenne_couleur(pbr.lire_pixels(res["couleur"]))
    print(f"COULEUR {nom} : moyenne {lin} (linéaire, = mipmap du GPU) / {srgb} (valeurs sRGB) · cible "
          f"{REGLAGES[nom]['teinte']}")
    return res


# ====================================================================== matériaux finaux

def groupe_gltf():
    """Groupe « glTF Material Output » reconnu par l'exporteur : son entrée Occlusion donne l'occlusionTexture."""
    ng = bpy.data.node_groups.get("glTF Material Output")
    if ng is None:
        ng = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        ng.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        ng.interface.new_socket("Thickness", in_out="INPUT", socket_type="NodeSocketFloat")
        ng.nodes.new("NodeGroupInput")
    return ng


def pbr_materiau(nom, textures=None, couleur=None, rugosite=0.8, image_ao=None):
    """Principled BSDF standard (exporté en PBR glTF métal/rugosité ; jamais d'unlit, ni toon, ni contour) :
    couleur, rugosité (canal G) et normale (tangente, OpenGL) sur la couche REPETE ; ou couleur unie (hex sRGB) et
    rugosité constante. AO (canal R) sur la couche AO si `image_ao`. Faces arrière masquées (doubleSided false)."""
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
        for cle in CARTES_EXPORTEES:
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


def materiau_emissif(nom, couleur, intensite, rugosite=0.4):
    """Matériau émissif (bande LED, A00b) : Principled BSDF dont l'émission (couleur hex sRGB × intensité) est
    exportée en glTF comme emissiveFactor (+ KHR_materials_emissive_strength au-delà de 1). Reste un matériau PBR
    standard (pas d'unlit) ; l'application règle l'intensité selon l'ambiance (extras du nœud `__led`)."""
    m = pbr_materiau(nom, couleur=couleur, rugosite=rugosite)
    bsdf = m.node_tree.nodes["BSDF"]
    bsdf.inputs["Emission Color"].default_value = palette.hex_vers_lineaire(couleur)
    bsdf.inputs["Emission Strength"].default_value = intensite
    return m


def avec_ao(m, image_ao, suffixe):
    """Copie du matériau `m` avec l'AO propre à un objet (un matériau par objet et par matériau de base)."""
    copie = m.copy()
    copie.name = f"{m.name}{suffixe}"
    nt = copie.node_tree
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
    return copie
