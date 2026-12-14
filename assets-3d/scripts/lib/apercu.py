"""Aperçus Eevee (CONVENTIONS §8), repris de C09 et généralisés.

- PNG RGB 8 bits, compression maximale, ≤ 600 Ko (ERREUR au-delà) ;
- AUCUNE métadonnée variable (Date, RenderTime… : tous les `use_stamp*` coupés), donc même SHA-256 d'une
  exécution à l'autre ;
- vue AgX (comme la page de l'application), ciel vu par la caméra séparé de l'éclairage d'ambiance neutre ;
- caméra orthographique isométrique (au sud-est, comme la caméra intérieure) ou de dessus, cadrée
  automatiquement sur les objets visés.
"""

import math
import os

import bpy
from mathutils import Euler, Vector

import outils
import palette

TAILLE = (1280, 800)
TAILLE_MAX_PNG = 600 * 1000
ROTATION_ISO = (54.736, 0.0, 45.0)    # isométrique vraie, caméra côté +X / −Y (sud-est), comme maison.json
ROTATION_DESSUS = (0.0, 0.0, 0.0)


def eevee(scene):
    items = {i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    for nom in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        if nom in items:
            scene.render.engine = nom
            return
    outils.erreur("Eevee introuvable")


def regler_rendu(scene, taille=TAILLE, echantillons=32):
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
    for nom in dir(r):                     # pas de métadonnées variables (leçon C09)
        if nom.startswith("use_stamp"):
            setattr(r, nom, False)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "None"
    try:
        scene.eevee.taa_render_samples = echantillons
    except AttributeError:
        pass


def monde(scene, ciel="#9FD3F0", ambiance="#E8EEF5", force=0.45):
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


def soleil(nom, col, energie=4.5, rotation_deg=(50.0, 0.0, 25.0), couleur=(1.0, 0.97, 0.92)):
    """Soleil (aperçus seulement : jamais exporté, jamais cuit). Par défaut il vient du sud-est, comme en C09."""
    o = bpy.data.objects.get(nom)
    if o is None:
        o = bpy.data.objects.new(nom, bpy.data.lights.new(nom, "SUN"))
        col.objects.link(o)
    o.data.energy = energie
    o.data.color = couleur
    o.data.angle = math.radians(1.0)
    o.rotation_euler = Euler([math.radians(a) for a in rotation_deg], "XYZ")
    return o


def camera(nom, col, rotation_deg=ROTATION_ISO):
    o = bpy.data.objects.get(nom)
    if o is None:
        cd = bpy.data.cameras.new(nom)
        cd.type = "ORTHO"
        o = bpy.data.objects.new(nom, cd)
        col.objects.link(o)
    o.rotation_euler = Euler([math.radians(a) for a in rotation_deg], "XYZ")
    return o


def cadrer(cam, objets, taille=TAILLE, marge=1.08, coupe_z=None):
    """Cadre la caméra orthographique sur les boîtes englobantes des objets. `coupe_z` (vue de dessus) : la
    caméra est posée à cette altitude, tout ce qui est au-dessus est derrière elle (coupe horizontale de plan)."""
    bpy.context.view_layer.update()        # boîtes des textes (FONT) à jour avant la mesure
    rot = cam.rotation_euler.to_matrix()
    droite, haut, avant = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0)), rot @ Vector((0, 0, -1))
    pts = [o.matrix_world @ Vector(c) for o in objets for c in o.bound_box]
    us, vs, ws = [p.dot(droite) for p in pts], [p.dot(haut) for p in pts], [p.dot(avant) for p in pts]
    cam.data.ortho_scale = max(max(us) - min(us), (max(vs) - min(vs)) * taille[0] / taille[1]) * marge
    centre = droite * (min(us) + max(us)) / 2 + haut * (min(vs) + max(vs)) / 2
    if coupe_z is None:
        cam.location = centre + avant * (min(ws) - 10)
        cam.data.clip_start = 0.1
        cam.data.clip_end = max(ws) - min(ws) + 20
    else:
        cam.location = Vector((centre.x, centre.y, coupe_z))
        cam.data.clip_start = 0.001
        cam.data.clip_end = coupe_z + 50.0     # voit jusqu'au niveau du dessous (escalier par la trémie)


def rendre(scene, cam, chemin, visibles):
    """Rend la scène depuis `cam` en ne montrant que les objets de `visibles`, lampes comprises (les autres :
    hide_render, rétabli après le rendu)."""
    visibles = set(visibles)
    etat = {o: o.hide_render for o in scene.objects}
    for o in scene.objects:
        o.hide_render = o not in visibles
    scene.camera = cam
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    scene.render.filepath = chemin
    bpy.ops.render.render(write_still=True)
    for o, h in etat.items():
        o.hide_render = h
    taille = os.path.getsize(chemin)
    print(f"[apercu] {os.path.basename(os.path.dirname(chemin))}/{os.path.basename(chemin)} ({taille} octets)")
    if taille > TAILLE_MAX_PNG:
        outils.erreur(f"aperçu trop lourd : {chemin} {taille} > {TAILLE_MAX_PNG}")
    return chemin
