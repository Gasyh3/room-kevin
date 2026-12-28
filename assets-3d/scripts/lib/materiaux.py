"""Matériaux PBR du décor (A00) : sources sans add-on, textures répétables à densité fixe, teinte, cache.

Méthode de C09 (docs/rapports/C09.md §4), reprise ici sous forme de bibliothèque. Le code de C09 est RECOPIÉ et
paramétré, pas déplacé : scripts/c09_test.py garde le sien (ses GLB restent identiques, SHA-256 comparés en A00).

Textures répétables (TEXCOORD_0, couche UV « REPETE ») : 1024 px pour REPETITION_M = 3 m, soit 341,3 px/m, pour
les murs, sols et toits. Cartes : couleur de base (sRGB), normale tangente OpenGL (+X +Y +Z), rugosité (canal G),
hauteur et masque de mortier (contrôles seulement, jamais exportés). Aucune lumière n'est cuite.

Matériaux disponibles (`textures(nom)`) :
  - "mur_briques" : mur_briques_peintes (procédural rendu périodique, cuit), teinté vers palette.MUR_BLANC_CASSE ;
  - "toit_tuiles" : toit_tuiles_terre_cuite (images 2K réduites en 1K), teinté vers palette.TOIT_VIOLET ;
  - "sol_lames"   : lames de bois « procédural maison » (A01, numpy, aucune source téléchargée), réglages de
                    maison.json (style_coupe.sol), teintées vers la couleur du sol (#A8754A) ;
  - "mur_briques_exterieur" : VARIANTE de "mur_briques" (A00c) : même source, même cuisson (les cartes cuites de
                    mur_briques sont relues dans son cache), seule la teinte change : maison.json, exterieur.mur.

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
import maison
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
    # A01 : lames de bois procédurales (aucune source : « procédural maison », sources/LICENCES.md). Les valeurs
    # validées par Kévin (largeur, longueurs, sens, variation, joints, teinte, rugosité) viennent de maison.json ;
    # ici, seulement le dessin du bois (fil et veines : bruits périodiques, longueurs de corrélation en m et
    # amplitudes relatives de la clarté) et la graine.
    # A00c : murs extérieurs, variante teintée du mur en briques (même cuisson). Couleur : maison.json
    # (exterieur.mur).
    maison.donnees()["exterieur"]["mur"]["materiau"]: {
        "variante_de": "mur_briques",
        "teinte": maison.donnees()["exterieur"]["mur"]["couleur"],
    },
    "sol_lames": {
        "procedural": "sol_lames (A01, numpy)",
        "teinte": maison.style()["sol"]["couleur"],
        "rugosite": maison.style()["sol"]["rugosite"],
        "lames": {k: v for k, v in maison.style()["sol"]["lames"].items() if k != "description"},
        "fil": {"long_m": 0.25, "large_m": 0.0012, "clarte": 0.035, "rugosite": 0.04, "relief_m": 0.00008},
        "veines": {"long_m": 0.9, "large_m": 0.010, "clarte": 0.05},
        "taches": {"long_m": 0.15, "large_m": 0.04, "clarte": 0.025},
        "chroma_lame": 0.05,
        "joint_clarte": 0.5,
        "joint_chroma": 0.3,
        "joint_rugosite": 0.85,
        # Bords des lames arrondis sur 4 mm (≈ 1,4 px) : en 1,5 mm, le relief des joints de bout (seul relief selon
        # X) était effacé par la compression WebP de la normale (A01, essais au rapport).
        "arrondi_m": 0.004,
        "arrondi_profondeur_m": 0.0005,
        "graine": 101,
        "surechantillonnage": 2,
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
    if "fichier" in r:
        h.update(_sha256_fichier(os.path.join(SOURCES, r["fichier"])).encode())
    if "variante_de" in r:                          # variante : la clé suit celle des cartes de base
        h.update(cle_cache(r["variante_de"]).encode())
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


# ====================================================================== A01 : lames de bois procédurales

def lames_plan(nom):
    """Calepinage d'une répétition de REPETITION_M (m) à partir des réglages de maison.json :
      - rangs : nombre entier de rangs par répétition, le plus proche de la largeur demandée ;
      - lames par rang : le plus petit nombre entier k tel que k × longueur_max ≥ répétition et
        k × longueur_min ≤ répétition (lames les plus longues possibles) ;
      - longueurs possibles d'une lame : [max(lmin, L − (k−1) lmax), min(lmax, L − (k−1) lmin)].
    Renvoie un dictionnaire (rangs, largeur, par_rang, longueur effective min et max)."""
    lm = REGLAGES[nom]["lames"]
    L = REPETITION_M
    rangs = max(1, round(L / lm["largeur"]))
    k = math.ceil(L / lm["longueur_max"] - 1e-9)
    if k * lm["longueur_min"] > L + 1e-9:
        erreur(f"{nom} : aucune longueur de lame entre {lm['longueur_min']} et {lm['longueur_max']} m ne pave "
               f"{L:g} m avec un nombre entier de lames")
    lo = max(lm["longueur_min"], L - (k - 1) * lm["longueur_max"])
    hi = min(lm["longueur_max"], L - (k - 1) * lm["longueur_min"])
    return {"rangs": rangs, "largeur": L / rangs, "par_rang": k, "lmin": lo, "lmax": hi}


def lames_resume(nom):
    """Lignes du journal (LAMES) : calcul du nombre entier de rangs, de lames et de motifs par répétition."""
    lm = REGLAGES[nom]["lames"]
    pl = lames_plan(nom)
    L = REPETITION_M
    return [
        f"{nom} : répétition {L:g} m ({TAILLE_TEXTURE} px, {DENSITE_PX_M:.1f} px/m), sens {lm['sens']}",
        f"{nom} : largeur demandée {lm['largeur']:g} m -> {L:g} / {lm['largeur']:g} = {L / lm['largeur']:.3f} rangs, "
        f"arrondi à {pl['rangs']} rangs entiers -> largeur {pl['largeur'] * 100:.2f} cm "
        f"({pl['largeur'] * DENSITE_PX_M:.2f} px) ; {pl['rangs']} × {pl['largeur']:.6f} = "
        f"{pl['rangs'] * pl['largeur']:.6f} m",
        f"{nom} : longueurs demandées {lm['longueur_min']:g} à {lm['longueur_max']:g} m -> {pl['par_rang']} lames "
        f"entières par rang et par répétition (somme = {L:g} m), longueurs possibles {pl['lmin']:g} à "
        f"{pl['lmax']:g} m",
        f"{nom} : {pl['rangs']} rangs × {pl['par_rang']} lames = {pl['rangs'] * pl['par_rang']} lames par "
        f"répétition de {L:g} m × {L:g} m ; fil, veines et taches : bruits filtrés en fréquence sur la grille "
        f"périodique de la répétition (1 motif par répétition, raccord exact)",
    ]


def _bruit_periodique(rng, n, taille_m, long_m, large_m):
    """Bruit gaussien périodique sur la répétition (n × n px pour taille_m) : bruit blanc filtré dans le domaine
    des fréquences par une gaussienne anisotrope (longueur de corrélation long_m selon u = X, large_m selon v = Y).
    Une FFT est périodique par nature : aucune couture. Normalisé (moyenne 0, écart-type 1)."""
    blanc = rng.standard_normal((n, n))
    f = np.fft.rfft2(blanc)
    fv = np.fft.fftfreq(n, d=taille_m / n)[:, None]       # cycles par mètre, lignes = v (Y)
    fu = np.fft.rfftfreq(n, d=taille_m / n)[None, :]      # colonnes = u (X)
    g = np.exp(-2.0 * np.pi ** 2 * ((fu * long_m) ** 2 + (fv * large_m) ** 2))
    b = np.fft.irfft2(f * g, s=(n, n))
    return (b - b.mean()) / max(b.std(), 1e-12)


def _fabriquer_lames(nom):
    """Lames de bois procédurales (A01) en numpy, calculées à `suréchantillonnage` × la taille finale puis réduites
    par moyennes 2 × 2 (pbr.reduire_2x : bords adoucis, raccord exact). Repère de la texture = UV REPETE : u le
    long de X (est-ouest, longueur des lames), v le long de Y (largeur), ligne 0 en bas (v = 0).
    Couleur : clarté et chroma OKLab autour de la couleur visée, variation par lame (± variation_clarte), fil,
    veines et taches ; joints fins plus sombres. Hauteur (m) : joints en creux de profondeur_joint, bords des lames
    légèrement arrondis, relief du fil. Normale OpenGL tirée de la hauteur (différences centrées, périodiques).
    Rugosité : base de maison.json, fil, joints plus mats. Renvoie {couleur, normale, rugosite, hauteur}."""
    r = REGLAGES[nom]
    lm = r["lames"]
    pl = lames_plan(nom)
    L = REPETITION_M
    ech = r["surechantillonnage"]
    n = TAILLE_TEXTURE * ech
    p = L / n
    rng = np.random.default_rng(outils.GRAINE + r["graine"])
    # Calepinage : par rang, un premier joint o (aléatoire) puis des lames de longueurs tirées dans [lmin, lmax],
    # la dernière fermant la répétition ; joints de deux rangs voisins (le dernier et le premier compris) écartés
    # d'au moins decalage_min.
    def ecart(a, b):
        d = abs(a - b) % L
        return min(d, L - d)
    rangs = []
    for i in range(pl["rangs"]):
        for _ in range(10000):
            o = float(rng.uniform(0.0, L))
            longueurs = [float(rng.uniform(pl["lmin"], pl["lmax"])) for _ in range(pl["par_rang"] - 1)]
            reste = L - sum(longueurs)
            if not pl["lmin"] - 1e-9 <= reste <= pl["lmax"] + 1e-9:
                continue
            joints = [o]
            for lg in longueurs:
                joints.append((joints[-1] + lg) % L)
            voisins = [rangs[-1]] if rangs else []
            if i == pl["rangs"] - 1:
                voisins.append(rangs[0])
            if all(ecart(a, b) >= lm["decalage_min"] for v in voisins for a in joints for b in v["joints"]):
                rangs.append({"joints": joints, "longueurs": longueurs + [reste]})
                break
        else:
            erreur(f"{nom} : calepinage impossible (rang {i}, décalage minimal {lm['decalage_min']} m)")
    centres = (np.arange(n) + 0.5) * p
    u = centres[None, :].repeat(n, 0)                      # X
    v = centres[:, None].repeat(n, 1)                      # Y
    w = pl["largeur"]
    # Rangs décalés d'une demi-largeur : le bord de la texture (v = 0) passe au milieu d'une lame, pas dans un
    # joint (sinon les deux flancs du joint se font face au raccord et faussent l'indice de raccord, cf. C09).
    vd = (v + w / 2) % L
    rang = np.minimum((vd // w).astype(int), pl["rangs"] - 1)
    dy = np.minimum(vd - rang * w, (rang + 1) * w - vd)     # distance au joint long le plus proche
    joints = np.array([rg["joints"] for rg in rangs])       # (rangs, par_rang)
    jr = joints[rang]                                       # (n, n, par_rang)
    rel = (u[:, :, None] - jr) % L
    dx = np.minimum(rel, L - rel).min(axis=2)               # distance au joint de bout le plus proche
    rel0 = (u - jr[:, :, 0]) % L                            # position depuis le premier joint du rang
    debuts = np.array([[0.0] + list(np.cumsum(rg["longueurs"])[:-1]) for rg in rangs])
    lame_dans_rang = (rel0[:, :, None] >= debuts[rang]).sum(axis=2) - 1
    lame = rang * pl["par_rang"] + lame_dans_rang          # identifiant de lame, périodique
    nb = pl["rangs"] * pl["par_rang"]
    d = np.minimum(dx, dy)
    demi = lm["joint"] / 2
    joint = np.clip((demi + p / 2 - d) / p, 0.0, 1.0)      # couverture du joint (antialiasée)
    arr = np.clip(1.0 - (d - demi) / r["arrondi_m"], 0.0, 1.0) * (d > demi)
    # Bruits périodiques ; chaque lame lit le bruit décalé d'un nombre entier de pixels (raccord conservé).
    champs = {k: _bruit_periodique(rng, n, L, r[k]["long_m"], r[k]["large_m"]) for k in ("fil", "veines", "taches")}
    decal = rng.integers(0, n, size=(nb, 2))
    iv = (np.arange(n)[:, None] + decal[lame, 0]) % n
    iu = (np.arange(n)[None, :] + decal[lame, 1]) % n
    fil, veines, taches = (champs[k][iv, iu] for k in ("fil", "veines", "taches"))
    clarte_lame = rng.uniform(-lm["variation_clarte"], lm["variation_clarte"], nb)
    chroma_lame = rng.uniform(-r["chroma_lame"], r["chroma_lame"], nb)
    cible = pbr.lineaire_vers_oklab(pbr.srgb_vers_lineaire(pbr.hex_vers_srgb(r["teinte"])))
    facteur = (1 + clarte_lame[lame]) * (1 + r["fil"]["clarte"] * fil + r["veines"]["clarte"] * np.tanh(veines)
                                         + r["taches"]["clarte"] * taches)
    facteur *= 1 - r["joint_clarte"] * joint
    lab = np.empty((n, n, 3))
    lab[:, :, 0] = cible[0] * facteur
    ch = (1 + chroma_lame[lame]) * (1 - r["joint_chroma"] * joint)
    lab[:, :, 1] = cible[1] * ch
    lab[:, :, 2] = cible[2] * ch
    lin = np.clip(pbr.oklab_vers_lineaire(lab.reshape(-1, 3)).reshape(n, n, 3), 0.0, 1.0)
    couleur = pbr.lineaire_vers_srgb(lin)
    hauteur = -lm["profondeur_joint"] * (d <= demi) - r["arrondi_profondeur_m"] * arr ** 2         + r["fil"]["relief_m"] * fil
    dhdu = (np.roll(hauteur, -1, axis=1) - np.roll(hauteur, 1, axis=1)) / (2 * p)
    dhdv = (np.roll(hauteur, -1, axis=0) - np.roll(hauteur, 1, axis=0)) / (2 * p)
    nrm = np.dstack([-dhdu, -dhdv, np.ones_like(dhdu)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    rug = np.clip(r["rugosite"] + r["fil"]["rugosite"] * fil, 0.0, 1.0)
    rug = rug + (r["joint_rugosite"] - rug) * joint
    hmin, hmax = float(hauteur.min()), float(hauteur.max())
    h01 = (hauteur - hmin) / (hmax - hmin)
    px = {"couleur": couleur, "normale": nrm * 0.5 + 0.5, "rugosite": np.dstack([rug] * 3),
          "hauteur": np.dstack([h01] * 3)}
    modes = {"couleur": "srgb", "normale": "normale", "rugosite": "lineaire", "hauteur": "lineaire"}
    for _ in range(int(math.log2(ech))):
        px = {k: pbr.reduire_2x(v, modes[k]) for k, v in px.items()}
    # Clarté moyenne de chaque lame dans la texture finale, hors joints et bords arrondis (bloc d'ech × ech px
    # entièrement dans la lame) : variation réelle d'une lame à l'autre.
    plein = ((joint == 0) & (arr == 0)).reshape(TAILLE_TEXTURE, ech, TAILLE_TEXTURE, ech).all(axis=(1, 3))
    ids = lame[::ech, ::ech][plein]
    lab_f = pbr.lineaire_vers_oklab(pbr.srgb_vers_lineaire(px["couleur"].reshape(-1, 3)))[:, 0]
    l_lame = np.bincount(ids, weights=lab_f[plein.ravel()], minlength=nb) / np.maximum(np.bincount(ids, minlength=nb), 1)
    ecarts_lames = l_lame / l_lame.mean() - 1
    # Contrôles du calepinage (lignes [controle]) : sommes exactes, décalages, clarté par lame.
    sommes = [sum(rg["longueurs"]) for rg in rangs]
    toutes = [lg for rg in rangs for lg in rg["longueurs"]]
    dec = min(ecart(a, b) for i in range(len(rangs)) for a in rangs[i]["joints"]
              for b in rangs[(i + 1) % len(rangs)]["joints"])
    print(f"[controle] {nom} : {pl['rangs']} rangs × {pl['par_rang']} lames = {nb} lames par répétition ; somme des "
          f"longueurs par rang {min(sommes):.6f} … {max(sommes):.6f} m (= {L:g}) ; longueurs {min(toutes):.3f} … "
          f"{max(toutes):.3f} m ; décalage minimal des joints entre rangs voisins {dec:.3f} m "
          f"(consigne {lm['decalage_min']:g}) ; joint {lm['joint'] * 1000:.1f} mm, creux "
          f"{lm['profondeur_joint'] * 1000:.1f} mm")
    print(f"[controle] {nom} : clarté OKLab moyenne par lame (hors joints, avant calage) : écart à la moyenne "
          f"{ecarts_lames.min():+.1%} … {ecarts_lames.max():+.1%}, écart-type {ecarts_lames.std():.1%} "
          f"(tirage ± {lm['variation_clarte']:.0%})")
    return px


def _controler(nom, px):
    cr, cg, conv = pbr.convention_normale(px["normale"], px["hauteur"])
    print(f"[controle] {nom} normale : corrélation R {cr:+.2f} G {cg:+.2f} -> {conv}")
    if conv != "OpenGL":
        erreur(f"normale de {nom} {conv} (OpenGL attendu)")
    for cle in _cartes_exportees(nom):
        if REGLAGES[nom].get("unique"):      # A02 : image propre à un objet (tapis), pas de raccord
            break
        rx, ry = pbr.indice_raccord(px[cle])
        print(f"[raccord] {nom} {cle} : indice x {rx:.2f} · y {ry:.2f}")
        if max(rx, ry) > 1.3:
            erreur(f"couture probable sur {nom} {cle} (indice {max(rx, ry):.2f})")
    if "mortier" in px:
        r = REGLAGES[REGLAGES[nom].get("variante_de", nom)]       # une variante garde les briques de sa base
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
    h, w = px.shape[:2]
    if (w, h) == (TAILLE_TEXTURE, TAILLE_TEXTURE):
        img = cuisson.image("TMP_ecriture", TAILLE_TEXTURE, non_couleur)
    else:                                    # A02 : textures des meubles (512 px, tapis rectangulaire)
        ancienne = bpy.data.images.get("TMP_ecriture")
        if ancienne is not None:
            bpy.data.images.remove(ancienne)
        img = bpy.data.images.new("TMP_ecriture", w, h, alpha=False, float_buffer=False)
        img.colorspace_settings.name = "Non-Color" if non_couleur else "sRGB"
    pbr.ecrire_pixels(img, px)
    cuisson.enregistrer(img, dossier, nom_fichier)
    bpy.data.images.remove(img)


def _cartes_exportees(nom):
    """Cartes exportées d'un matériau : couleur, normale, rugosité ; A02 : sous-ensemble déclaré (`cartes`)."""
    return list(REGLAGES[nom].get("cartes", CARTES_EXPORTEES))


