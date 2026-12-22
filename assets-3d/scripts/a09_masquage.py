"""A09 — ce que le fauteuil cache à la caméra du salon, mesuré sur les maillages des GLB. Python pur (ni Blender, ni numpy).

Lit export/brut/salon.glb et export/brut/personnage.glb, projette les triangles à la caméra du salon (extras de
salon__camera_cible) et compte les pixels de chaque cible visibles sans le fauteuil, puis ceux qu'il cache. Deuxième
mesure : le fauteuil et le personnage assis en train de lire, sur toutes les images du clip `lire` retenues.

  - « façade du meuble vinyle » : le rectangle avant entier du meuble (largeur × hauteur), cases comprises ;
  - autres cibles : les pixels du nœud lui-même (le meuble vinyle entier, vinyles, platine, pochettes, guitare, vitre).

Le couvercle de la platine est transparent : il n'est ni une cible ni un obstacle. Rideaux : état du GLB (ouverts).
Réglages (siège, façade, cibles, seuil, pas, images du clip) : pieces[salon].masquage_siege de maison.json.

Usage, depuis la racine du dépôt :
  python3 assets-3d/scripts/a09_masquage.py                        place du fauteuil lue dans le GLB
  python3 assets-3d/scripts/a09_masquage.py --fauteuil -1.755 0.95 place simulée (x z glTF) : le personnage suit
  … --sans-controle                                                n'échoue pas si le seuil est dépassé (état d'avant)
"""

import json
import math
import os
import struct
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "lib"))

import maison  # noqa: E402

PIECE = "salon"
BRUT = os.path.join(os.path.dirname(ICI), "export", "brut")
FORMATS = {5121: ("B", 1), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NOMBRES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


# ====================================================================== lecture d'un GLB brut (flottants, sans extension)

class Glb:
    def __init__(self, chemin):
        with open(chemin, "rb") as f:
            b = f.read()
        n = struct.unpack("<I", b[12:16])[0]
        self.g = json.loads(b[20:20 + n])
        self.bin = b[28 + n:]
        self.noeuds = self.g["nodes"]
        self.index = {x.get("name"): i for i, x in enumerate(self.noeuds)}
        self.parent = {c: i for i, x in enumerate(self.noeuds) for c in x.get("children", [])}

    def lire(self, i):
        a = self.g["accessors"][i]
        v = self.g["bufferViews"][a["bufferView"]]
        c, taille = FORMATS[a["componentType"]]
        n = NOMBRES[a["type"]]
        pas = v.get("byteStride", taille * n)
        d = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        f = struct.Struct("<" + c * n)
        return [f.unpack_from(self.bin, d + k * pas) for k in range(a["count"])]

    def monde(self, i, poses=None):
        """Matrice monde (3 lignes de 4) d'un nœud ; `poses` : {nœud: {translation, rotation, scale}} d'une animation."""
        m = trs({**self.noeuds[i], **(poses or {}).get(i, {})})
        while i in self.parent:
            i = self.parent[i]
            m = produit(trs({**self.noeuds[i], **(poses or {}).get(i, {})}), m)
        return m

    def triangles(self, i, poses=None, avant=None):
        """Triangles monde d'un nœud (skinning compris) ; `avant` : matrice appliquée en dernier."""
        x, res = self.noeuds[i], []
        for p in self.g["meshes"][x["mesh"]]["primitives"]:
            pts = self.lire(p["attributes"]["POSITION"])
            if "skin" in x:
                sk = self.g["skins"][x["skin"]]
                inv = [[[q[4 * c + r] for c in range(4)] for r in range(3)] for q in self.lire(sk["inverseBindMatrices"])]
                ms = [produit(self.monde(j, poses), k) for j, k in zip(sk["joints"], inv)]
                w = []
                for q, js, ws in zip(pts, self.lire(p["attributes"]["JOINTS_0"]), self.lire(p["attributes"]["WEIGHTS_0"])):
                    v = [0.0, 0.0, 0.0]
                    for j, k in zip(js, ws):
                        if k:
                            r = appliquer(ms[j], q)
                            v = [v[c] + k * r[c] for c in range(3)]
                    w.append(v)
            else:
                m = self.monde(i, poses)
                w = [appliquer(m, q) for q in pts]
            if avant:
                w = [appliquer(avant, q) for q in w]
            ids = [k[0] for k in self.lire(p["indices"])]
            res += [(w[ids[k]], w[ids[k + 1]], w[ids[k + 2]]) for k in range(0, len(ids), 3)]
        return res

    def poses(self, clip, t):
        """{nœud: {chemin: valeur}} de l'animation `clip` à l'instant t (LINEAR et STEP)."""
        a = next(x for x in self.g["animations"] if x["name"] == clip)
        res = {}
        for c in a["channels"]:
            s = a["samplers"][c["sampler"]]
            ts, vs = [k[0] for k in self.lire(s["input"])], self.lire(s["output"])
            k = max(0, min(len(ts) - 1, sum(1 for x in ts if x <= t + 1e-6) - 1))
            v = vs[k]
            if s.get("interpolation", "LINEAR") == "LINEAR" and k + 1 < len(ts) and t > ts[k]:
                u, w = (t - ts[k]) / (ts[k + 1] - ts[k]), vs[k + 1]
                if c["target"]["path"] == "rotation" and sum(p * q for p, q in zip(v, w)) < 0.0:
                    w = [-q for q in w]
                v = [p + (q - p) * u for p, q in zip(v, w)]
                if c["target"]["path"] == "rotation":
                    lg = math.sqrt(sum(p * p for p in v))
                    v = [p / lg for p in v]
            res.setdefault(c["target"]["node"], {})[c["target"]["path"]] = v
        return res


def trs(n):
    x, y, z, w = n.get("rotation", (0.0, 0.0, 0.0, 1.0))
    s, t = n.get("scale", (1.0, 1.0, 1.0)), n.get("translation", (0.0, 0.0, 0.0))
    r = ((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
         (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
         (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)))
    return [[r[i][0] * s[0], r[i][1] * s[1], r[i][2] * s[2], t[i]] for i in range(3)]


def produit(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) + (a[i][3] if j == 3 else 0.0) for j in range(4)] for i in range(3)]


