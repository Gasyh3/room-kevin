"""A12b — personnage assis à la chaise du bureau et variantes de cette chaise : aperçus, rien n'est exporté.

Relit export/brut/bureau.glb et export/brut/personnage.glb, joue le clip `lire` au point
d'approche (même recul qu'au fauteuil du salon) et rend à la caméra du bureau :
  apercus/a12b/avant.png             chaise d'A12 (variante `a12` de maison.json), vue de la pièce puis vue rapprochée
  apercus/a12b/assis_jour.png        chaise retenue, de jour ; assis_nuit.png : de nuit (lumières du GLB seulement)
  apercus/a12b/variantes_chaise.png  les variantes côte à côte, chiffres de controle/a12b_mesures.json (a12b_controle.py)
Les chaises des variantes sont construites par lib/meubles.py, sans AO ; la chaise retenue est celle du GLB.

Lancement, depuis la racine du dépôt, après a12b_controle.py :
  blender -b --factory-startup --python-exit-code 1 --python assets-3d/scripts/a12b_apercus.py [-- --avant]
--avant : seulement avant.png, avec la chaise du GLB tel qu'il est.
"""

import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "lib"))

import a05_personnage as a05  # noqa: E402
import a07_personnage as a07  # noqa: E402
import a08_personnage as a08  # noqa: E402
import apercu  # noqa: E402
import coupe  # noqa: E402
import maison  # noqa: E402
import materiaux  # noqa: E402
import meubles  # noqa: E402
import outils  # noqa: E402
import sieges  # noqa: E402

NOM = "bureau"
ASSETS = os.path.dirname(ICI)
APERCUS = os.path.join(ASSETS, "apercus", "a12b")
BRUT = os.path.join(ASSETS, "export", "brut")
MESURES = os.path.join(ASSETS, "controle", "a12b_mesures.json")
TMP = os.path.join(ASSETS, "blend", "a12b_tmp.png")
TAILLE_PIECE, TAILLE_PRES, TAILLE_VARIANTE = (640, 480), (480, 480), (440, 330)
CADRE_PRES, CADRE_VARIANTE = 2.0, 2.1       # hauteur visible, m
HAUTEUR_TITRE = 0.36                        # bandeau des variantes, m


def importer(chemin):
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=chemin)
    return [o for o in bpy.data.objects if o not in avant]