def _cartes(nom):
    base = REGLAGES[nom].get("variante_de", nom)
    return _cartes_exportees(nom) + ["hauteur"] + (["mortier"] if "briques" in REGLAGES[base] else [])


def _lire_variante(nom):
    """Cartes non teintées d'une variante : celles de son matériau de base, relues dans son cache (cuit si besoin) ;
    la couleur est la source cuite AVANT teinte (couleur_source)."""
    base = REGLAGES[nom]["variante_de"]
    dossier = _assurer_cache(base)
    px = {}
    for k in _cartes(nom):
        fichier = f"{base}_{'couleur_source' if k == 'couleur' else k}.png"
        img = bpy.data.images.load(os.path.join(dossier, fichier), check_existing=False)
        img.colorspace_settings.name = "Non-Color"          # valeurs encodées telles quelles
        px[k] = pbr.lire_pixels(img)[:, :, :3]
        bpy.data.images.remove(img)
    print(f"[cache] {nom} : variante de {base}, cartes relues dans blend/textures/{base}/")
    return px


def _assurer_cache(nom):
    """Calcule les PNG finaux du matériau `nom` dans blend/textures/<nom>/ s'ils manquent ou si la clé a changé.
    Renvoie le dossier."""
    dossier = os.path.join(CACHE, nom)
    cles = _cartes(nom)
    cle = cle_cache(nom)
    fichier_cle = os.path.join(dossier, "cle.txt")
    present = os.path.exists(fichier_cle) and open(fichier_cle).read().strip() == cle and all(
        os.path.exists(os.path.join(dossier, f"{nom}_{k}.png")) for k in cles)
    if present:
        print(f"[cache] {nom} : textures lues dans blend/textures/{nom}/ (clé {cle[:12]})")
    else:
        print(f"[cache] {nom} : calcul (clé {cle[:12]})")
        if "fabrique" in REGLAGES[nom]:
            px = _FABRIQUES[REGLAGES[nom]["fabrique"]](nom)
        elif "variante_de" in REGLAGES[nom]:
            px = _lire_variante(nom)
        elif "lames" in REGLAGES[nom]:
            px = _fabriquer_lames(nom)
        elif "briques" in REGLAGES[nom]:
            px = _cuire_mur(nom)
        else:
            px = _lire_toit(nom)
        px["couleur_source"] = px["couleur"]
        if not REGLAGES[nom].get("sans_teinte"):   # A02 : le tapis est dessiné directement dans ses couleurs
            px["couleur"], _ = teinter(nom, px)
        _controler(nom, px)
        os.makedirs(dossier, exist_ok=True)
        for k in cles + ["couleur_source"]:
            _ecrire_png(dossier, f"{nom}_{k}.png", px[k], non_couleur=k not in ("couleur", "couleur_source"))
        with open(fichier_cle, "w") as f:
            f.write(cle + "\n")
    return dossier


