"""Place assise d'un siège et variantes de la chaise du bureau (A12b). Python pur (ni Blender, ni numpy).

Même calcul que maison.pose_assise, mais pour un siège tourné d'un angle quelconque : une variante peut être de biais, un meuble
de maison.json reste à un multiple de 90°."""

import copy
import json
import math
import os

import maison
import meubles

PERSONNAGE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "export", "brut", "personnage.glb")


def recul():
    """Distance du point d'assise au nœud racine, le long du regard : celle de l'approche du fauteuil (extras de personnage.glb)."""
    with open(PERSONNAGE, "rb") as f:
        b = f.read()
    g = json.loads(b[20:20 + int.from_bytes(b[12:16], "little")])
    a = next(x["extras"] for x in g["nodes"] if x.get("name") == "personnage__racine")["approche_fauteuil"]
    ref = maison.pose_assise("salon", a["meuble"])
    return sum((a["position"][i] - ref["point"][i]) * ref["regard"][i] for i in (0, 2))


def assise(m, md):
    """(regard, point d'assise) du siège `m` de modèle `md`, au sol, repère Blender de la pièce."""
    r = math.radians(m["rotation_deg"])
    f = (math.sin(r), -math.cos(r))
    d = (md["dossier_ep"] + md["coussin_dossier_ep"]) / 2
    return f, (m["position"][0] + f[0] * d, m["position"][1] + f[1] * d)


def variantes(nom):
    return maison._brute(nom)["variantes_chaise"]["liste"]


def variante(nom, v):
    """(meuble, modèle, pavés) : la chaise de maison.json avec les valeurs de la variante par-dessus."""
    m = copy.deepcopy(next(x for x in maison.meubles(nom) if x["nom"] == maison._brute(nom)["variantes_chaise"]["siege"]))
    md = copy.deepcopy(maison.style_meubles()["modeles"][m["type"]])
    m.update(v.get("meuble", {}))
    md.update(v.get("modele", {}))
    return m, md, meubles._TYPES[m["type"]](m, md)