class Plateau:
    def __init__(self):
        self.arm, self.corps, self.actions = a08.importer_anime(os.path.join(BRUT, "personnage.glb"))
        self.arm.rotation_mode = "XYZ"
        self.scene, self.col = bpy.context.scene, outils.collection("APERCU_A12B")
        piece = importer(os.path.join(BRUT, f"{NOM}.glb"))
        coupe.ao_dans_couleur([o for o in piece if o.type == "MESH"])
        self.piece = [o for o in piece if o.type == "MESH" and "__zone_clic" not in o.name]
        self.chaise = next(o for o in self.piece if o.name == f"{NOM}__chaise")
        self.lampes = coupe.lampes_led({"vides": [o for o in piece if "__lumiere_led_" in o.name]}, self.col)
        self.energies = [lo.data.energy for lo in self.lampes]
        led = next(o for o in self.piece if o.name == f"{NOM}__led")
        self.led = [n.inputs["Emission Strength"] for m in led.data.materials for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]
        self.forces = [i.default_value for i in self.led]
        self.soleil = apercu.soleil("APERCU_soleil_iso", self.col)
        self.cam = apercu.camera("APERCU_camera", self.col)
        sm = maison.style_meubles()["materiaux"]
        self.mats = {k: materiaux.pbr_materiau(f"APERCU_{k}", couleur=sm[k]["couleur"], rugosite=sm[k]["rugosite"])
                     for k in ("metal_noir", "tissu_chaise")}

    def ambiance(self, nom):
        f = maison.led_intensite(NOM)[nom]
        for i, v in zip(self.led, self.forces):
            i.default_value = v * f
        for lo, e in zip(self.lampes, self.energies):
            lo.data.energy = e * f
        apercu.monde(self.scene, **({"ciel": "#0B0F1C", "ambiance": "#0B0F1C", "force": 0.02} if nom == "nuit" else {}))

    def construire_chaise(self, v):
        m, md, ps = sieges.variante(NOM, v)
        o = outils.fusionner([meubles._pave_maillage(f"APERCU_{v['cle']}_{p['cle']}", p, self.col, self.mats[p["mat"]]) for p in ps],
                             f"APERCU_chaise_{v['cle']}")
        o.location = (*m["position"], 0.0)
        o.rotation_euler = (0.0, 0.0, math.radians(m["rotation_deg"]))
        return o

    def asseoir(self, m, md, t=0.0):
        """Personnage posé au point d'approche du siège, image du clip `lire` ; renvoie ses objets visibles."""
        r = math.radians(m["rotation_deg"])
        f, pt = sieges.assise(m, md)
        recul = sieges.recul()
        a08.jouer(self.arm, self.actions, "lire", round(t * bpy.context.scene.render.fps))
        self.arm.matrix_world = Matrix.Translation((pt[0] + recul * f[0], pt[1] + recul * f[1], 0.0)) @ Matrix.Rotation(r, 4, "Z")
        bpy.context.view_layer.update()
        return [o for o in self.corps if not o.name.endswith("__manga_ferme")]

    def rendre(self, taille, visibles, cible=None, hauteur=None, nuit=False):
        apercu.regler_rendu(self.scene, taille=taille)
        coupe.camera_de(self.cam, maison.camera_piece(NOM), taille)
        bpy.context.view_layer.update()
        if cible is not None:
            r = self.cam.matrix_world.to_3x3()
            d = r.transposed() @ (Vector(cible) - self.cam.matrix_world.translation)
            self.cam.location = self.cam.location + r @ Vector((d.x, d.y, 0.0))
            self.cam.data.sensor_fit = "VERTICAL"
            self.cam.data.ortho_scale = hauteur
            bpy.context.view_layer.update()
        apercu.rendre(self.scene, self.cam, TMP, visibles + self.lampes + ([] if nuit else [self.soleil]))
        return a05.lire01(TMP)

    def assis(self, nom, chaise, m, md, nuit=False):
        """Vue de la pièce et vue rapprochée, côte à côte."""
        self.ambiance("nuit" if nuit else "jour")
        vis = self.asseoir(m, md) + [chaise] + [o for o in self.piece if o is not self.chaise]
        cible = (m["position"][0], m["position"][1], 0.72)
        a05.coller(os.path.join(APERCUS, nom), [self.rendre(TAILLE_PIECE, vis, nuit=nuit),
                                               self.rendre(TAILLE_PRES, vis, cible, CADRE_PRES, nuit)])

    def variantes(self):
        """Une vignette par variante, titre et chiffres dans un bandeau posé devant la caméra."""
        with open(MESURES, encoding="utf-8") as f:
            mesures = json.load(f)["variantes"]
        self.ambiance("jour")
        ims = []
        for v in sieges.variantes(NOM):
            m, md, _ = sieges.variante(NOM, v)
            chaise, x = self.construire_chaise(v), mesures[v["cle"]]
            vis = self.asseoir(m, md) + [chaise] + [o for o in self.piece if o is not self.chaise]
            cible = Vector((-0.56, 0.58, 0.72))
            self.rendre((32, 24), vis, cible, CADRE_VARIANTE)               # place la caméra, sert au bandeau
            corps = (f"{v['titre']}\ntête {x['tete_pct']:.0f} % · buste {x['buste_pct']:.0f} % · "
                     + (f"traverse ≥ {x['traverse_mm']:.0f} mm" if x["traverse_mm"] > 0 else "ne traverse pas")
                     + f" · passage {x['passage_m']:.2f} m")
            bandeau = self.bandeau(corps, v.get("retenue", False))
            ims.append(self.rendre(TAILLE_VARIANTE, vis + bandeau, cible, CADRE_VARIANTE))
        coupe.ecrire_png(os.path.join(APERCUS, "variantes_chaise.png"), a07.grille(ims, 2))

    def bandeau(self, corps, retenue):
        r = self.cam.matrix_world.to_3x3()
        l = CADRE_VARIANTE * TAILLE_VARIANTE[0] / TAILLE_VARIANTE[1]
        o0 = self.cam.matrix_world.translation + r @ Vector((-l / 2, CADRE_VARIANTE / 2 - HAUTEUR_TITRE, -1.0))
        fond = coupe.boite("APERCU_bandeau", ((0.0, 0.0, -0.01), (l, HAUTEUR_TITRE, 0.0)), self.col,
                           coupe.materiau_apercu("APERCU_bandeau_" + ("vert" if retenue else "blanc"), "#CFE8CF" if retenue else "#F4F1EA",
                                                 emission=1.0))
        t = coupe.texte("APERCU_txt_variante", corps, self.col, (0.0, 0.0, 0.0), taille=0.105, couleur="#000000")
        t.data.offset = 0.0025                                       # trait épaissi : lisible en petit
        t.data.align_x, t.data.align_y = "LEFT", "TOP"
        for o, d in ((fond, Vector((0.0, 0.0, 0.0))), (t, Vector((0.05, HAUTEUR_TITRE - 0.05, 0.01)))):
            o.matrix_world = Matrix.Translation(o0 + r @ d) @ r.to_4x4()
            o.visible_shadow = False
        return [fond, t]


def main():
    os.makedirs(APERCUS, exist_ok=True)
    p = Plateau()
    if "--avant" in sys.argv:
        m = next(x for x in maison.meubles(NOM) if x["nom"] == "chaise")
        p.assis("avant.png", p.chaise, m, maison.style_meubles()["modeles"][m["type"]])
        return
    vs = {v["cle"]: v for v in sieges.variantes(NOM)}
    m, md, _ = sieges.variante(NOM, vs["a12"])
    p.assis("avant.png", p.construire_chaise(vs["a12"]), m, md)
    m, md, _ = sieges.variante(NOM, next(v for v in vs.values() if v.get("retenue")))
    p.assis("assis_jour.png", p.chaise, m, md)
    p.assis("assis_nuit.png", p.chaise, m, md, nuit=True)
    p.variantes()
    print("[a12b] terminé")


if __name__ == "__main__":
    main()
