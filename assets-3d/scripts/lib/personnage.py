"""Personnage de Kevin's Room (A05 : silhouette et style, trois variantes de proportions ; réutilisable par A06 à A08).

Tout vient du bloc `personnage` de maison.json (CONVENTIONS, personnage). Aucune valeur de forme ici : le module
ne fait que de la géométrie à partir des proportions lues.

Méthode : chaque pièce du personnage est un « loft » (anneaux de section superellipse le long d'un axe, extrémités
arrondies par des anneaux qui se resserrent jusqu'à un pôle), maillage fermé de quads lissé à l'ombrage (style
figurine : formes pleines, aucune arête vive). Les anneaux sont posés exactement aux articulations (épaule, coude,
poignet, genou, cheville, cou) pour A07. Sur la tête, un bonnet en maille couvre tout le crâne (aucun cheveu) :
coque qui suit le crâne agrandi, sommet bombé, revers en bourrelet.

Repère (Blender, m) : origine entre les pieds au sol, regard vers −Y, côté gauche du personnage = +X, pose A.

Partie Python pure (géométrie, contrôles) utilisable sans scène ; partie Blender (matériaux, objets) en fin de
fichier.
"""

import hashlib
import math

from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import maison

EPS = 1e-9


# ====================================================================== configuration

def config():
    """Bloc `personnage` de maison.json."""
    return maison.donnees()["personnage"]


def _sans_description(d):
    return {k: v for k, v in d.items() if k != "description"}


def variantes():
    """{'V1': {...}, 'V2': {...}, 'V3': {...}} dans l'ordre de maison.json."""
    return _sans_description(config()["variantes"])


def materiaux_cfg():
    return _sans_description(config()["materiaux"])


class Proportions:
    """Mesures de base d'une variante (m). T = tête (menton -> sommet du bonnet), W = demi-largeur d'épaules,
    L = jambes (sol -> entrejambe), C = cou et torse (entrejambe -> menton), B = bras, P = pied."""

    def __init__(self, nom):
        v = variantes()[nom]
        self.nom = nom
        self.H = v["hauteur"]
        self.tetes = v["tetes"]
        self.T = self.H / self.tetes
        self.L = v["jambes"]
        self.W = v["epaules"] / 2.0
        self.B = v["bras"]
        self.P = v["pied"]
        self.menton = self.H - self.T
        self.C = self.menton - self.L
        cf = config()
        self.main = cf["mains"]["longueur"] * self.B
        tc = cf["torse"]
        self.z_col = self.menton - tc["col_sous_menton"] * self.T
        self.z_bas_sweat = self.L + tc["bas"] * self.C
        mc = cf["manches"]
        self.epaule = Vector((mc["epaule_x"] * self.W, 0.0, self.z_col - mc["epaule_sous_col"] * self.C))
        a = math.radians(mc["angle_deg"])
        self.dir_bras = Vector((math.sin(a), 0.0, -math.cos(a)))      # côté gauche (+X)
        self.poignet = self.epaule + self.dir_bras * self.B
        self.genou = cf["jambes"]["genou"] * self.L
        sc = cf["short"]
        self.ourlet = self.genou + sc["ourlet_au_dessus_genou"] * self.L
        self.x_jambe = sc["jambe_x"] * self.W
        bc = cf["baskets"]
        self.semelle = bc["semelle"] * self.P
        self.tige = bc["tige"] * self.P
        self.cheville = self.semelle + cf["jambes"]["cheville_dans_tige"] * self.tige


# ====================================================================== géométrie de base (pures)

def _se(c, p):
    """Superellipse : signe(c) |c|^(2/p)."""
    return math.copysign(abs(c) ** (2.0 / p), c)


def _perp(t, ref):
    u = ref - t * ref.dot(t)
    if u.length < 1e-6:
        ref = Vector((1.0, 0.0, 0.0)) if abs(t.x) < 0.9 else Vector((0.0, 1.0, 0.0))
        u = ref - t * ref.dot(t)
    return u.normalized()


class Piece:
    """Un volume du personnage : sommets (Vector), faces (tuples), famille (contrôles d'emboîtement), matériau."""

    def __init__(self, nom, famille, mat, sommets, faces, ferme=True):
        self.nom, self.famille, self.mat = nom, famille, mat
        self.v, self.f, self.ferme = sommets, faces, ferme

    def triangles(self):
        return sum(len(f) - 2 for f in self.f)

    def boite(self):
        return (Vector([min(p[i] for p in self.v) for i in range(3)]),
                Vector([max(p[i] for p in self.v) for i in range(3)]))

    def transformer(self, m):
        self.v = [m @ p for p in self.v]
        if m.determinant() < 0:
            self.f = [tuple(reversed(f)) for f in self.f]
        return self

    def copie(self, nom):
        return Piece(nom, self.famille, self.mat, [p.copy() for p in self.v], list(self.f), self.ferme)


