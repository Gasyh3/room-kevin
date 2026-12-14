"""Cuisson Cycles et UV de cuisson (C09), repris de scripts/c04_test.py et rendus paramétrables.

C04 n'importe PAS ce module (c04_test.py garde son propre code : ses GLB restent identiques, SHA-256 comparés en
C09). A00 pourra partir d'ici.

Règles du projet rappelées :
  - aucune lumière n'est cuite : couleur (passe DIFFUSE couleur seule), rugosité, normale et hauteur sont des
    propriétés de surface ; l'AO est une occlusion géométrique, sans lampe ;
  - Cycles sur CPU, graine 0, débruitage coupé : même résultat à chaque exécution.
"""

import math
import os

import bmesh
import bpy
import numpy as np

import outils
import pbr

AO_DEFAUT = {"distance": 1.0, "echantillons": 128, "plancher": 0.4, "flou": 2}
MARGE_CUISSON_PX = 8


def erreur(msg):
    print(f"ERREUR {msg}")
    raise SystemExit(1)


def regler_cycles(scene, echantillons, distance_ao=1.0):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = echantillons
    scene.cycles.seed = 0
    scene.cycles.use_denoising = False
    scene.render.bake.margin = MARGE_CUISSON_PX
    scene.render.bake.margin_type = "EXTEND"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("CUISSON_monde")
    scene.world.light_settings.distance = distance_ao