def textures(nom):
    """Textures répétables finales du matériau `nom`, relues depuis le cache (calculées si besoin).
    Renvoie {"couleur", "normale", "rugosite", "hauteur", (+ "mortier")} -> images Blender."""
    if nom not in REGLAGES:
        erreur(f"matériau inconnu : {nom}")
    dossier = _assurer_cache(nom)
    cles = _cartes(nom)
    res = {}
    for k in cles:
        img = bpy.data.images.load(os.path.join(dossier, f"{nom}_{k}.png"), check_existing=False)
        img.name = f"{nom}_{k}"
        img.colorspace_settings.name = "sRGB" if k == "couleur" else "Non-Color"
        res[k] = img
    lin, srgb = pbr.moyenne_couleur(pbr.lire_pixels(res["couleur"]))
    print(f"COULEUR {nom} : moyenne {lin} (linéaire, = mipmap du GPU) / {srgb} (valeurs sRGB) · cible "
          f"{REGLAGES[nom].get('teinte', 'aucune (couleurs dessinées : ' + ', '.join(REGLAGES[nom].get('couleurs', {}).values()) + ')')}")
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
            if cle not in textures:      # A02 : matériau sans carte de rugosité ou de normale (valeur constante)
                continue
            t = nt.nodes.new("ShaderNodeTexImage")
            t.name = cle.upper()
            t.image = textures[cle]
            nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
            noeuds[cle] = t
        nt.links.new(noeuds["couleur"].outputs["Color"], bsdf.inputs["Base Color"])
        if "rugosite" in noeuds:
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(noeuds["rugosite"].outputs["Color"], sep.inputs["Color"])
            nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        else:
            bsdf.inputs["Roughness"].default_value = rugosite
        if "normale" in noeuds:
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