def _volume(v, f):
    s = 0.0
    for fa in f:
        a = v[fa[0]]
        for i in range(1, len(fa) - 1):
            s += a.dot(v[fa[i]].cross(v[fa[i + 1]]))
    return s / 6.0


def _orienter(v, f):
    """Faces tournées vers l'extérieur (volume signé positif)."""
    return f if _volume(v, f) >= 0 else [tuple(reversed(x)) for x in f]


def loft(anneaux, n, p=2.0, debut=None, fin=None, phase=0.0):
    """Maillage fermé (ou ouvert sans debut/fin) le long d'anneaux (c, u, v, ru, rv) : section superellipse
    d'exposant p. Un anneau de rayons nuls est un pôle. debut / fin : (profondeur, k) : extrémité arrondie de k
    anneaux qui se resserrent en quart de cercle jusqu'à un pôle à `profondeur` au-delà du dernier anneau."""
    an = list(anneaux)

    def bout(a0, a1, cap):
        prof, k = cap
        c0, u, v, ru, rv = a0
        w = (c0 - a1[0]).normalized()
        res = []
        for i in range(1, k + 1):
            ang = i / (k + 1) * math.pi / 2
            res.append((c0 + w * prof * math.sin(ang), u, v, ru * math.cos(ang), rv * math.cos(ang)))
        res.append((c0 + w * prof, u, v, 0.0, 0.0))
        return res
    if debut is not None and len(an) > 1:
        an = list(reversed(bout(an[0], an[1], debut))) + an
    if fin is not None and len(an) > 1:
        an = an + bout(an[-1], an[-2], fin)
    sommets, rangs = [], []
    for (c, u, v, ru, rv) in an:
        if ru < EPS and rv < EPS:
            rangs.append([len(sommets)])
            sommets.append(c.copy())
            continue
        r = []
        for j in range(n):
            th = 2 * math.pi * j / n + phase
            r.append(len(sommets))
            sommets.append(c + u * (ru * _se(math.cos(th), p)) + v * (rv * _se(math.sin(th), p)))
        rangs.append(r)
    faces = []
    for a, b in zip(rangs, rangs[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            faces += [(a[0], b[(j + 1) % n], b[j]) for j in range(n)]
        elif len(b) == 1:
            faces += [(a[j], a[(j + 1) % n], b[0]) for j in range(n)]
        else:
            faces += [(a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]) for j in range(n)]
    ferme = len(rangs[0]) == 1 and len(rangs[-1]) == 1
    return sommets, (_orienter(sommets, faces) if ferme else faces), ferme


def cadres(points, ref):
    """Repères (t, u, v) transportés le long d'une polyligne, u initial perpendiculaire à t dans le plan de ref."""
    ts = []
    for i in range(len(points)):
        a = points[max(i - 1, 0)]
        b = points[min(i + 1, len(points) - 1)]
        ts.append((b - a).normalized())
    u = _perp(ts[0], Vector(ref))
    res = [(ts[0], u, ts[0].cross(u))]
    for i in range(1, len(points)):
        q = ts[i - 1].rotation_difference(ts[i])
        u = _perp(ts[i], q @ u)
        res.append((ts[i], u, ts[i].cross(u)))
    return res


def tube(points, rayons, n, p=2.0, debut=None, fin=None, ref=(0.0, 0.0, 1.0), aplat=1.0):
    """Loft le long d'une polyligne ; rayons (un par point) ; aplat = rv / ru."""
    an = []
    for pt, (t, u, v), r in zip(points, cadres(points, ref), rayons):
        an.append((pt, u, v, r, r * aplat))
    return loft(an, n, p, debut, fin)


def _interp(table, t, i):
    """Interpolation linéaire de la colonne i d'une table [[t, ...], ...] triée."""
    if t <= table[0][0]:
        return table[0][i]
    for a, b in zip(table, table[1:]):
        if t <= b[0]:
            k = (t - a[0]) / max(b[0] - a[0], EPS)
            return a[i] + (b[i] - a[i]) * k
    return table[-1][i]


def _interp_lisse(table, t, i):
    """Interpolation cubique monotone (Fritsch-Carlson) de la colonne i : courbe lisse qui passe par chaque point
    de la table sans dépasser ses valeurs (pas de bosse entre deux points)."""
    xs, ys = [r[0] for r in table], [r[i] for r in table]
    if t <= xs[0]:
        return ys[0]
    if t >= xs[-1]:
        return ys[-1]
    n = len(xs)
    d = [(ys[k + 1] - ys[k]) / max(xs[k + 1] - xs[k], EPS) for k in range(n - 1)]
    m = [d[0]] + [0.0 if d[k - 1] * d[k] <= 0 else 2.0 / (1.0 / d[k - 1] + 1.0 / d[k]) for k in range(1, n - 1)] + [d[-1]]
    k = max(j for j in range(n - 1) if xs[j] <= t)
    h = xs[k + 1] - xs[k]
    s = (t - xs[k]) / h
    return ((2 * s ** 3 - 3 * s ** 2 + 1) * ys[k] + (s ** 3 - 2 * s ** 2 + s) * h * m[k]
            + (-2 * s ** 3 + 3 * s ** 2) * ys[k + 1] + (s ** 3 - s ** 2) * h * m[k + 1])


def tore(c, rayon, tube_r, n, m, axe=(0.0, 0.0, 1.0)):
    """Tore fermé (col, ourlets) autour de l'axe."""
    a = Vector(axe).normalized()
    u = _perp(a, Vector((1.0, 0.0, 0.0)))
    w = a.cross(u)
    v = []
    for i in range(n):
        th = 2 * math.pi * i / n
        rad = u * math.cos(th) + w * math.sin(th)
        for j in range(m):
            ph = 2 * math.pi * j / m
            v.append(c + rad * (rayon + tube_r * math.cos(ph)) + a * (tube_r * math.sin(ph)))
    f = [(i * m + j, i * m + (j + 1) % m, ((i + 1) % n) * m + (j + 1) % m, ((i + 1) % n) * m + j)
         for i in range(n) for j in range(m)]
    return v, _orienter(v, f), True


def _arrondis(nom, ref_debut, ref_fin):
    """Extrémités arrondies d'une pièce (bloc `arrondis` de maison.json) : (profondeur, anneaux) du début et de
    la fin, profondeurs en part des mesures de référence données."""
    a = config()["arrondis"][nom]
    return (a[0] * ref_debut, a[1]), (a[2] * ref_fin, a[3])


def _piece(nom, famille, mat, geo):
    v, f, ferme = geo
    return Piece(nom, famille, mat, v, f, ferme)


def _miroir(pieces, suffixe_g=".L", suffixe_d=".R"):
    """Copie des pièces du côté gauche (+X) vers le côté droit (−X)."""
    m = Matrix.Scale(-1.0, 4, (1.0, 0.0, 0.0))
    return [pc.copie(pc.nom.replace(suffixe_g, suffixe_d)).transformer(m) for pc in pieces]


# ====================================================================== tête, bonnet, lunettes

class Crane:
    """Surface du crâne (profil de maison.json) : point(phi, t, echelle) ; phi = angle autour de Z depuis la face
    (0 = devant, −Y), t = 0 au menton … 1 au sommet du crâne."""

    def __init__(self, menton, T):
        c = config()["tete"]
        self.T, self.menton = T, menton
        self.h = c["crane_hauteur"] * T
        self.yc = c["centre_y"] * T
        self.p = c["exposant"]
        self.profil = c["profil"]
        self.zc = menton + 0.5 * self.h

    def rayons(self, t):
        return _interp_lisse(self.profil, t, 1) * self.T, _interp_lisse(self.profil, t, 2) * self.T

    def point(self, phi, t, echelle=1.0, monte=0.0):
        rx, ry = self.rayons(t)
        z = self.menton + t * self.h
        a = math.radians(phi)
        x = rx * _se(math.sin(a), self.p)
        y = -ry * _se(math.cos(a), self.p)
        return Vector((x * echelle, self.yc + y * echelle, self.zc + (z - self.zc) * echelle + monte))

    def dehors(self, p):
        return (p - Vector((0.0, self.yc, self.zc))).normalized()


def tete(pr, T):
    """Crâne (peau) et cou. T : taille de la tête utilisée (corrigée pour que le sommet du bonnet soit à H)."""
    c = config()["tete"]
    cr = Crane(pr.menton, T)
    an = []
    na = c["anneaux"]
    for k in range(na + 1):
        t = 0.5 * (1.0 - math.cos(math.pi * k / na))      # anneaux resserrés vers le menton et le sommet
        rx, ry = cr.rayons(t)
        an.append((Vector((0.0, cr.yc, pr.menton + t * cr.h)), Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)),
                   rx, ry))
    res = [_piece("tete", "tete", "peau", loft(an, c["segments"], c["exposant"]))]
    cc = c["cou"]
    z0, z1 = pr.menton - cc["dessous"] * T, pr.menton + cc["dessus"] * T
    pts = [Vector((0.0, cr.yc * 0.5, z0 + (z1 - z0) * k / 3)) for k in range(4)]
    r = cc["rayon"] * T
    res.append(_piece("cou", "cou", "peau", tube(pts, [r] * 4, cc["segments"], 2.0, *_arrondis("cou", r, r),
                                                 ref=(1.0, 0.0, 0.0))))
    return res, cr