def appliquer(m, p):
    return [m[i][0] * p[0] + m[i][1] * p[1] + m[i][2] * p[2] + m[i][3] for i in range(3)]


# ====================================================================== projection et tampon de profondeur

class Vue:
    """Caméra orthographique : pixels carrés de `pas` m, profondeur croissante vers la caméra."""

    def __init__(self, azimut_deg, elevation_deg, pas):
        a, e = math.radians(azimut_deg), math.radians(elevation_deg)
        self.vers = (math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a))
        self.droite = (math.cos(a), 0.0, -math.sin(a))
        self.haut = (-math.sin(e) * math.sin(a), math.cos(e), -math.sin(e) * math.cos(a))
        self.pas = pas

    def projeter(self, p):
        return (sum(p[i] * self.droite[i] for i in range(3)) / self.pas, sum(p[i] * self.haut[i] for i in range(3)) / self.pas,
                sum(p[i] * self.vers[i] for i in range(3)))

    def pixels(self, triangles):
        """(pixel, profondeur) de chaque pixel dont le centre est dans un triangle, des deux côtés."""
        for t in triangles:
            (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = (self.projeter(p) for p in t)
            d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(d) < 1e-9:
                continue
            for j in range(math.ceil(min(y0, y1, y2) - 0.5), math.floor(max(y0, y1, y2) - 0.5) + 1):
                for i in range(math.ceil(min(x0, x1, x2) - 0.5), math.floor(max(x0, x1, x2) - 0.5) + 1):
                    x, y = i + 0.5, j + 0.5
                    v = ((x - x0) * (y2 - y0) - (x2 - x0) * (y - y0)) / d
                    w = ((x1 - x0) * (y - y0) - (x - x0) * (y1 - y0)) / d
                    if v >= -1e-9 and w >= -1e-9 and v + w <= 1.0 + 1e-9:
                        yield (i, j), z0 + v * (z1 - z0) + w * (z2 - z0)

    def profondeurs(self, triangles):
        res = {}
        for q, z in self.pixels(triangles):
            if z > res.get(q, -math.inf):
                res[q] = z
        return res


def facade(nom):
    """Rectangle avant d'un meuble de maison.json, repère glTF : deux triangles."""
    m = next(x for x in maison.meubles(PIECE) if x["nom"] == nom)
    l, p, h = m["dimensions"]
    pts = []
    for x, z in ((-l / 2, 0.0), (l / 2, 0.0), (l / 2, h), (-l / 2, h)):
        dx, dy = maison._tourner(x, -p / 2, m["rotation_deg"])
        pts.append(maison.vers_gltf(m["position"][0] + dx, m["position"][1] + dy, maison.piece(PIECE)["sol_z"] + z))
    return [(pts[0], pts[1], pts[2]), (pts[0], pts[2], pts[3])]


# ====================================================================== mesure

def mesurer(place=None):
    """Renvoie ({cible: (pixels visibles sans le siège, cachés par le siège, cachés par le siège et le personnage)}, place)."""
    cfg = maison._brute(PIECE)["masquage_siege"]
    g = Glb(os.path.join(BRUT, f"{PIECE}.glb"))
    c = g.noeuds[g.index[f"{PIECE}__camera_cible"]]["extras"]
    vue = Vue(c["azimut_deg"], c["elevation_deg"], cfg["pas_m"])
    siege = f"{PIECE}__{cfg['siege']}"
    ici = g.noeuds[g.index[siege]]["translation"]
    place = place or (ici[0], ici[2])
    dep = [[1.0, 0.0, 0.0, place[0] - ici[0]], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, place[1] - ici[2]]]
    # scène sans le siège : le nœud le plus proche de la caméra à chaque pixel
    proche = {}
    for i, x in enumerate(g.noeuds):
        ex = x.get("extras") or {}
        if "mesh" not in x or x["name"] == siege or ex.get("cliquable") or ex.get("type") == "platine_couvercle":
            continue
        for q, z in vue.profondeurs(g.triangles(i)).items():
            if z > proche.get(q, (-math.inf,))[0]:
                proche[q] = (z, x["name"])
    cibles = {f"{n} (nœud)": {q: z for q, (z, nom) in proche.items() if nom == f"{PIECE}__{n}"} for n in cfg["cibles"]}
    nf = cfg["facade"]
    dedans = {f"{PIECE}__{nf}"} | {x["name"] for x in g.noeuds if (x.get("extras") or {}).get("support") == f"cases:{nf}"}
    plan = {q: z for q, z in vue.profondeurs(facade(nf)).items()
            if q in proche and (proche[q][0] <= z + 1e-3 or proche[q][1] in dedans)}
    cibles = {f"façade de {nf}": plan, **cibles}
    fauteuil = vue.profondeurs(g.triangles(g.index[siege], avant=dep))
    # personnage assis : racine au point d'approche de ses extras, images du clip réparties sur sa durée
    p = Glb(os.path.join(BRUT, "personnage.glb"))
    ex = p.noeuds[p.index["personnage__racine"]]["extras"]
    a, clip = ex["approche_fauteuil"], cfg["clip"]
    siege_p = next(x["extras"]["assise"]["point"] for x in g.noeuds if (x.get("extras") or {}).get("assise", {}).get("meuble") == cfg["siege"])
    if abs(a["position"][2] - siege_p[2]) > 1e-6:
        raise SystemExit(f"ERREUR approche {a['position']} pas dans l'axe de l'assise {siege_p} : personnage.glb à refaire")
    r = math.radians(a["rotation_y_deg"]) / 2
    base = trs({"rotation": (0.0, math.sin(r), 0.0, math.cos(r)), "translation": a["position"]})
    base = produit(dep, base)
    duree, livres = ex["animations"][clip]["duree_s"], ex["animations"][clip].get("manga", {})
    corps, n = {}, cfg["images"]
    for k in range(n):
        t = duree * k / n
        po = p.poses(clip, t)
        for i, x in enumerate(p.noeuds):
            if "mesh" not in x or ("__manga_" in x["name"] and not any(d <= t < f for d, f in [livres.get(x["name"], (1, 0))])):
                continue
            for q, z in vue.profondeurs(p.triangles(i, po, base)).items():
                if z > corps.get(q, -math.inf):
                    corps[q] = z                        # union des images : au pire de tout le clip
    res = {}
    for nom, px in cibles.items():
        f = {q for q, z in px.items() if fauteuil.get(q, -math.inf) > z}
        res[nom] = (len(px), len(f), len(f | {q for q, z in px.items() if corps.get(q, -math.inf) > z}))
    return res, place, cfg


def main():
    args = sys.argv[1:]
    place = None
    if "--fauteuil" in args:
        i = args.index("--fauteuil")
        place = (float(args[i + 1]), float(args[i + 2]))
    res, place, cfg = mesurer(place)
    print(f"MASQUAGE {cfg['siege']} au centre glTF ({place[0]:.3f} ; {place[1]:.3f}), pixels de {cfg['pas_m'] * 1000:g} mm, clip "
          f"{cfg['clip']} : union de {cfg['images']} images")
    for nom, (n, f, a) in res.items():
        print(f"MASQUAGE {nom} : {n} pixels visibles sans lui · caché par le {cfg['siege']} {100 * f / max(1, n):.2f} % · avec le "
              f"personnage assis {100 * a / max(1, n):.2f} %")
    n, f, a = next(iter(res.values()))
    ok = n > 0 and f / n <= cfg["max"]
    print(f"MASQUAGE façade : {100 * f / max(1, n):.2f} % (au plus {100 * cfg['max']:g} %) -> {'OK' if ok else 'TROP CACHÉE'}")
    if not ok and "--sans-controle" not in args:
        raise SystemExit("ERREUR façade cachée")


if __name__ == "__main__":
    main()