def materiau_vitre(nom, couleur, alpha, rugosite):
    """Vitre (A01) : Principled BSDF standard, couleur claire (hex sRGB), alpha < 1 en mélange (exporté en glTF
    `alphaMode` BLEND), rugosité faible, métal 0 ; pas de transmission (pas de KHR_materials_transmission), pas
    d'AO, une seule face (doubleSided false : seule la face tournée vers la pièce est vue)."""
    m = pbr_materiau(nom, couleur=couleur, rugosite=rugosite)
    m.node_tree.nodes["BSDF"].inputs["Alpha"].default_value = alpha
    m.surface_render_method = "BLENDED"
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


# ====================================================================== A02 : matériaux procéduraux des meubles
# « Procédural maison » (numpy, aucune source téléchargée : sources/LICENCES.md). Couleurs et rugosités de
# maison.json (style_meubles.materiaux) ; répétition et taille d'image des meubles (style_meubles : 1,5 m pour
# 512 px, soit la même densité de 341,3 px/m que les murs et le sol) ; ici, seulement le dessin (bruits : longueurs
# de corrélation en m, amplitudes relatives de la clarté, relief en m) et les graines.

_SM = maison.donnees()["style_meubles"]
_MM = _SM["materiaux"]
REGLAGES.update({
    "bois_meuble": {
        "procedural": "bois_meuble (A02, numpy)", "fabrique": "bois",
        "teinte": _MM["bois_meuble"]["couleur"], "rugosite": _MM["bois_meuble"]["rugosite"],
        "repetition_m": _SM["repetition_m"], "taille_px": _SM["taille_texture"], "cartes": ["couleur"],
        # même dessin que sol_lames (fil, veines, taches), sans joints ; veines un peu plus marquées (bois foncé)
        "fil": {"long_m": 0.25, "large_m": 0.0012, "clarte": 0.04, "relief_m": 0.00008},
        "veines": {"long_m": 0.9, "large_m": 0.012, "clarte": 0.07},
        "taches": {"long_m": 0.15, "large_m": 0.04, "clarte": 0.03},
        "graine": 201, "surechantillonnage": 2,
    },
    "tissu": {
        "procedural": "tissu (A02, numpy)", "fabrique": "tissu",
        "teinte": _MM["tissu"]["couleur"], "rugosite": _MM["tissu"]["rugosite"],
        "repetition_m": _SM["repetition_m"], "taille_px": _SM["taille_texture"], "cartes": ["couleur", "normale"],
        "chine": {"long_m": 0.002, "large_m": 0.002, "clarte": 0.05},          # fibres de couleurs mêlées
        "chaine": {"long_m": 0.0015, "large_m": 0.10, "clarte": 0.02},        # fils irréguliers (selon v)
        "trame": {"long_m": 0.10, "large_m": 0.0015, "clarte": 0.025},        # fils irréguliers (selon u)
        "nuages": {"long_m": 0.12, "large_m": 0.12, "clarte": 0.02},          # usure, variations douces
        "bouclettes": {"long_m": 0.005, "large_m": 0.005, "relief_m": 0.0006},
        "graine": 202, "surechantillonnage": 2,
    },
})