def _bord_bonnet(phi):
    """t du crâne au bord du bonnet pour l'angle phi (degrés depuis la face), table symétrique de maison.json."""
    return _interp_lisse(config()["bonnet"]["bord"], abs(phi), 1)


def bonnet(cr):
    """Bonnet en maille qui couvre tout le crâne (aucun cheveu) : coque fermée (dessus = crâne agrandi, sommet
    bombé ; dessous caché dans la tête) et revers en bourrelet le long du bord."""
    c = config()["bonnet"]
    T, n, m = cr.T, c["segments"], c["anneaux"]
    ech = c["echelle"]
    ech_in = c["echelle_dedans"]
    bombe = Vector((0.0, -c["sommet_avance"] * T, c["sommet"] * T))

    def point(phi, u, e):
        tb = _bord_bonnet(phi)
        return cr.point(phi, tb + (1.0 - tb) * u, e) + bombe * (u ** 3)
    phis = [-180.0 + 360.0 * j / n for j in range(n)]
    v, f = [], []
    couches = []
    for e in (ech, ech_in):
        idx = []
        for k in range(m):
            idx.append([len(v) + j for j in range(n)])
            u = math.sin(0.5 * math.pi * k / m)          # anneaux resserrés vers le sommet (le crâne s'y arrondit vite)
            v += [point(phi, u, e) for phi in phis]
        pole = len(v)
        v.append(point(0.0, 1.0, e))
        couches.append((idx, pole))
    (ext, pe), (inn, pi) = couches
    for k in range(m - 1):
        for j in range(n):
            j2 = (j + 1) % n
            f.append((ext[k][j], ext[k][j2], ext[k + 1][j2], ext[k + 1][j]))
            f.append((inn[k][j], inn[k + 1][j], inn[k + 1][j2], inn[k][j2]))
    for j in range(n):
        j2 = (j + 1) % n
        f.append((ext[m - 1][j], ext[m - 1][j2], pe))
        f.append((inn[m - 1][j2], inn[m - 1][j], pi))
        f.append((ext[0][j2], ext[0][j], inn[0][j], inn[0][j2]))          # tranche du bord
    res = [Piece("bonnet", "bonnet", "bonnet", v, _orienter(v, f))]
    # revers : bourrelet (section superellipse hauteur × épaisseur) posé sur le bas du bonnet
    rc = c["revers"]
    h, ep, ms = rc["hauteur"] * T, rc["epaisseur"] * T, rc["segments"]
    sv = []
    for phi in phis:
        tc = _bord_bonnet(phi) + rc["monte"] * h / cr.h
        q = cr.point(phi, tc, ech)
        dt = 0.5 * h / cr.h                       # tangente à la surface : différence centrée sur la hauteur du revers
        haut = (cr.point(phi, tc + dt, ech) - cr.point(phi, tc - dt, ech)).normalized()
        dehors = cr.dehors(q)
        dehors = (dehors - haut * dehors.dot(haut)).normalized()
        centre = q + dehors * (rc["sortie"] * ep)
        for k in range(ms):
            a = 2 * math.pi * k / ms
            sv.append(centre + dehors * (ep / 2 * _se(math.cos(a), rc["exposant"]))
                      + haut * (h / 2 * _se(math.sin(a), rc["exposant"])))
    sf = [(j * ms + k, j * ms + (k + 1) % ms, ((j + 1) % n) * ms + (k + 1) % ms, ((j + 1) % n) * ms + k)
          for j in range(n) for k in range(ms)]
    res.append(Piece("revers", "revers", "bonnet", sv, _orienter(sv, sf)))
    return res


