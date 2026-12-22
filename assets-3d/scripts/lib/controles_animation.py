"""Contrôles d'un clip d'animation, image par image (A08). Mêmes définitions que lib/controles_pose.py (A07), écrites avec
numpy pour passer sur toutes les images ; seuils : `personnage.controles_poses` et `personnage.animations.controles`.
"""

import math

import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import controles_pose as cp
import maison
import meubles
import personnage
import squelette as sq


def seuils():
    return personnage.config()["animations"]["controles"]


class Peau:
    """Pièces au repos et poids en tableaux : skinning linéaire de toutes les pièces d'un coup."""

    def __init__(self, lot, repos, epaules):
        self.lot, self.repos, self.os = lot, repos, {b: i for i, b in enumerate(repos.ordre)}
        self.noms = [pc.nom for pc, _ in lot]
        self.pieces = {pc.nom: pc for pc, _ in lot}
        self.v0 = np.array([tuple(p) for pc, _ in lot for p in pc.v])
        n = len(self.v0)
        self.idx, self.w = np.zeros((n, sq.INFLUENCES), int), np.zeros((n, sq.INFLUENCES))
        self.debut, k = {}, 0
        self.piece_de = np.zeros(n, int)
        tri, piece_tri = [], []
        for j, (pc, ws) in enumerate(lot):
            self.debut[pc.nom] = (k, k + len(pc.v))
            self.piece_de[k:k + len(pc.v)] = j
            for f in pc.f:
                for i in range(1, len(f) - 1):
                    tri.append((f[0] + k, f[i] + k, f[i + 1] + k))
                    piece_tri.append(j)
            for w in ws:
                for i, (o, q) in enumerate(sorted(w.items())):
                    self.idx[k, i], self.w[k, i] = self.os[o], q / sq.PAS_POIDS
                k += 1
        self.tri, self.piece_tri = np.array(tri), np.array(piece_tri)
        a, b, c = (self.v0[self.tri[:, i]] for i in range(3))
        self.n0 = np.cross(b - a, c - a)
        self.famille = np.array([pc.famille for pc, _ in lot])
        self.arbres0 = {pc.nom: personnage._bvh(pc) for pc, _ in lot if pc.ferme}
        self.epaule = np.min([np.linalg.norm(self.v0 - np.array(e), axis=1) for e in epaules], axis=0)
        self.emb = personnage.emboitements()
        self.dirs = cp.vues()

    def poser(self, m):
        mats = np.array([[list(r) for r in m[b]] for b in self.repos.ordre])
        g = mats[self.idx]                                                 # (sommet, influence, 4, 4)
        q = np.einsum("nkij,nj->nki", g[:, :, :3, :3], self.v0) + g[:, :, :3, 3]
        return np.einsum("nk,nki->ni", self.w, q), mats

    def masque(self, *noms_ou_familles):
        return np.isin(self.piece_de, [j for j, (pc, _) in enumerate(self.lot)
                                       if pc.nom in noms_ou_familles or pc.famille in noms_ou_familles])


def _bvh(peau, v, nom):
    pc, (a, b) = peau.pieces[nom], peau.debut[nom]
    return BVHTree.FromPolygons(v[a:b].tolist(), pc.f + pc.bouchons)


def penetrations(peau, v):
    """Comme controles_pose.penetrations. Renvoie (pire visible hors épaule, pire cachée hors épaule, pire de la manche
    dans le rayon de l'épaule), chacune (profondeur m, « a dans b »)."""
    r_ep = cp.seuils()["rotule_epaule"]
    arbres = {n: _bvh(peau, v, n) for n in peau.noms}
    boites = {n: (v[a:b].min(0), v[a:b].max(0)) for n, (a, b) in peau.debut.items()}
    cand, epaule = [], (0.0, "")
    for nb, pb in peau.pieces.items():
        if not pb.ferme:
            continue
        lo, hi = boites[nb]
        for i in np.nonzero(((v >= lo) & (v <= hi)).all(1))[0]:
            na = peau.noms[peau.piece_de[i]]
            if na == nb:
                continue
            p = Vector(v[i])
            loc, nrm, _, dist = arbres[nb].find_nearest(p)
            if loc is None or dist < 5e-4 or (p - loc).dot(nrm) >= 0.0 or not personnage._enferme(arbres[nb], p):
                continue
            pa = peau.pieces[na]
            if frozenset((pa.famille, pb.famille)) in peau.emb and (cp.cote(pa) == cp.cote(pb) or not cp.cote(pa) or not cp.cote(pb)):
                if peau.epaule[i] < r_ep:
                    if dist > epaule[0] and "manche" in (pa.famille, pb.famille):
                        epaule = (dist, f"{na} dans {nb}")
                    continue
                if personnage._enferme(peau.arbres0[nb], Vector(peau.v0[i])):
                    continue
            cand.append((dist, na, nb, loc + nrm * 1e-4))
    vis, cache = (0.0, ""), (0.0, "")
    for dist, na, nb, o in sorted(cand, key=lambda x: -x[0]):
        if any(all(n == na or t.ray_cast(o, d)[0] is None for n, t in arbres.items()) for d in peau.dirs):
            vis = (dist, f"{na} dans {nb}")
            break
        if not cache[0]:
            cache = (dist, f"{na} dans {nb}")
    return vis, cache, epaule