REGLAGES["bois_clair"] = dict(                # A12 : dessin de bois_meuble, autre graine, veines plus discrètes
    REGLAGES["bois_meuble"], procedural="bois_clair (A12, numpy)", teinte=_MM["bois_clair"]["couleur"],
    rugosite=_MM["bois_clair"]["rugosite"], veines={"long_m": 0.9, "large_m": 0.012, "clarte": 0.045}, graine=204)


def reglage_tapis_rond(nom, dimensions):
    """A12 : réglages d'un tapis rond (image carrée, UV propres), comme `reglage_tapis`."""
    t = _MM["tapis_rond"]
    D = dimensions[0]
    n = int(round(D * DENSITE_PX_M / 4)) * 4
    REGLAGES[nom] = {
        "procedural": "tapis rond (A12, numpy)", "fabrique": "tapis_rond", "sans_teinte": True, "unique": True,
        "dimensions_m": [D, D], "taille_px": [n, n], "cartes": ["couleur", "normale"], "rugosite": t["rugosite"],
        "couleurs": {"fond": t["fond"], "motif": t["motif"], "bord": t["bord"]},
        "bord_largeur": t["bord_largeur"], "anneaux": [list(a) for a in t["anneaux"]],
        "laine": {"long_m": 0.003, "large_m": 0.003, "clarte": 0.06},
        "abrash": {"long_m": 0.6, "large_m": 0.03, "clarte": 0.03},
        "poils": {"long_m": 0.005, "large_m": 0.005, "relief_m": 0.0012},
        "creux_motif_m": 0.0015, "graine": 205, "surechantillonnage": 2,
    }
    return nom