def lunettes(pr, cr):
    """Monture épaisse (tube autour de chaque verre), verres opaques bombés, pont, branches sous le bonnet."""
    c = config()["lunettes"]
    T = cr.T
    zl = pr.menton + c["hauteur_verres"] * T
    t_yeux = c["hauteur_verres"] * T / cr.h
    _, ry = cr.rayons(t_yeux)
    rx_y, _ = cr.rayons(t_yeux)
    ep, prof = c["epaisseur_monture"] * T, c["profondeur_monture"] * T
    y_f = cr.yc - ry - c["devant_visage"] * T - prof / 2
    a, b, p = c["demi_largeur"] * T, c["demi_hauteur"] * T, c["carre"]
    n = c["segments"]
    res = []
    info = {"verres": []}
    for cote, sx in (("L", 1.0), ("R", -1.0)):
        cx = sx * c["ecart"] * T
        centre = Vector((cx, y_f, zl))
        # monture : loft fermé (anneau de section superellipse le long du contour du verre)
        contour = []
        for j in range(n):
            th = 2 * math.pi * j / n
            contour.append(Vector((cx + a * _se(math.cos(th), p), y_f, zl + b * _se(math.sin(th), p))))
        sommets, faces = [], []
        m_sec = 8
        for j, q in enumerate(contour):
            tg = (contour[(j + 1) % n] - contour[j - 1]).normalized()
            dedans = Vector((0.0, -1.0, 0.0)).cross(tg)
            if dedans.dot(centre - q) < 0:
                dedans = -dedans
            for k in range(m_sec):
                ph = 2 * math.pi * k / m_sec
                sommets.append(q + dedans * (ep / 2 * _se(math.cos(ph), c["exposant_section"]))
                               + Vector((0.0, 1.0, 0.0)) * (prof / 2 * _se(math.sin(ph), c["exposant_section"])))
        for j in range(n):
            for k in range(m_sec):
                faces.append((j * m_sec + k, j * m_sec + (k + 1) % m_sec, ((j + 1) % n) * m_sec + (k + 1) % m_sec,
                              ((j + 1) % n) * m_sec + k))
        res.append(Piece(f"monture.{cote}", "monture", "monture", sommets, _orienter(sommets, faces)))
        # verre : disque bombé vers l'avant (opaque), bord pris dans la monture
        an = [(centre + Vector((0.0, prof * c["verre_arriere"], 0.0)), Vector((1.0, 0.0, 0.0)),
               Vector((0.0, 0.0, 1.0)), a, b),
              (centre + Vector((0.0, -prof * c["verre_avant"], 0.0)), Vector((1.0, 0.0, 0.0)),
               Vector((0.0, 0.0, 1.0)), a, b)]
        res.append(_piece(f"verre.{cote}", "verre", "verres",
                          loft(an, n, p, *_arrondis("verre", prof, c["bombe_verre"] * T))))
        info["verres"].append({"cote": cote, "centre": centre.copy(), "a": a, "b": b, "p": p})
        # branche : du coin extérieur haut vers le côté de la tête, puis vers l'arrière (sous le bonnet)
        bc = c["branches"]
        x_ext = sx * (abs(cx) + a)
        z_b = zl + bc["sur_verre"] * b
        x_cote = sx * (rx_y + bc["jeu_tete"] * ep)      # contre la tempe, sous le bonnet
        pts = [Vector((x_ext, y_f, z_b)), Vector((x_cote, cr.yc - bc["coude_y"] * T, z_b)),
               Vector((x_cote, y_f + bc["recul"] * T, z_b - bc["descente"] * T))]
        fins = [pts[0]]
        for s0, s1 in zip(pts, pts[1:]):
            for k in range(1, 4):
                fins.append(s0.lerp(s1, k / 3))
        res.append(_piece(f"branche.{cote}", "branche", "monture",
                          tube(fins, [bc["hauteur"] * T / 2] * len(fins), 8, c["exposant_section"],
                               *_arrondis("branche", ep, ep),
                               ref=(0.0, 0.0, 1.0), aplat=bc["largeur"] / bc["hauteur"])))
    pc = c["pont"]
    xi = c["ecart"] * T - a
    zp = zl + pc["sur_verre"] * b
    pts = [Vector((-xi - ep * pc["accroche"], y_f, zp)), Vector((0.0, y_f - pc["avance"] * T, zp)),
           Vector((xi + ep * pc["accroche"], y_f, zp))]
    res.append(_piece("pont", "pont", "monture", tube(pts, [pc["hauteur"] * T / 2] * 3, 8, c["exposant_section"],
                                                      *_arrondis("pont", ep, ep), ref=(0.0, 0.0, 1.0),
                                                      aplat=pc["largeur"] / pc["hauteur"])))
    info["y_monture"] = y_f
    return res, info


