"""Contrôles d'un personnage posé (A07 ; réutilisable par A08 image par image). Python pur (mathutils) : les pièces
posées viennent de squelette.poser_pieces(), les meubles et les mangas de maison.json. Seuils : `personnage.controles_poses`.
"""

import math

from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import maison
import meubles
import personnage
import petits_objets


def seuils():
    return personnage.config()["controles_poses"]


def cote(pc):
    return pc.nom[-1] if pc.nom[-2:] in (".L", ".R") else ""


# ====================================================================== surface : trous, faces retournées, sections

def arbre_exporte(pieces):
    """Un arbre de toutes les faces exportées (sans les bouchons de contrôle)."""
    v, f = [], []
    for pc in pieces:
        b = len(v)
        v += [tuple(p) for p in pc.v]
        f += [tuple(s + b for s in fa) for fa in pc.f]
    return BVHTree.FromPolygons(v, f)


def directions(azimuts, elevations):
    """Directions vers la caméra (unitaires)."""
    return [Vector((math.sin(math.radians(a)) * math.cos(math.radians(e)), -math.cos(math.radians(a)) * math.cos(math.radians(e)),
                    math.sin(math.radians(e)))) for e in elevations for a in azimuts]


def vues():
    s = seuils()["vues"]
    return directions([k * 360.0 / s["azimuts"] for k in range(s["azimuts"])], s["elevations"])


def dos_visibles(pieces):
    """Trous et triangles retournés : rayons parallèles, tous les `pas` m, depuis chaque vue ; compte ceux qui touchent
    d'abord l'envers d'une face. Un rayon qui glisse entre deux faces à une arête (arrondi) en touche aussi un : le
    point n'est gardé que si les 4 rayons voisins, à `confirme` m, touchent eux aussi un envers.
    Renvoie (nombre, rayons qui touchent, points)."""
    arbre, pas, eps = arbre_exporte(pieces), seuils()["vues"]["pas"], seuils()["vues"]["confirme"]

    def envers(o, d):
        loc, nrm, _, _ = arbre.ray_cast(o, -d)
        return loc is not None and nrm.dot(d) < 0.0
    pts = [p for pc in pieces for p in pc.v]
    mauvais, touches = [], 0
    for d in vues():
        u = Vector((0.0, 0.0, 1.0)).cross(d).normalized()
        w = d.cross(u)
        us, ws = [p.dot(u) for p in pts], [p.dot(w) for p in pts]
        loin = max(p.dot(d) for p in pts) + 1.0
        nu, nw = int((max(us) - min(us)) / pas) + 1, int((max(ws) - min(ws)) / pas) + 1
        rayon, sens, pas_w, depart = arbre.ray_cast, -d, w * pas, u * (min(us) + 0.5 * pas) + w * (min(ws) + 0.5 * pas) + d * loin
        for i in range(nu):
            o = depart + u * (i * pas)
            for _ in range(nw):
                loc, nrm, _, _ = rayon(o, sens)
                if loc is not None:
                    touches += 1
                    if nrm.dot(d) < 0.0 and all(envers(o + q * e, d) for q in (u, w) for e in (eps, -eps)):
                        mauvais.append(loc)
                o += pas_w
    return len(mauvais), touches, mauvais


def retournees(repos, posees, transf, poids):
    """Triangles dont la normale posée est à l'opposé de la normale de repos tournée par les os (pli qui se traverse),
    et parmi eux ceux dont on voit l'ENVERS de l'extérieur (les autres sont au fond d'un pli). Renvoie (nombre,
    [(pièce, centre) des visibles])."""
    arbre = arbre_exporte(posees)
    total, vus = 0, []
    for a, b, w in zip(repos, posees, poids):
        for f in a.f:
            for k in range(1, len(f) - 1):
                t = (f[0], f[k], f[k + 1])
                n0 = (a.v[t[1]] - a.v[t[0]]).cross(a.v[t[2]] - a.v[t[0]])
                n1 = (b.v[t[1]] - b.v[t[0]]).cross(b.v[t[2]] - b.v[t[0]])
                if n0.length < 1e-10 or n1.length < 1e-10:
                    continue
                r = Vector((0.0, 0.0, 0.0))
                for s in t:
                    for os, n in w[s].items():
                        r += transf[os].to_3x3() @ n0 * n
                if r.dot(n1) >= 0.0:
                    continue
                total += 1
                c = (b.v[t[0]] + b.v[t[1]] + b.v[t[2]]) / 3.0
                if any(n1.dot(d) < 0.0 and arbre.ray_cast(c + d * 1e-5, d)[0] is None for d in vues()):
                    vus.append((a.nom, c))
    return total, vus


