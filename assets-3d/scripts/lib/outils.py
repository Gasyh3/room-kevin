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