# ====================================================================== corps

def torse(pr):
    """Sweat ample (bas côtelé, épaules tombantes) et col rond."""
    c = config()["torse"]
    W = pr.W
    cc = config()["tete"]["cou"]
    rc = (cc["rayon"] + c["col"]["tube"] + c["col"]["jeu"]) * pr.T
    an = []
    prof = c["profil"]
    for i, (t, dx, dy) in enumerate(prof):
        z = pr.z_bas_sweat + t * (pr.z_col - pr.z_bas_sweat)
        rx, ry = dx * W, dy * W
        if i == len(prof) - 1:
            rx = ry = rc
        an.append((Vector((0.0, 0.0, z)), Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), rx, ry))
    res = [_piece("sweat", "sweat", "sweat", loft(an, c["segments"], c["exposant"],
                                                  *_arrondis("sweat", prof[0][2] * W, pr.T)))]
    cl = c["col"]
    res.append(_piece("col", "col", "sweat", tore(Vector((0.0, 0.0, pr.z_col)), rc, cl["tube"] * pr.T,
                                                  cl["segments"], cl["anneaux"])))
    return res


def bras(pr):
    """Manche gauche (épaule tombante, pose A) et main en moufle avec pouce ; le côté droit en miroir."""
    mc = config()["manches"]
    hc = config()["mains"]
    W, d = pr.W, pr.dir_bras
    u = Vector((d.z, 0.0, -d.x)) * -1.0          # perpendiculaire à d dans le plan XZ (vers le haut / l'extérieur)
    lg = pr.B + mc["couvre_main"] * pr.main
    ts = sorted(set([r[0] for r in mc["rayons"]] + [0.5 * pr.B / lg, pr.B / lg]))
    an = []
    for t in ts:
        r = _interp(mc["rayons"], t, 1) * W
        an.append((pr.epaule + d * (t * lg), u, Vector((0.0, -1.0, 0.0)), r, r))
    res = [_piece("manche.L", "manche", "sweat", loft(an, mc["segments"], 2.0,
                                                      *_arrondis("manche", mc["rayons"][0][1] * W, mc["rayons"][-1][1] * W)))]
    # main : la paume (plate selon u, large selon Y) sort de la manchette
    hl = pr.main
    larg, ep = hc["largeur"] * hl / 2, hc["epaisseur"] * hl / 2
    an = [(pr.poignet + d * (t * hl), u, Vector((0.0, -1.0, 0.0)), ep * e, larg * l) for t, l, e in hc["profil"]]
    res.append(_piece("main.L", "main", "peau", loft(an, hc["segments"], hc["exposant"], *_arrondis("main", ep, hl))))
    pc = hc["pouce"]
    base = pr.poignet + d * (pc["position"] * hl) + Vector((0.0, -pc["decale"][0] * larg, 0.0)) - u * (pc["decale"][1] * ep)
    a = math.radians(pc["angle_deg"])
    dp = (d * math.cos(a) + Vector((0.0, -1.0, 0.0)) * math.sin(a)).normalized()
    pts = [base + dp * (pc["longueur"] * hl * k / 3) for k in range(4)]
    rp = pc["rayon"] * hl
    res.append(_piece("pouce.L", "pouce", "peau", tube(pts, [rp * e for e in pc["effile"]], 8, 2.0,
                                                       *_arrondis("pouce", rp, rp), ref=(0.0, -1.0, 0.0))))
    return res + _miroir(res)