def _aire(pts):
    n = Vector((0.0, 0.0, 0.0))
    for p, q in zip(pts, pts[1:] + pts[:1]):
        n += (p - pts[0]).cross(q - pts[0])
    return n.length / 2.0


def _anneaux(pc):
    """Anneaux de sommets d'une pièce : ses rangs, ou les sommets de même hauteur au repos (lofts verticaux d'A05)."""
    if pc.grille is not None:
        res = []
        for r in pc.grille[0]:
            u = list(dict.fromkeys(r))
            if len(u) > 2:
                res.append(u)
        return res
    par = {}
    for i, p in enumerate(pc.v):
        par.setdefault(round(p.z, 5), []).append(i)
    return [r for _, r in sorted(par.items()) if len(r) > 2]


def sections(repos, posees):
    """{articulation: perte de section maximale} : aire de chaque anneau posé rapportée à son aire de repos."""
    res = {}
    for a, b in zip(repos, posees):
        art = {"manche": "coude", "jambe": "genou", "jambe_short": "hanche"}.get(a.famille)
        if art is None:
            continue
        for r in _anneaux(a):
            p = 1.0 - _aire([b.v[i] for i in r]) / _aire([a.v[i] for i in r])
            res[art] = max(res.get(art, 0.0), p)
    return res


# ====================================================================== pénétrations

def penetrations(repos, posees, epaules):
    """Pénétrations d'une pièce dans une autre (sommets dans une pièce fermée).
      - paire non déclarée : toute la profondeur compte ;
      - paire emboîtée par construction (personnage.emboitements) : seuls comptent les sommets qui étaient dehors au
        repos, hors de la rotule de l'épaule (`rotule_epaule` m autour de l'articulation : la manche y tourne DANS le
        sweat) ; epaules : centres au repos.
    Une pénétration est visible si, au point de sortie, la surface traversée se voit d'au moins une vue (la pièce qui
    entre n'est pas comptée comme cache). Renvoie [(profondeur, a, b, visible, déclarée, point)], la pire par paire et
    par visibilité."""
    emb, r_ep = personnage.emboitements(), seuils()["rotule_epaule"]
    ar = {pc.nom: personnage._bvh(pc) for pc in repos if pc.ferme}
    ap = {pc.nom: personnage._bvh(pc) for pc in posees if pc.ferme}
    boites = {pc.nom: pc.boite() for pc in posees}
    faces = [(pc.nom, personnage._bvh(pc)) for pc in posees]
    dirs = vues()
    res = {}
    for a0, a in zip(repos, posees):
        for b in posees:
            if a is b or not b.ferme or not personnage._chevauche(boites[a.nom], boites[b.nom]):
                continue
            declaree = frozenset((a.famille, b.famille)) in emb and (cote(a) == cote(b) or not cote(a) or not cote(b))
            lo, hi = boites[b.nom]
            for p0, p in zip(a0.v, a.v):
                if not all(lo[i] <= p[i] <= hi[i] for i in range(3)):
                    continue
                loc, nrm, _, dist = ap[b.nom].find_nearest(p)
                if loc is None or (p - loc).dot(nrm) >= 0.0 or dist < 5e-4 or not personnage._enferme(ap[b.nom], p):
                    continue
                if declaree:
                    if min((p0 - e).length for e in epaules) < r_ep or personnage._enferme(ar[b.nom], p0):
                        continue
                pire = [res.get((a.nom, b.nom, v), (0.0,))[0] for v in (True, False)]
                if dist <= min(pire):
                    continue
                o = loc + nrm * 1e-4
                vis = any(all(n == a.nom or t.ray_cast(o, d)[0] is None for n, t in faces) for d in dirs)
                if dist > res.get((a.nom, b.nom, vis), (0.0,))[0]:
                    res[(a.nom, b.nom, vis)] = (dist, declaree, p.copy())
    return sorted(((v[0], k[0], k[1], k[2], v[1], v[2]) for k, v in res.items()), key=lambda x: -x[0])


# ====================================================================== verres

def verres(posees, info, m_tete, azimut_deg, grille=7):
    """Comme personnage.visibilite_verres, la tête suivant son os : part des rayons d'une caméra horizontale (azimut
    depuis la face du personnage) qui touchent d'abord un verre, le plus caché des deux."""
    arbres = [(pc.famille, personnage._bvh(pc)) for pc in posees if pc.ferme]
    d = -directions([azimut_deg], [0.0])[0]
    res = []
    for v in info["verres"]:
        ok = 0
        for i in range(grille):
            for j in range(grille):
                th, r = 2 * math.pi * i / grille, 0.75 * (j + 1) / grille
                q = m_tete @ (v["centre"] + Vector((v["a"] * r * personnage._se(math.cos(th), v["p"]), 0.0,
                                                    v["b"] * r * personnage._se(math.sin(th), v["p"]))))
                best = (1e9, None)
                for fam, t in arbres:
                    loc, _, _, dist = t.ray_cast(q - d * 3.0, d, 6.0)
                    if loc is not None and dist < best[0]:
                        best = (dist, fam)
                ok += best[1] == "verre"
        res.append(ok / grille ** 2)
    return min(res)


