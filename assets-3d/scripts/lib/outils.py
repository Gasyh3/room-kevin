"""Outils communs Blender (C04).

Repris et réduits de ~/yonkotech/school_gestion/assets-3d/scripts/lib/outils.py (même méthode) :
collections, lissage, application des modificateurs, comptage des triangles, sauvegarde.
Différence : le script C04 repart toujours d'une scène vide (`nouvelle_scene`), ce qui le rend idempotent
sans avoir à nettoyer ses propres collections.
"""

import math
import os
import random

import bpy

GRAINE = 20261213  # graine fixe de tout aléatoire


def graine(decalage=0):
    return random.Random(GRAINE + decalage)


def nouvelle_scene():
    """Scène vide, unités métriques (1 unité = 1 m)."""
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    return sc


def sauvegarder(chemin):
    chemin = os.path.abspath(chemin)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=chemin, compress=False)
    print(f"[outils] sauvegardé : {chemin}")


def collection(nom, parent=None):
    col = bpy.data.collections.get(nom) or bpy.data.collections.new(nom)
    parent_col = parent or bpy.context.scene.collection
    if col.name not in parent_col.children:
        parent_col.children.link(col)
    return col


def objets_de(col):
    col = bpy.data.collections.get(col) if isinstance(col, str) else col
    res = list(col.objects)
    for enfant in col.children:
        res += objets_de(enfant)
    return res


def lisser(objet, angle_deg=30.0):
    me = objet.data
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(angle_deg))
    return objet


def selectionner(objets, actif=None):
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    for o in objets:
        o.hide_set(False)
        o.select_set(True)
    vl.objects.active = actif or (objets[0] if objets else None)


def appliquer_modificateurs(objets):
    """Applique les modificateurs (maillage évalué), sans opérateur."""
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objets:
        if o.type != "MESH" or not o.modifiers:
            continue
        ev = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
        ancien, nom = o.data, o.data.name
        o.modifiers.clear()
        o.data = me
        if ancien.users == 0:
            bpy.data.meshes.remove(ancien)
        me.name = nom


def triangles(objets):
    dg = bpy.context.evaluated_depsgraph_get()
    total = 0
    for o in objets:
        if o.type != "MESH":
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        total += len(me.loop_triangles)
        ev.to_mesh_clear()
    return total


# ====================================================================== A00 (ajouts, rien de C04 n'a changé)
# Fonctions communes de la chaîne A00 et suivantes. Ajoutées à la fin du module pour ne rien changer à ce que
# c04_test.py et c09_test.py utilisent déjà (leurs GLB restent identiques, SHA-256 comparés en A00).

def erreur(msg):
    """Affiche « ERREUR … » (repéré par les scripts shell) et arrête le script avec le code 1."""
    print(f"ERREUR {msg}")
    raise SystemExit(1)


def vider_collection(nom):
    """Supprime une collection, ses sous-collections et leurs objets (et les maillages devenus orphelins).
    Chaque script ne vide que SES collections : il peut être relancé sans toucher au reste du fichier."""
    col = bpy.data.collections.get(nom)
    if col is None:
        return 0
    objets = objets_de(col)
    maillages = {o.data for o in objets if o.type == "MESH"}
    for o in objets:
        bpy.data.objects.remove(o, do_unlink=True)
    for me in maillages:
        if me.users == 0:
            bpy.data.meshes.remove(me)

    def supprimer(c):
        for enfant in list(c.children):
            supprimer(enfant)
        bpy.data.collections.remove(c)

    supprimer(col)
    return len(objets)


def boite(nom, mini, maxi, col, chanfrein=0.01, faces_omises=(), materiau=None):
    """Pavé aligné sur les axes, de `mini` à `maxi` (coordonnées de la maison : l'objet reste à l'origine,
    transformation identité, comme tout objet de structure). `chanfrein` > 0 : Bevel d'un segment, limite à 30°,
    appliqué tout de suite (0 = arêtes vives, règle des structures : CONVENTIONS §5).
    `faces_omises` : faces à ne pas créer, parmi "-x", "+x", "-y", "+y", "-z", "+z" (faces jamais vues)."""
    import bmesh
    me = bpy.data.meshes.new(nom)
    bm = bmesh.new()
    x0, y0, z0 = mini
    x1, y1, z1 = maxi
    if not (x1 > x0 and y1 > y0 and z1 > z0):
        raise ValueError(f"boîte {nom} vide : {mini} -> {maxi}")
    v = [bm.verts.new(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                   (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    faces = {"-z": (0, 3, 2, 1), "+z": (4, 5, 6, 7), "-y": (0, 1, 5, 4), "+y": (2, 3, 7, 6),
             "-x": (3, 0, 4, 7), "+x": (1, 2, 6, 5)}
    for cle, idx in faces.items():
        if cle not in faces_omises:
            bm.faces.new([v[i] for i in idx])
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(nom, me)
    col.objects.link(obj)
    if materiau is not None:
        me.materials.append(materiau)
    if chanfrein > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = chanfrein
        mod.segments = 1
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(30)
        mod.harden_normals = False
        mod.use_clamp_overlap = True
        lisser(obj)
        appliquer_modificateurs([obj])
    return obj


def empty(nom, col, position=(0.0, 0.0, 0.0), rotation_deg=(0.0, 0.0, 0.0), proprietes=None, parent=None,
          affichage="PLAIN_AXES", taille=0.25):
    """Empty (nœud glTF sans maillage) : ancre, point de passage, lumière, cadrage, racine.
    `proprietes` : dictionnaire exporté en extras glTF (export_extras=True)."""
    from mathutils import Euler
    o = bpy.data.objects.new(nom, None)
    o.empty_display_type = affichage
    o.empty_display_size = taille
    o.location = position
    o.rotation_euler = Euler([math.radians(a) for a in rotation_deg], "XYZ")
    col.objects.link(o)
    if parent is not None:
        o.parent = parent
    for k, v in (proprietes or {}).items():
        o[k] = v
    return o


def compter_triangles(objets, budget=None, libelle="triangles"):
    """Compte les triangles (maillages évalués) ; avec `budget`, affiche ERREUR et arrête en cas de dépassement."""
    if isinstance(objets, (str, bpy.types.Collection)):
        objets = objets_de(objets)
    total = triangles(objets)
    if budget is None:
        print(f"TRIANGLES {libelle} : {total}")
    else:
        print(f"TRIANGLES {libelle} : {total} / budget {budget}")
        if total > budget:
            erreur(f"{libelle} : {total} triangles > budget {budget}")
    return total


def fusionner(objets, nom):
    """Fusionne des maillages en un seul objet `nom` (opérateur Join : matériaux et indices de faces gardés).
    Les objets de structure sont tous à transformation identité : la fusion ne déplace rien."""
    objets = list(objets)
    actif = objets[0]
    selectionner(objets, actif)
    with bpy.context.temp_override(active_object=actif, object=actif, selected_objects=objets,
                                   selected_editable_objects=objets):
        bpy.ops.object.join()
    actif.name = nom
    actif.data.name = nom
    return actif