def short(pr):
    """Short cargo : bassin (sous le sweat), deux jambes larges, poches latérales à rabat."""
    c = config()["short"]
    W, L = pr.W, pr.L
    z_t = L + c["taille"] * pr.C
    an = []
    for z, k in ((z_t, c["bassin_haut"]), (L + 0.5 * (z_t - L), 1.0), (L, 1.0)):
        an.append((Vector((0.0, 0.0, z)), Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)),
                   c["bassin_largeur"] * W * k, c["bassin_profondeur"] * W * k))
    res = [_piece("bassin", "bassin", "short", loft(an, c["segments"], c["bassin_exposant"],
                                                    *_arrondis("bassin", W, L)))]
    x = pr.x_jambe
    z_h = pr.ourlet
    z_top = L + c["jambe_haut"] * pr.C
    r0, r1 = c["jambe_rayon_haut"] * W, c["jambe_rayon_bas"] * W
    zs = [z_top + (z_h - z_top) * k / 4 for k in range(5)]
    an = [(Vector((x, 0.0, z)), Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)),
           r0 + (r1 - r0) * k / 4, (r0 + (r1 - r0) * k / 4) * c["jambe_profondeur"]) for k, z in enumerate(zs)]
    gauche = [_piece("jambe_short.L", "jambe_short", "short", loft(an, c["segments"], c["jambe_exposant"],
                                                                     *_arrondis("jambe_short", r0, r1)))]
    pc = c["poche"]
    lsh = z_top - z_h
    hp, wp, ep = pc["hauteur"] * lsh, pc["largeur"] * 2 * r1, pc["epaisseur"] * L
    zp = z_h + pc["centre"] * lsh
    xr = x + r0 + (r1 - r0) * (1 - pc["centre"])          # surface extérieure de la jambe du short
    cp = Vector((xr + ep * pc["sortie"], 0.0, zp))
    an = [(cp + Vector((0.0, 0.0, -hp / 2)), Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), ep, wp / 2),
          (cp + Vector((0.0, 0.0, hp / 2)), Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), ep, wp / 2)]
    gauche.append(_piece("poche.L", "poche", "short", loft(an, 12, pc["exposant"], *_arrondis("poche", ep, ep))))
    hr = pc["rabat_hauteur"] * lsh
    cr_ = cp + Vector((ep * (pc["rabat_recul"] + pc["rabat_debord"]), 0.0, hp / 2 - hr / 2 + pc["rabat_monte"] * hr))
    er = ep * pc["rabat_epaisseur"]
    an = [(cr_ + Vector((0.0, 0.0, -hr / 2)), Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), er,
           wp / 2 * (1 + pc["rabat_debord"])),
          (cr_ + Vector((0.0, 0.0, hr / 2)), Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), er,
           wp / 2 * (1 + pc["rabat_debord"]))]
    gauche.append(_piece("rabat.L", "rabat", "short", loft(an, 12, pc["exposant"], *_arrondis("rabat", ep, ep))))
    return res + gauche + _miroir(gauche)


