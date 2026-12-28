"""A12 — zones de clic du bureau vues par sa caméra, mesurées sur les maillages des GLB bruts. Python pur.

Lit export/brut/bureau.glb et export/brut/personnage.glb (lecture et projection : a09_masquage.py) :
  1. projette les volumes `bureau__zone_clic_*` : aucun pixel commun entre deux zones ;
  2. pour chaque zone, projette ses objets (extra `zone_clic`) et compte la part cachée par le reste de la pièce, puis avec
     le personnage assis sur chaque siège (union de quelques images du clip `lire`, même recul qu'au fauteuil du salon).
Les vitres (extra `vitre`) ne cachent rien. Réglages et seuils : pieces[bureau].masquage_zones de maison.json.

Usage, depuis la racine du dépôt :  python3 assets-3d/scripts/a12_masquage.py
"""

import math
import os

from a09_masquage import BRUT, Glb, Vue, maison, produit, trs

PIECE = "bureau"


def personnage_assis(p, assise, clip, images, vue):
    """Profondeurs (union des images du clip) du personnage assis : racine placée comme au fauteuil, dans l'axe du siège."""
    ex = p.noeuds[p.index["personnage__racine"]]["extras"]
    a = ex["approche_fauteuil"]
    ref = maison.pose_assise("salon", "fauteuil")
    recul = sum((a["position"][i] - ref["point"][i]) * ref["regard"][i] for i in (0, 2))      # le long du regard
    pos = [assise["point"][i] + recul * assise["regard"][i] for i in range(3)]
    pos[1] = a["position"][1]
    r = math.radians(assise["rotation_y_deg"]) / 2
    base = produit(trs({"translation": pos}), trs({"rotation": (0.0, math.sin(r), 0.0, math.cos(r))}))
    corps = {}
    for k in range(images):
        t = ex["animations"][clip]["duree_s"] * k / images
        livres = ex["animations"][clip].get("manga", {})
        po = p.poses(clip, t)
        for i, x in enumerate(p.noeuds):
            if "mesh" not in x or ("__manga_" in x["name"] and not any(d <= t < f for d, f in [livres.get(x["name"], (1, 0))])):
                continue
            for q, z in vue.profondeurs(p.triangles(i, po, base)).items():
                if z > corps.get(q, -math.inf):
                    corps[q] = z
    return corps


def main():
    cfg = maison._brute(PIECE)["masquage_zones"]
    g, p = Glb(os.path.join(BRUT, f"{PIECE}.glb")), Glb(os.path.join(BRUT, "personnage.glb"))
    c = g.noeuds[g.index[f"{PIECE}__camera_cible"]]["extras"]
    vue = Vue(c["azimut_deg"], c["elevation_deg"], cfg["pas_m"])
    extras = {i: x.get("extras") or {} for i, x in enumerate(g.noeuds)}
    volumes = {extras[i]["cible"]: set(vue.profondeurs(g.triangles(i))) for i in extras if extras[i].get("cliquable")}
    ok = sorted(volumes) == sorted({o["zone_clic"] for o in maison.petits_objets(PIECE) if o.get("zone_clic")})
    noms = sorted(volumes)
    for i, a in enumerate(noms):
        for b in noms[i + 1:]:
            n = len(volumes[a] & volumes[b])
            ok &= n == 0
            print(f"MASQUAGE zones {a} / {b} à l'écran : {n} pixels communs -> {'OK' if n == 0 else 'ERREUR'}")
    prof = {i: vue.profondeurs(g.triangles(i)) for i, x in enumerate(g.noeuds)
            if "mesh" in x and not extras[i].get("cliquable") and not extras[i].get("vitre")}
    sieges = {ex["assise"]["meuble"]: personnage_assis(p, ex["assise"], cfg["clip"], cfg["images"], vue)
              for ex in extras.values() if "assise" in ex}

    def union(ids):
        res = {}
        for i in ids:
            for q, z in prof[i].items():
                if z > res.get(q, -math.inf):
                    res[q] = z
        return res
    for cible in noms:
        dedans = [i for i in prof if extras[i].get("zone_clic") == cible]
        siens, autres = union(dedans), union([i for i in prof if i not in dedans])
        n = len(siens)
        caches = {q for q, z in siens.items() if autres.get(q, -math.inf) > z + 1e-4}
        part = len(caches) / max(1, n)
        avec = {s: len(caches | {q for q, z in siens.items() if corps.get(q, -math.inf) > z}) / max(1, n) for s, corps in sieges.items()}
        bon = n > 0 and part <= cfg["max"] and max(avec.values()) <= cfg["max_avec_personnage"]
        ok &= bon
        print(f"MASQUAGE zone {cible} : {n} pixels de {cfg['pas_m'] * 1000:g} mm · cachés {100 * part:.2f} % (au plus {100 * cfg['max']:g} %) · "
              + " · ".join(f"personnage assis ({s}) {100 * v:.2f} %" for s, v in avec.items())
              + f" (au plus {100 * cfg['max_avec_personnage']:g} %) -> {'OK' if bon else 'ERREUR'}")
    if not ok:
        raise SystemExit("ERREUR zones de clic du bureau")


if __name__ == "__main__":
    main()