# ====================================================================== salon

def point_de_passage(piece, cfg):
    """Point de passage de la pièce auquel renvoie un placement {"point_de_passage": nom} (A07b)."""
    return next(w for w in maison.points_de_passage(piece) if w["nom"] == cfg["point_de_passage"])


def placement(piece, cfg, point=None):
    """Place d'une pose dans la pièce (Blender) : matrice du nœud racine. cfg : {"assise": siège, "avance", "hauteur"}
    (décalage depuis le point de l'extra `assise`, le long du regard et vers le haut) ou {"point_de_passage": nom}
    (A07b : position et rotation_deg du point de passage de la pièce, seule source). `point` (x, y) : place d'assise
    imposée à la place de celle du siège (A09, animation.decalage_assise)."""
    if "assise" in cfg:
        a = maison.pose_assise(piece, cfg["assise"])
        x, y, z = a["point_blender"]
        if point is not None:
            x, y = point
        rx, _, rz = a["regard"]
        reg = Vector((rx, -rz, 0.0))
        pos = Vector((x, y, z)) + reg * cfg["avance"]
        pos.z = cfg["hauteur"] + z
        rot = math.atan2(reg.x, -reg.y)
    else:
        wp = point_de_passage(piece, cfg)
        pos, rot = Vector(wp["position"]), math.radians(wp["rotation_deg"])
    return Matrix.Translation(pos) @ Matrix.Rotation(rot, 4, "Z")


def dans_boite(p, b):
    """Profondeur dans une boîte (0 dehors)."""
    return max(0.0, min(min(p[i] - b[0][i], b[1][i] - p[i]) for i in range(3)))


def distance_boite(p, b):
    return math.sqrt(sum(max(b[0][i] - p[i], 0.0, p[i] - b[1][i]) ** 2 for i in range(3)))


def pire_boite(pts, b):
    return max(dans_boite(p, b) for p in pts)


def tomes(piece="salon"):
    """[(bloc, tome, boîte)] des mangas de la pièce, tome par tome (repère Blender)."""
    larg, prof, _ = petits_objets.style()["modeles"]["mangas"]["tome"]
    res = []
    for q in petits_objets.noeuds(piece)["mangas"]["monde"]:
        a, b = petits_objets.boite([q])
        i = 1 if abs(b[0] - a[0] - prof) < 1e-6 else 0                 # axe des tranches
        for k in range(int(round((b[i] - a[i]) / larg))):
            lo, hi = list(a), list(b)
            lo[i], hi[i] = a[i] + k * larg, a[i] + (k + 1) * larg
            res.append((q["cle"], k, (tuple(lo), tuple(hi))))
    return res


def attache_manga(repos_sq, cfg):
    """Matrice du manga ouvert dans le repère de repos du personnage, liée à l'os `os` : `centre` (milieu du dos du
    livre) et `bascule_deg` sont donnés dans le repère du personnage pour la pose `pose` de référence."""
    import squelette
    m = squelette.transformations(repos_sq, squelette.pose(*cfg["pose"]))
    place = Matrix.Translation(Vector(cfg["centre"])) @ Matrix.Rotation(math.radians(-cfg["bascule_deg"]), 4, "X")
    return m[cfg["os"]].inverted() @ place


def manga_ouvert(cfg, attache, m):
    """Volume de test (jamais exporté) : deux moitiés de la taille d'un tome du salon, ouvertes de `ouverture_deg`.
    Renvoie deux listes de 8 sommets dans le repère du personnage posé (faces : FACES_BLOC)."""
    e, prof, h = petits_objets.style()["modeles"]["mangas"]["tome"]
    r, res = m[cfg["os"]] @ attache, []
    for s in (1.0, -1.0):
        a = Matrix.Rotation(math.radians(-s * (180.0 - cfg["ouverture_deg"]) / 2.0), 4, "Y")
        res.append([r @ a @ Vector((s * x, y, z)) for z in (0.0, e / 2.0) for y in (-h / 2.0, h / 2.0) for x in (0.0, prof)])
    return res


FACES_BLOC = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