def jambes(pr):
    """Jambe (peau) de la cheville à l'intérieur du short, chaussette mi-mollet, basket montante (tige, semelle,
    bout rapporté) ; côté droit en miroir."""
    c = config()["jambes"]
    bc = config()["baskets"]
    W, L, P = pr.W, pr.L, pr.P
    x = pr.x_jambe
    z0 = pr.semelle + c["bas_dans_tige"] * pr.tige
    z1 = pr.ourlet + c["haut_dans_short"] * L
    zs = sorted(set([z0 + (z1 - z0) * k / 6 for k in range(7)] + [pr.genou, pr.cheville]))
    zs = [z for z in zs if z0 - 1e-9 <= z <= z1 + 1e-9]

    def rayon(z):
        return _interp(c["rayons"], (z - z0) / (z1 - z0), 1) * W
    an = [(Vector((x, 0.0, z)), Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), rayon(z), rayon(z)) for z in zs]
    g = [_piece("jambe.L", "jambe", "peau", loft(an, c["segments"], 2.0,
                                                 *_arrondis("jambe", rayon(z0), rayon(z1))))]
    zc = c["chaussette_haut"] * L
    e = c["chaussette_ep"] * L
    zs_c = [z0 + (zc - z0) * k / 4 for k in range(5)]
    an = [(Vector((x, 0.0, z)), Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), rayon(z) + e, rayon(z) + e)
          for z in zs_c]
    g.append(_piece("chaussette.L", "chaussette", "chaussettes", loft(an, c["segments"], 2.0,
                                                                      *_arrondis("chaussette", e, e))))
    # basket : sections le long de −Y (talon -> bout)
    prof = bc["profil"]
    larg = bc["largeur"] * P / 2
    y_talon = bc["axe_cheville"] * P

    def section(s, ech_l=1.0, ech_h=1.0, dz=0.0):
        hl = _interp(prof, s, 1) * larg * ech_l
        h = _interp(prof, s, 2) * pr.tige * ech_h
        zc_ = pr.semelle + bc["centre_section"] * h + dz
        return (Vector((x, y_talon - s * P, zc_)), Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0)), hl,
                bc["demi_hauteur_section"] * h)
    ss = [r[0] for r in prof if r[0] < 1.0]
    an = [section(s) for s in ss]
    g.append(_piece("tige.L", "tige", "baskets", loft(an, bc["segments"], bc["exposant"],
                                                      *_arrondis("tige", P, P))))
    # semelle : même contour élargi, épaisseur constante
    d = bc["debord_semelle"]
    an = []
    for s in ss:
        hl = _interp(prof, s, 1) * larg * (1 + d)
        y = y_talon + d * P * 0.5 - s * P * (1 + d)
        an.append((Vector((x, y, pr.semelle / 2)), Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0)), hl,
                   pr.semelle / 2))
    g.append(_piece("semelle.L", "semelle", "semelle", loft(an, bc["segments"], bc["semelle_exposant"],
                                                            *_arrondis("semelle", P, P))))
    # bout rapporté
    sb = [bc["bout"] + (s - bc["bout"]) for s in ss if s >= bc["bout"]]
    sb = [bc["bout"]] + [s for s in sb if s > bc["bout"]]
    an = [section(s, bc["bout_echelle"][0], bc["bout_echelle"][1], -bc["bout_descente"] * P) for s in sb]
    g.append(_piece("bout.L", "bout", "semelle", loft(an, bc["segments"], bc["exposant"],
                                                      *_arrondis("bout", P, P))))
    return g + _miroir(g)


# ====================================================================== assemblage

def construire_pieces(nom):
    """Toutes les pièces d'une variante (Python pur). La tête est construite deux fois : la 2e avec T corrigé
    pour que le sommet du bonnet soit exactement à la hauteur de la variante (menton fixe)."""
    pr = Proportions(nom)
    corps = torse(pr) + bras(pr) + short(pr) + jambes(pr)

    def groupe(T):
        tp, cr = tete(pr, T)
        bo = bonnet(cr)
        lu, info = lunettes(pr, cr)
        return tp + bo + lu, cr, info
    g, cr, info = groupe(pr.T)
    haut = max(p.z for pc in g for p in pc.v)
    correction = pr.T / (haut - pr.menton)
    g, cr, info = groupe(pr.T * correction)
    info["correction_tete"] = correction
    info["T_construction"] = pr.T * correction
    info["crane"] = cr
    return pr, corps + g, info


def empreinte(pieces):
    h = hashlib.sha256()
    nv = nt = 0
    for pc in pieces:
        h.update(pc.nom.encode())
        for p in pc.v:
            h.update(("%.6f %.6f %.6f;" % (p.x, p.y, p.z)).encode())
        for f in pc.f:
            h.update((",".join(map(str, f)) + ";").encode())
        nv += len(pc.v)
        nt += pc.triangles()
    return h.hexdigest()[:16], nv, nt


