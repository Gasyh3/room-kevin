"""Export glTF binaire BRUT (CONVENTIONS §9). L'optimisation (meshopt, quantification, WebP) est faite ensuite
par lib/optimiser.sh, appelé par reconstruire.sh.

Réglages (repris de C09) : +Y up, extras glTF (le contrat 3D ↔ application passe par les noms et les extras),
modificateurs appliqués, ni caméra ni lumière (les lumières sont des empties `__lumiere_*` : l'application les
crée), matériaux PBR exportés tels quels (Principled BSDF -> métal/rugosité), normales et UV exportées, pas de
tangentes (three les calcule), pas de couleurs de sommet, pas d'animation (l'application anime les `__anim_*`).
"""

import os

import bpy

import outils


def glb(chemin, objets, **options):
    """Exporte en .glb les objets donnés (liste d'objets ou nom de collection), dans la scène active seulement."""
    if isinstance(objets, (str, bpy.types.Collection)):
        objets = outils.objets_de(objets)
    objets = [o for o in objets if o.type not in {"CAMERA", "LIGHT"}]
    if not objets:
        outils.erreur(f"export {chemin} : aucun objet")
    racines = [o for o in objets if o.parent is None or o.parent not in objets]
    if len(racines) != 1:
        outils.erreur(f"export {chemin} : une seule racine attendue, trouvé {[o.name for o in racines]}")
    outils.selectionner(objets, racines[0])
    reglages = dict(
        export_format="GLB", use_selection=True, use_active_scene=True, export_yup=True,
        export_extras=True, export_apply=True, export_cameras=False, export_lights=False,
        export_materials="EXPORT", export_image_format="AUTO", export_texcoords=True, export_normals=True,
        export_tangents=False, export_vertex_color="NONE", export_animations=False,
    )
    reglages.update(options)
    chemin = os.path.abspath(chemin)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=chemin, **reglages)
    for o in objets:
        o.select_set(False)
    print(f"[export] {os.path.basename(chemin)} : {len(objets)} objets, {os.path.getsize(chemin)} octets")
    return chemin