def retournees(peau, v, mats):
    """Comme controles_pose.retournees : (nombre, noms des pièces dont on voit un triangle retourné)."""
    a, b, c = (v[peau.tri[:, i]] for i in range(3))
    n1 = np.cross(b - a, c - a)
    rot = np.einsum("nk,nkij->nij", peau.w, mats[peau.idx][:, :, :3, :3])
    r = np.einsum("nij,nj->ni", rot[peau.tri].sum(1), peau.n0)
    bon = (np.linalg.norm(peau.n0, axis=1) >= 1e-10) & (np.linalg.norm(n1, axis=1) >= 1e-10)
    mal = np.nonzero(bon & ((r * n1).sum(1) < 0.0))[0]
    if not len(mal):
        return 0, []
    arbre = BVHTree.FromPolygons(v.tolist(), peau.tri.tolist())
    vus = []
    for i in mal:
        q, n = Vector((a[i] + b[i] + c[i]) / 3.0), Vector(n1[i])
        if any(n.dot(d) < 0.0 and arbre.ray_cast(q + d * 1e-5, d)[0] is None for d in peau.dirs):
            vus.append(peau.noms[peau.piece_tri[i]])
    return len(mal), vus


# ====================================================================== salon

class Salon:
    """Meubles (pavés), tomes et sol de la pièce, dans son repère Blender."""

    def __init__(self, piece, siege):
        self.siege, self.pav = siege, {}
        for n, (mb, ps) in meubles.parties_monde(piece).items():
            if mb["type"] != "tapis":
                for p in ps:
                    self.pav[(n, p["cle"])] = np.array(p["monde"])
        self.assise = next(k for k in self.pav if k[0] == siege and k[1].startswith("coussin_") and "dossier" not in k[1])
        self.tomes = [np.array(b) for _, _, b in cp.tomes(piece)]
        self.sol = maison.piece(piece)["sol_z"]


def profondeur(pts, b):
    """Profondeur maximale de points dans une boîte (0 dehors)."""
    return max(0.0, float(np.minimum(pts - b[0], b[1] - pts).min(1).max()))


def monde(v, M):
    m = np.array([list(r) for r in M])
    return v @ m[:3, :3].T + m[:3, 3]


def meubles_et_sol(peau, w, salon):
    """w : sommets dans la pièce. Sommets et centres de triangles. Renvoie {meubles: (m, nom), sol, assise (écrasement),
    pieds_assise, contact : hauteur du point le plus bas au-dessus de l'assise}."""
    c = w[peau.tri].mean(1)
    tout = np.concatenate([w, c])
    pied = np.isin(peau.famille, ("semelle", "tige", "bout"))
    est_pied = np.concatenate([pied[peau.piece_de], pied[peau.piece_tri]])
    pire = max(((profondeur(tout, b), "/".join(k)) for k, b in salon.pav.items() if k != salon.assise), key=lambda x: x[0])
    a = salon.pav[salon.assise]
    dessus = tout[((tout[:, :2] >= a[0][:2]) & (tout[:, :2] <= a[1][:2])).all(1)]
    return {"meubles": pire, "sol": max(0.0, salon.sol - float(w[:, 2].min())), "assise": profondeur(tout[~est_pied], a),
            "pieds_assise": profondeur(tout[est_pied], a),
            "contact": float(dessus[:, 2].min() - a[1][2]) if len(dessus) else None}


# ====================================================================== manga

def dans_pave(pts, q):
    """Profondeur maximale de points dans un pavé quelconque (8 sommets, ordre de controles_pose.manga_ouvert)."""
    q = np.array([tuple(p) for p in q])
    axes = [q[1] - q[0], q[2] - q[0], q[4] - q[0]]
    t = []
    for a in axes:
        lg = np.linalg.norm(a)
        s = (pts - q[0]) @ (a / lg)
        t += [s, lg - s]
    return max(0.0, float(np.min(t, 0).max()))