# ====================================================================== contrôles (Python pur)

def emboitements():
    return {frozenset(p) for p in config()["emboitements"]}


def _bvh(pc):
    return BVHTree.FromPolygons([tuple(p) for p in pc.v], pc.f)


def _chevauche(b1, b2, marge=0.0):
    return all(b1[0][i] - marge <= b2[1][i] and b2[0][i] - marge <= b1[1][i] for i in range(3))


def penetrations(pieces):
    """Pour chaque paire de pièces dont les familles ne sont pas déclarées emboîtées : profondeur maximale des
    sommets de l'une à l'intérieur de l'autre (pièce fermée), par la normale de la face la plus proche."""
    emb = emboitements()
    arbres = {pc.nom: _bvh(pc) for pc in pieces if pc.ferme}
    boites = {pc.nom: pc.boite() for pc in pieces}
    res = []
    for a in pieces:
        for b in pieces:
            if a is b or not b.ferme:
                continue
            if frozenset((a.famille, b.famille)) in emb:      # paire déclarée (une même famille : {famille})
                continue
            if not _chevauche(boites[a.nom], boites[b.nom]):
                continue
            t = arbres[b.nom]
            pire = (0.0, None)
            for p in a.v:
                if not (boites[b.nom][0].x <= p.x <= boites[b.nom][1].x and boites[b.nom][0].y <= p.y <= boites[b.nom][1].y
                        and boites[b.nom][0].z <= p.z <= boites[b.nom][1].z):
                    continue
                loc, nrm, _, dist = t.find_nearest(p)
                if loc is None:
                    continue
                if (p - loc).dot(nrm) < 0 and dist > pire[0]:
                    pire = (dist, p.copy())
            if pire[0] > 0:
                res.append((pire[0], a.nom, b.nom, pire[1]))
    res.sort(key=lambda r: -r[0])
    return res


def visibilite_verres(pieces, info, azimut_deg, grille=7):
    """Part des rayons tirés depuis une caméra horizontale (azimut depuis la face) vers une grille de points de
    chaque verre qui touchent d'abord un verre."""
    arbres = [(pc, _bvh(pc)) for pc in pieces if pc.ferme]
    a = math.radians(azimut_deg)
    d = Vector((-math.sin(a), math.cos(a), 0.0))
    res = {}
    for v in info["verres"]:
        tot = ok = 0
        for i in range(grille):
            for j in range(grille):
                th = 2 * math.pi * i / grille
                r = 0.75 * (j + 1) / grille
                q = v["centre"] + Vector((v["a"] * r * _se(math.cos(th), v["p"]), 0.0, v["b"] * r * _se(math.sin(th), v["p"])))
                o = q - d * 3.0
                best = (1e9, None)
                for pc, t in arbres:
                    loc, _, _, dist = t.ray_cast(o, d, 6.0)
                    if loc is not None and dist < best[0]:
                        best = (dist, pc)
                tot += 1
                ok += 1 if best[1] is not None and best[1].famille == "verre" else 0
        res[v["cote"]] = ok / tot
    return res


def tranche_x(pieces, familles, z):
    """Étendue en X de la coupe des pièces des familles données par le plan horizontal z (arêtes qui le
    traversent)."""
    xs = []
    for pc in pieces:
        if pc.famille not in familles:
            continue
        for f in pc.f:
            for i in range(len(f)):
                a, b = pc.v[f[i]], pc.v[f[(i + 1) % len(f)]]
                if (a.z - z) * (b.z - z) <= 0 and abs(a.z - b.z) > EPS:
                    xs.append(a.x + (b.x - a.x) * (z - a.z) / (b.z - a.z))
    return (min(xs), max(xs)) if xs else (0.0, 0.0)


# ====================================================================== Blender

def creer_materiaux():
    import materiaux
    res = {}
    for cle, v in materiaux_cfg().items():
        m = bpy_materiau(materiaux, cle, v)
        res[cle] = m
    return res


def bpy_materiau(materiaux, cle, v):
    m = materiaux.pbr_materiau(f"MAT_personnage_{cle}", couleur=v["couleur"], rugosite=v["rugosite"])
    return m


def objets(pieces, col, mats, prefixe, parent=None):
    """Un objet maillé par pièce (lissé à l'ombrage), parenté à `parent`."""
    import bpy
    res = []
    for pc in pieces:
        me = bpy.data.meshes.new(f"{prefixe}__{pc.nom}")
        me.from_pydata([tuple(p) for p in pc.v], [], pc.f)
        me.validate()
        me.materials.append(mats[pc.mat])
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        o = bpy.data.objects.new(f"{prefixe}__{pc.nom}", me)
        o["famille"] = pc.famille
        col.objects.link(o)
        if parent is not None:
            o.parent = parent
        res.append(o)
    return res