def reglage_tapis(nom, dimensions):
    """Réglages d'un tapis (image unique, UV propres au tapis), enregistrés dans REGLAGES[nom] : dimensions du
    tapis (m) et motif de maison.json (style_meubles.materiaux.tapis). Taille de l'image : la densité des murs
    (341,3 px/m), arrondie à un multiple de 4 px (KTX2 plus tard)."""
    t = _MM["tapis"]
    L, P = dimensions[0], dimensions[1]
    REGLAGES[nom] = {
        "procedural": "tapis (A02, numpy)", "fabrique": "tapis", "sans_teinte": True, "unique": True,
        "dimensions_m": [L, P],
        "taille_px": [int(round(L * DENSITE_PX_M / 4)) * 4, int(round(P * DENSITE_PX_M / 4)) * 4],
        "cartes": ["couleur", "normale"], "rugosite": t["rugosite"],
        "couleurs": {"fond": t["fond"], "motif": t["motif"], "bord": t["bord"]},
        "bord_largeur": t["bord_largeur"], "filet_largeur": t["filet_largeur"], "filet_retrait": t["filet_retrait"],
        "trait_largeur": t["trait_largeur"], "losanges": list(t["losanges"]),
        "laine": {"long_m": 0.003, "large_m": 0.003, "clarte": 0.06},
        "abrash": {"long_m": 0.6, "large_m": 0.03, "clarte": 0.03},
        "poils": {"long_m": 0.005, "large_m": 0.005, "relief_m": 0.0012},
        "creux_motif_m": 0.0015,
        "graine": 203, "surechantillonnage": 2,
    }
    return nom


def _bruit_rect(rng, nu, nv, Lu, Lv, long_m, large_m):
    """Bruit gaussien normalisé sur une grille nv × nu couvrant Lu × Lv m (périodique : FFT ; long_m selon u)."""
    blanc = rng.standard_normal((nv, nu))
    f = np.fft.rfft2(blanc)
    fv = np.fft.fftfreq(nv, d=Lv / nv)[:, None]
    fu = np.fft.rfftfreq(nu, d=Lu / nu)[None, :]
    g = np.exp(-2.0 * np.pi ** 2 * ((fu * long_m) ** 2 + (fv * large_m) ** 2))
    b = np.fft.irfft2(f * g, s=(nv, nu))
    return (b - b.mean()) / max(b.std(), 1e-12)