def image(nom, taille, non_couleur):
    """Image 8 bits par canal (comme les textures finales)."""
    img = bpy.data.images.get(nom)
    if img is not None:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(nom, taille, taille, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color" if non_couleur else "sRGB"
    return img


def enregistrer(img, dossier, nom_fichier):
    os.makedirs(dossier, exist_ok=True)
    chemin = os.path.join(dossier, nom_fichier)
    img.filepath_raw = chemin
    img.file_format = "PNG"
    img.save()
    return chemin


def cuire(objets, type_cuisson, **options):
    """bpy.ops.object.bake sur `objets` (cible : le nœud image ACTIF de chaque matériau)."""
    outils.selectionner(objets)
    with bpy.context.temp_override(selected_objects=objets, selected_editable_objects=objets,
                                   active_object=objets[0], object=objets[0]):
        bpy.ops.object.bake(type=type_cuisson, target="IMAGE_TEXTURES", use_clear=True,
                            margin=MARGE_CUISSON_PX, margin_type="EXTEND", save_mode="INTERNAL", **options)


# ------------------------------------------------------------------ UV

def uv_repetees(obj, nom, repetition_m):
    """Projection plane par face, en mètres / `repetition_m` (aucune déformation : densité de texels identique
    sur toutes les faces). v monte le long de la face (pente du toit, hauteur du mur) ; u = v × n, donc le repère
    (u, v, n) est direct sur chaque face : pas de texture en miroir (utile pour les cartes de normales)."""
    me = obj.data
    couche = me.uv_layers.new(name=nom)
    bm = bmesh.new()
    bm.from_mesh(me)
    uv = bm.loops.layers.uv[couche.name]
    from mathutils import Vector
    haut = Vector((0, 0, 1))
    for f in bm.faces:
        n = f.normal
        if abs(n.z) < 0.999:
            ev = (haut - haut.dot(n) * n).normalized()   # la verticale projetée dans le plan de la face
        else:
            ev = Vector((0, 1, 0))                       # face horizontale : v suit +Y
        eu = ev.cross(n).normalized()
        for lp in f.loops:
            p = lp.vert.co
            lp[uv].uv = (p.dot(eu) / repetition_m, p.dot(ev) / repetition_m)
    bm.to_mesh(me)
    bm.free()
    return me.uv_layers[nom]


def densite_texels(obj, nom_uv, taille_texture, aire_min=0.001):
    """Densité de texels (px/m) de chaque face de plus de `aire_min` m² : √(aire UV / aire 3D) × taille."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv[nom_uv]
    dens, aires = [], []
    for f in bm.faces:
        a3 = f.calc_area()
        if a3 < aire_min:
            continue
        pts = [lp[uvl].uv for lp in f.loops]
        a2 = 0.5 * abs(sum(pts[i].x * pts[i - 1].y - pts[i - 1].x * pts[i].y for i in range(len(pts))))
        dens.append(math.sqrt(a2 / a3) * taille_texture)
        aires.append(a3)
    bm.free()
    return np.array(dens), np.array(aires)


def uv_uniques(obj, nom, taille_texture, marge=0.01):
    """UV uniques (Smart UV Project, angle 15°, marge « Scaled »), contrôle [0, 1] et étirement (C04)."""
    me = obj.data
    couche = me.uv_layers.new(name=nom)
    me.uv_layers.active = couche
    outils.selectionner([obj])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(15), margin_method="SCALED", island_margin=marge,
                             area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    couche = me.uv_layers[nom]   # la référence d'avant le mode Édition n'est plus valide (leçon C04)
    co = np.empty(len(me.loops) * 2, dtype=np.float32)
    couche.data.foreach_get("uv", co)
    if co.min() < -1e-4 or co.max() > 1 + 1e-4:
        erreur(f"UV {nom} de {obj.name} hors de [0, 1] : {co.min():.4f} … {co.max():.4f}")
    dens, aires = densite_texels(obj, nom, taille_texture, aire_min=1e-6)
    med = float(np.median(dens))
    ecarts = np.abs((dens / med) ** 2 - 1)          # écart d'échelle en aire, comme C04
    grandes = aires >= 0.001
    ecart_grandes = float(ecarts[grandes].max())
    ecart_moyen = float((ecarts * aires).sum() / aires.sum())
    print(f"[uv] {obj.name} {nom} : {len(dens)} faces · densité médiane {med:.0f} px/m · écart d'échelle max "
          f"{ecarts.max():.1%} (faces > 10 cm² : {ecart_grandes:.1%}, moyenne pondérée {ecart_moyen:.2%})")
    if ecart_grandes > 0.05 or ecart_moyen > 0.01:
        erreur(f"UV {nom} de {obj.name} étirées ({ecart_grandes:.1%} / {ecart_moyen:.2%})")
    return couche


# ------------------------------------------------------------------ AO

def materiau_opaque_cible(nom, img):
    """Diffus blanc opaque avec nœud image cible actif. Leçon des projets frères et de C04 : une cuisson d'AO
    sur des matériaux transparents ou non éclairés donne AO = 1 partout ; on pose donc des opaques."""
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    sortie = nt.nodes.new("ShaderNodeOutputMaterial")
    diffus = nt.nodes.new("ShaderNodeBsdfDiffuse")
    nt.links.new(diffus.outputs["BSDF"], sortie.inputs["Surface"])
    cible = nt.nodes.new("ShaderNodeTexImage")
    cible.image = img
    nt.nodes.active = cible
    return m


def traiter_ao(img, plancher, flou):
    """Remappage plancher + (1 − plancher) × AO puis léger flou 3 × 3 (bruit de cuisson)."""
    px = pbr.lire_pixels(img)
    h, w = px.shape[:2]
    ao = px[:, :, 0]
    for _ in range(flou):
        p = np.pad(ao, 1, mode="edge")
        ao = sum(p[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9.0
    ao = plancher + (1.0 - plancher) * ao
    pbr.ecrire_pixels(img, np.dstack([ao, ao, ao]))
    return float(ao.min()), float(ao.mean())


def cuire_ao(objets, nom_uv, prefixe, dossier, taille, reglages=AO_DEFAUT):
    """AO des objets ensemble (ils s'occultent entre eux), un objet à la fois, dans la couche UV `nom_uv`.
    Les matériaux des objets sont remplacés pendant la cuisson par des opaques ; l'appelant pose les finaux."""
    regler_cycles(bpy.context.scene, reglages["echantillons"], reglages["distance"])
    images = {}
    for role, o in objets.items():
        o.data.uv_layers.active = o.data.uv_layers[nom_uv]
        img = image(f"{prefixe}_{role}_ao", taille, non_couleur=True)
        m = materiau_opaque_cible(f"CUISSON_ao_{role}", img)
        o.data.materials.clear()
        o.data.materials.append(m)
        images[role] = img
    for role, o in objets.items():
        cuire([o], "AO")
        mini, moy = traiter_ao(images[role], reglages["plancher"], reglages["flou"])
        chemin = enregistrer(images[role], dossier, f"{prefixe}_{role}_ao.png")
        print(f"[cuisson] AO {role} : min {mini:.3f} moyenne {moy:.3f} -> {os.path.basename(chemin)}")
        if mini > 0.95:
            erreur(f"AO {role} uniforme (min {mini:.3f}) : rayons non occultés ?")
    for o in objets.values():
        m = o.data.materials[0]
        o.data.materials.clear()
        bpy.data.materials.remove(m)
    return images


# ------------------------------------------------------------------ A00 (ajout ; rien de ce qui précède n'a changé)

def ao_objets(objets, nom_uv, prefixe, dossier, taille, reglages=AO_DEFAUT, collections_visibles=None):
    """AO propre à chaque objet (méthode de C09), pour des objets à PLUSIEURS matériaux.

    - Les objets s'occultent entre eux ; tout ce qui n'est pas dans `collections_visibles` (noms de collections
      de premier niveau) est masqué au rendu pendant la cuisson (une maquette posée au même endroit fausserait
      l'AO). Les zones de clic doivent être masquées par l'appelant (hide_render).
    - Chaque emplacement de matériau est remplacé, le temps de la cuisson, par un diffus blanc OPAQUE portant
      l'image cible (un matériau transparent ou « Is Camera Ray » donnerait AO = 1 partout) ; les matériaux
      d'origine sont remis ensuite, dans le même ordre (les indices de faces ne bougent pas).
    - Résultat traité (plancher, flou), écrit en PNG dans `dossier`, puis RELU depuis le PNG.
    Renvoie {rôle: image}."""
    scene = bpy.context.scene
    regler_cycles(scene, reglages["echantillons"], reglages["distance"])
    caches = []
    if collections_visibles is not None:
        for c in scene.collection.children:
            if c.name not in collections_visibles and not c.hide_render:
                c.hide_render = True
                caches.append(c)
    origine = {}
    images = {}
    for role, o in objets.items():
        o.data.uv_layers.active = o.data.uv_layers[nom_uv]
        img = image(f"{prefixe}_{role}_ao_cuisson", taille, non_couleur=True)
        m = materiau_opaque_cible(f"CUISSON_ao_{prefixe}_{role}", img)
        # Remplacement emplacement par emplacement : materials.clear() remettrait à 0 l'indice de matériau de
        # chaque face (piège rencontré en A00).
        origine[role] = list(o.data.materials)
        if not o.data.materials:
            o.data.materials.append(m)
        for i in range(len(o.data.materials)):
            o.data.materials[i] = m
        images[role] = img
    res = {}
    for role, o in objets.items():
        cuire([o], "AO")
        mini, moy = traiter_ao(images[role], reglages["plancher"], reglages["flou"])
        chemin = enregistrer(images[role], dossier, f"{prefixe}_{role}_ao.png")
        print(f"[cuisson] AO {prefixe} {role} : min {mini:.3f} moyenne {moy:.3f} -> {os.path.basename(chemin)}")
        if mini > 0.95:
            erreur(f"AO {prefixe} {role} uniforme (min {mini:.3f}) : rayons non occultés ?")
    for role, o in objets.items():
        m = o.data.materials[0]
        if origine[role]:
            for i, mo in enumerate(origine[role]):
                o.data.materials[i] = mo
        else:
            o.data.materials.pop()
        bpy.data.materials.remove(m)
        bpy.data.images.remove(images[role])
        img = bpy.data.images.load(os.path.join(dossier, f"{prefixe}_{role}_ao.png"), check_existing=False)
        img.name = f"{prefixe}_{role}_ao"
        img.colorspace_settings.name = "Non-Color"
        res[role] = img
    for c in caches:
        c.hide_render = False
    return res