def distance_paves(pts, blocs):
    """Distance minimale de points à la surface de pavés."""
    return min(BVHTree.FromPolygons([tuple(p) for p in q], cp.FACES_BLOC).find_nearest(Vector(p))[3] for q in blocs for p in pts)


def points_paves(blocs, n=5):
    """Grille de points sur les pavés (n par arête), pour chercher le livre DANS une pièce ou un meuble."""
    res = []
    for q in blocs:
        o, a, b, c = q[0], q[1] - q[0], q[2] - q[0], q[4] - q[0]
        res += [o + a * (i / (n - 1)) + b * (j / (n - 1)) + c * k for i in range(n) for j in range(n) for k in (0.0, 1.0)]
    return res


def manga(peau, v, blocs, main):
    """(distance à la main qui tient, profondeur de cette main dans le livre, pire (profondeur, pièce) du reste du corps
    dans le livre ou du livre dans le corps)."""
    m = peau.masque("main." + main, "pouce." + main)
    d = distance_paves(v[m], blocs)
    dedans = max(dans_pave(v[m], q) for q in blocs)
    pire = (0.0, "")
    pts = points_paves(blocs)
    lo, hi = np.min([tuple(p) for p in pts], 0) - 0.02, np.max([tuple(p) for p in pts], 0) + 0.02
    for nom, (a, b) in peau.debut.items():
        if nom in ("main." + main, "pouce." + main) or (v[a:b].min(0) > hi).any() or (v[a:b].max(0) < lo).any():
            continue
        e = max(dans_pave(v[a:b], q) for q in blocs)
        if peau.pieces[nom].ferme:
            t = _bvh(peau, v, nom)
            for p in pts:
                loc, nrm, _, dist = t.find_nearest(p)
                if dist > max(e, 5e-4) and (p - loc).dot(nrm) < 0.0 and personnage._enferme(t, p):
                    e = dist
        if e > pire[0]:
            pire = (e, nom)
    return d, dedans, pire


# ====================================================================== angles, marche

def angles(p):
    """Flexions d'une image en degrés : cuisse (+ avant), genou, coude, poignet, cheville, tête ; le pire des deux côtés."""
    r = p["quats"]

    def e(os):
        q = r.get(os)
        return [math.degrees(x) for x in q.to_euler("XYZ")] if q else [0.0] * 3
    tour = lambda os: math.degrees(r[os].rotation_difference(type(r[os])()).angle) if os in r else 0.0      # noqa: E731
    return {"cuisse avant": max(-e("os_cuisse" + c)[0] for c in sq.COTES), "cuisse arrière": max(e("os_cuisse" + c)[0] for c in sq.COTES),
            "genou": max(e("os_tibia" + c)[0] for c in sq.COTES), "coude": max(_angle(r, "os_avant_bras" + c) for c in sq.COTES),
            "poignet": max(_angle(r, "os_main" + c) for c in sq.COTES), "cheville": max(abs(e("os_pied" + c)[0]) for c in sq.COTES),
            "tête": abs(e("os_tete")[0])}


def _angle(r, os):
    if os not in r:
        return 0.0
    a = math.degrees(r[os].angle)
    return min(a, 360.0 - a)


def glissement(peau, images_v, vitesse, fps, seuil):
    """Glissement du pied d'appui : pour chaque sommet de semelle, tant qu'il touche le sol (z ≤ seuil), étendue de sa
    place dans le sol, le personnage avançant à `vitesse` vers −y. Le cycle est joué deux fois. Renvoie (m, images)."""
    pire = (0.0, None)
    n = len(images_v) - 1
    for c in "LR":
        a, b = peau.debut["semelle." + c]
        x = np.array([images_v[f % n][a:b] for f in range(2 * n + 1)])
        x[:, :, 1] -= (np.arange(2 * n + 1) * vitesse / fps)[:, None]
        touche = x[:, :, 2] <= seuil
        for s in range(b - a):
            f0 = None
            for f in range(2 * n + 2):
                if f <= 2 * n and touche[f, s]:
                    if f0 is None:
                        f0 = f
                elif f0 is not None:
                    q = x[f0:f, s, :2]
                    g = float(np.linalg.norm(q.max(0) - q.min(0)))
                    if g > pire[0]:
                        pire = (g, (c, f0 % n, (f - 1) % n))
                    f0 = None
    return pire