def _normale_de(hauteur, pu, pv):
    """Normale tangente OpenGL tirée de la hauteur (différences centrées, périodiques), encodée dans [0, 1]."""
    dhdu = (np.roll(hauteur, -1, axis=1) - np.roll(hauteur, 1, axis=1)) / (2 * pu)
    dhdv = (np.roll(hauteur, -1, axis=0) - np.roll(hauteur, 1, axis=0)) / (2 * pv)
    nrm = np.dstack([-dhdu, -dhdv, np.ones_like(dhdu)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    return nrm * 0.5 + 0.5


def _assembler(r, lab, hauteur, rug, pu, pv):
    """Pixels finaux à partir de l'OKLab, de la hauteur (m) et de la rugosité, calculés à `surechantillonnage` ×
    la taille finale puis réduits par moyennes 2 × 2 (raccord exact sur une grille périodique)."""
    h, w = hauteur.shape
    lin = np.clip(pbr.oklab_vers_lineaire(lab.reshape(-1, 3)).reshape(h, w, 3), 0.0, 1.0)
    hmin, hmax = float(hauteur.min()), float(hauteur.max())
    px = {"couleur": pbr.lineaire_vers_srgb(lin), "normale": _normale_de(hauteur, pu, pv),
          "rugosite": np.dstack([rug] * 3), "hauteur": np.dstack([(hauteur - hmin) / max(hmax - hmin, 1e-12)] * 3)}
    modes = {"couleur": "srgb", "normale": "normale", "rugosite": "lineaire", "hauteur": "lineaire"}
    for _ in range(int(math.log2(r["surechantillonnage"]))):
        px = {k: pbr.reduire_2x(v, modes[k]) for k, v in px.items()}
    return px


def _lab_cible(hex_couleur):
    return pbr.lineaire_vers_oklab(pbr.srgb_vers_lineaire(pbr.hex_vers_srgb(hex_couleur)))


def _fabriquer_bois(nom):
    """Bois des meubles (A02) : fil, veines et taches de sol_lames, sans joints ni lames, sur une répétition de
    `repetition_m` ; u le long du fil."""
    r = REGLAGES[nom]
    L, n = r["repetition_m"], r["taille_px"] * r["surechantillonnage"]
    p = L / n
    rng = np.random.default_rng(outils.GRAINE + r["graine"])
    fil, veines, taches = (_bruit_rect(rng, n, n, L, L, r[k]["long_m"], r[k]["large_m"])
                           for k in ("fil", "veines", "taches"))
    cible = _lab_cible(r["teinte"])
    facteur = 1 + r["fil"]["clarte"] * fil + r["veines"]["clarte"] * np.tanh(veines) + r["taches"]["clarte"] * taches
    lab = np.empty((n, n, 3))
    lab[:, :, 0] = cible[0] * facteur
    lab[:, :, 1], lab[:, :, 2] = cible[1], cible[2]
    hauteur = r["fil"]["relief_m"] * fil
    px = _assembler(r, lab, hauteur, np.full((n, n), r["rugosite"]), p, p)
    print(f"[controle] {nom} : répétition {L:g} m, {r['taille_px']} px ({r['taille_px'] / L:.1f} px/m) ; fil, "
          f"veines, taches (bruits périodiques, raccord exact) ; carte exportée : couleur seule, rugosité "
          f"{r['rugosite']:g} constante")
    return px


def _fabriquer_tissu(nom):
    """Tissu uni (A02) : chiné fin, fils irréguliers de chaîne et de trame, nuages doux ; bouclettes en relief."""
    r = REGLAGES[nom]
    L, n = r["repetition_m"], r["taille_px"] * r["surechantillonnage"]
    p = L / n
    rng = np.random.default_rng(outils.GRAINE + r["graine"])
    b = {k: _bruit_rect(rng, n, n, L, L, r[k]["long_m"], r[k]["large_m"])
         for k in ("chine", "chaine", "trame", "nuages", "bouclettes")}
    cible = _lab_cible(r["teinte"])
    facteur = 1 + sum(r[k]["clarte"] * b[k] for k in ("chine", "chaine", "trame", "nuages"))
    lab = np.empty((n, n, 3))
    lab[:, :, 0] = cible[0] * facteur
    ch = 1 + 0.5 * r["chine"]["clarte"] * b["chine"]
    lab[:, :, 1], lab[:, :, 2] = cible[1] * ch, cible[2] * ch
    hauteur = r["bouclettes"]["relief_m"] * (np.tanh(b["bouclettes"]) + 0.3 * b["chaine"] + 0.3 * b["trame"])
    px = _assembler(r, lab, hauteur, np.full((n, n), r["rugosite"]), p, p)
    print(f"[controle] {nom} : répétition {L:g} m, {r['taille_px']} px ({r['taille_px'] / L:.1f} px/m) ; chiné, "
          f"chaîne, trame, nuages, bouclettes de {r['bouclettes']['long_m'] * 1000:g} mm "
          f"(relief {r['bouclettes']['relief_m'] * 1000:g} mm) ; rugosité {r['rugosite']:g} constante")
    return px


def _fabriquer_tapis(nom):
    """Tapis (A02), image unique couvrant tout le dessus : bord, filet en retrait, champ à treillis de losanges
    (nombre entier de losanges en longueur et en largeur), laine chinée, abrash (bandes de teinte selon la
    longueur), relief des poils et motif en léger creux. Couverture des traits antialiasée (pixel par pixel)."""
    r = REGLAGES[nom]
    (L, P), ech = r["dimensions_m"], r["surechantillonnage"]
    nu, nv = r["taille_px"][0] * ech, r["taille_px"][1] * ech
    pu, pv = L / nu, P / nv
    rng = np.random.default_rng(outils.GRAINE + r["graine"])
    x = ((np.arange(nu) + 0.5) * pu)[None, :].repeat(nv, 0)
    y = ((np.arange(nv) + 0.5) * pv)[:, None].repeat(nu, 1)
    p = (pu + pv) / 2
    d = np.minimum(np.minimum(x, L - x), np.minimum(y, P - y))            # distance au bord du tapis

    def bande(a, b):                                                         # couverture de a <= d < b
        return np.clip((d - a) / p + 0.5, 0, 1) * np.clip((b - d) / p + 0.5, 0, 1)
    bw, fr, fw = r["bord_largeur"], r["filet_retrait"], r["filet_largeur"]
    bord = np.clip((bw - d) / p + 0.5, 0, 1)
    filet = bande(bw + fr, bw + fr + fw)
    marge = bw + 2 * fr + fw                                                  # bord du champ
    nx, ny = r["losanges"]
    ax, ay = (L - 2 * marge) / nx, (P - 2 * marge) / ny
    s = (x - marge) / ax + (y - marge) / ay
    t = (x - marge) / ax - (y - marge) / ay
    grad = math.sqrt(1 / ax ** 2 + 1 / ay ** 2)                               # |∇s| = |∇t| (1/m)
    tw = r["trait_largeur"]
    dist_s = np.abs(s - np.round(s)) / grad
    dist_t = np.abs(t - np.round(t)) / grad
    trait = np.maximum(np.clip((tw / 2 - dist_s) / p + 0.5, 0, 1), np.clip((tw / 2 - dist_t) / p + 0.5, 0, 1))
    champ = np.clip((d - marge) / p + 0.5, 0, 1)
    motif = np.maximum(filet, trait * champ)
    labs = {k: _lab_cible(v) for k, v in r["couleurs"].items()}
    lab = (bord[:, :, None] * labs["bord"] + (1 - bord)[:, :, None] * (
        motif[:, :, None] * labs["motif"] + (1 - motif)[:, :, None] * labs["fond"]))
    laine = _bruit_rect(rng, nu, nv, L, P, r["laine"]["long_m"], r["laine"]["large_m"])
    abrash = _bruit_rect(rng, nu, nv, L, P, r["abrash"]["long_m"], r["abrash"]["large_m"])
    poils = _bruit_rect(rng, nu, nv, L, P, r["poils"]["long_m"], r["poils"]["large_m"])
    lab[:, :, 0] *= 1 + r["laine"]["clarte"] * laine + r["abrash"]["clarte"] * abrash
    hauteur = r["poils"]["relief_m"] * np.tanh(poils) - r["creux_motif_m"] * motif
    px = _assembler(r, lab, hauteur, np.full((nv, nu), r["rugosite"]), pu, pv)
    print(f"[controle] {nom} : {L:g} × {P:g} m, image {r['taille_px'][0]} × {r['taille_px'][1]} px "
          f"({r['taille_px'][0] / L:.1f} × {r['taille_px'][1] / P:.1f} px/m) ; bord {bw * 100:g} cm, filet "
          f"{fw * 100:g} cm à {fr * 100:g} cm du bord, champ {L - 2 * marge:.3f} × {P - 2 * marge:.3f} m, "
          f"{nx} × {ny} losanges de {ax:.3f} × {ay:.3f} m, traits de {tw * 100:g} cm")
    part = {k: float(v.mean()) for k, v in (("bord", bord), ("motif", (1 - bord) * motif),
                                            ("fond", (1 - bord) * (1 - motif)))}
    print(f"[controle] {nom} : part de la surface : bord {part['bord']:.1%}, motif {part['motif']:.1%}, fond "
          f"{part['fond']:.1%}")
    return px


def _fabriquer_tapis_rond(nom):
    """Tapis rond (A12) : bord, anneaux concentriques, laine chinée et relief du tapis du salon ; hors du disque, le bord."""
    r = REGLAGES[nom]
    (D, _), n = r["dimensions_m"], r["taille_px"][0] * r["surechantillonnage"]
    p = D / n
    rng = np.random.default_rng(outils.GRAINE + r["graine"])
    c = (np.arange(n) + 0.5) * p - D / 2
    d = np.hypot(c[None, :], c[:, None])
    bord = np.clip((d - (D / 2 - r["bord_largeur"])) / p + 0.5, 0, 1)
    motif = np.zeros((n, n))
    for r0, l in r["anneaux"]:
        motif = np.maximum(motif, np.clip((d - r0) / p + 0.5, 0, 1) * np.clip((r0 + l - d) / p + 0.5, 0, 1))
    labs = {k: _lab_cible(v) for k, v in r["couleurs"].items()}
    lab = (bord[:, :, None] * labs["bord"] + (1 - bord)[:, :, None] * (
        motif[:, :, None] * labs["motif"] + (1 - motif)[:, :, None] * labs["fond"]))
    laine, abrash, poils = (_bruit_rect(rng, n, n, D, D, r[k]["long_m"], r[k]["large_m"]) for k in ("laine", "abrash", "poils"))
    lab[:, :, 0] *= 1 + r["laine"]["clarte"] * laine + r["abrash"]["clarte"] * abrash
    hauteur = r["poils"]["relief_m"] * np.tanh(poils) - r["creux_motif_m"] * motif
    px = _assembler(r, lab, hauteur, np.full((n, n), r["rugosite"]), p, p)
    print(f"[controle] {nom} : Ø {D:g} m, image {r['taille_px'][0]} px ({r['taille_px'][0] / D:.1f} px/m) ; bord "
          f"{r['bord_largeur'] * 100:g} cm, {len(r['anneaux'])} anneaux")
    return px


_FABRIQUES = {"bois": _fabriquer_bois, "tissu": _fabriquer_tissu, "tapis": _fabriquer_tapis,
              "tapis_rond": _fabriquer_tapis_rond}
