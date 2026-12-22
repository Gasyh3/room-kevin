"""Personnage de Kevin's Room (A05 : silhouette et style, trois variantes de proportions ; A06 : modèle fini de la
variante retenue, UV et carte de normales ; réutilisable par A07 et A08).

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

A06 : quand maison.json porte le bloc `personnage.details` (et qu'il n'est pas figé), construire_pieces() rend le
modèle fini. Chaque pièce garde alors sa grille (anneaux × colonnes) : les UV sont un rectangle par pièce détaillée,
rangés sans chevauchement dans une seule image, et la carte de normales est calculée texel par texel à partir du
relief (côtes, plis, coutures, sillons) décrit en mètres dans maison.json. Les étapes archivées (a05_personnage)
appellent figer("figees_avant_a06") dans leur main() : elles relisent les valeurs d'A05.
"""

import hashlib
import math

from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import maison

EPS = 1e-9


# ====================================================================== configuration

_fige = {"cle": None, "bloc": None}      # A06 : valeurs figées en vigueur (voir figer)


def _superposer(base, dessus):
    """Copie de `base` où les valeurs de `dessus` remplacent les siennes (récursif dans les dictionnaires ; null :
    clé absente, sauf au premier niveau où elle vaut None)."""
    res = dict(base)
    for k, v in dessus.items():
        if isinstance(v, dict) and isinstance(res.get(k), dict):
            res[k] = _superposer(res[k], v)
        elif v is None:
            res.pop(k, None)
        else:
            res[k] = v
    return res


def figer(cle):
    """A06 : pour la suite du processus, config() lit les valeurs figées `cle` (ex. `figees_avant_a06`) par-dessus
    le bloc courant ; None : valeurs courantes. Même principe que maison.figer() : à appeler dans un main(), jamais
    à l'import."""
    bloc = maison.donnees()["personnage"]
    _fige["cle"] = cle
    _fige["bloc"] = None if cle is None else _superposer(bloc, _sans_description(bloc[cle]))


def config():
    """Bloc `personnage` de maison.json (valeurs figées si figer() a été appelé)."""
    return _fige["bloc"] or maison.donnees()["personnage"]


def details():
    """A06 : bloc `details` du modèle fini, None si les valeurs sont figées à A05."""
    return config().get("details")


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
        self.uvp = None        # A06 : par face, coordonnées (colonne, rang) de chaque coin dans la grille
        self.grille = None     # A06 : (rangs d'indices de sommets, colonnes, fermée sur elle-même)
        self.carte = None      # A06 : relief de la pièce (voir cartes)
        self.uv = None         # A06 : par face, UV de chaque coin
        self.bouchons = []     # A07 : faces de contrôle seulement (jamais exportées) qui ferment une pièce ouverte et cachée
        self.rangs = None      # A07 : rangs repères de la culotte (entrejambe, ourlet)
        self.soude = set()     # A07 : sommets communs avec la pièce de l'autre côté (plan x = 0), soudés dans le maillage

    def triangles(self):
        return sum(len(f) - 2 for f in self.f)

    def boite(self):
        return (Vector([min(p[i] for p in self.v) for i in range(3)]),
                Vector([max(p[i] for p in self.v) for i in range(3)]))

    def transformer(self, m):
        self.v = [m @ p for p in self.v]
        if m.determinant() < 0:
            self.f = [tuple(reversed(f)) for f in self.f]
            self.bouchons = [tuple(reversed(f)) for f in self.bouchons]
            if self.uvp is not None:
                self.uvp = [tuple(reversed(c)) if c else None for c in self.uvp]
        return self

    def copie(self, nom):
        res = Piece(nom, self.famille, self.mat, [p.copy() for p in self.v], list(self.f), self.ferme)
        res.uvp = None if self.uvp is None else list(self.uvp)
        res.grille, res.carte = self.grille, self.carte
        res.rangs = self.rangs
        res.bouchons, res.soude = list(self.bouchons), set(self.soude)
        return res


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
        m_sec = c.get("segments_section", 8)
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
            pas = bc.get("pas", 3)
            for k in range(1, pas + 1):
                fins.append(s0.lerp(s1, k / pas))
        res.append(_piece(f"branche.{cote}", "branche", "monture",
                          tube(fins, [bc["hauteur"] * T / 2] * len(fins), m_sec, c["exposant_section"],
                               *_arrondis("branche", ep, ep),
                               ref=(0.0, 0.0, 1.0), aplat=bc["largeur"] / bc["hauteur"])))
    pc = c["pont"]
    xi = c["ecart"] * T - a
    zp = zl + pc["sur_verre"] * b
    pts = [Vector((-xi - ep * pc["accroche"], y_f, zp)), Vector((0.0, y_f - pc["avance"] * T, zp)),
           Vector((xi + ep * pc["accroche"], y_f, zp))]
    res.append(_piece("pont", "pont", "monture", tube(pts, [pc["hauteur"] * T / 2] * 3, m_sec, c["exposant_section"],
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


# ====================================================================== A06 : modèle fini (géométrie)

X, Y, Z = Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0))


def _mailler(nom, famille, mat, sommets, rangs, cyclique, vers=None):
    """Pièce à partir d'une grille : `rangs` = listes d'indices de sommets, un pôle étant un rang d'un seul indice.
    Garde pour chaque coin de face sa place (colonne, rang) : c'est le dépliage UV. Pièce fermée orientée par son
    volume ; pièce ouverte (plaque) orientée du côté de `vers`, fonction (centre de face) -> direction du dehors."""
    n = max(len(r) for r in rangs)
    cols = n if cyclique else n - 1
    faces, uvp = [], []
    for i, (r0, r1) in enumerate(zip(rangs, rangs[1:])):
        for j in range(cols):
            coins = []
            for r, b, k in ((r0, i, j), (r0, i, j + 1), (r1, i + 1, j + 1), (r1, i + 1, j)):
                pole = len(r) == 1
                s = r[0] if pole else r[k % n]
                if s not in [c[0] for c in coins]:
                    coins.append((s, (j + 0.5 if pole else k, b)))
            if len(coins) >= 3:
                faces.append(tuple(c[0] for c in coins))
                uvp.append(tuple(c[1] for c in coins))
    if vers is None:
        inverse = _volume(sommets, faces) < 0
    else:
        s = 0.0
        for f in faces:
            a, b, c = (sommets[f[k]] for k in (0, 1, 2))
            s += (b - a).cross(c - a).dot(vers((a + b + c) / 3))
        inverse = s < 0
    if inverse:
        faces = [tuple(reversed(f)) for f in faces]
        uvp = [tuple(reversed(c)) for c in uvp]
    pc = Piece(nom, famille, mat, sommets, faces, vers is None)
    pc.uvp, pc.grille = uvp, (rangs, n, cyclique)
    return pc


def _loft_fini(nom, famille, mat, anneaux, n, p=2.0, debut=None, fin=None, phase=0.0):
    """Comme loft(), en gardant la grille. debut / fin : extrémité arrondie (profondeur, anneaux), ou bas ouvert
    ("creux", échelle du rayon intérieur, profondeur en m) : le bord se retourne vers l'intérieur. Renvoie la pièce
    et le numéro du premier anneau donné (les anneaux de `debut` passent devant)."""
    an = list(anneaux)

    def bout(a0, a1, cap):
        c0, u, v, ru, rv = a0
        w = (c0 - a1[0]).normalized()
        if cap[0] == "creux":
            _, k, prof = cap
            return [(c0, u, v, ru * k, rv * k), (c0 - w * prof, u, v, ru * k, rv * k), (c0 - w * prof, u, v, 0.0, 0.0)]
        prof, k = cap
        res = []
        for i in range(1, k + 1):
            ang = i / (k + 1) * math.pi / 2
            res.append((c0 + w * prof * math.sin(ang), u, v, ru * math.cos(ang), rv * math.cos(ang)))
        return res + [(c0 + w * prof, u, v, 0.0, 0.0)]
    premier = 0
    if debut is not None:
        tete_ = list(reversed(bout(an[0], an[1], debut)))
        premier = len(tete_)
        an = tete_ + an
    if fin is not None:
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
    return _mailler(nom, famille, mat, sommets, rangs, True), premier


def _plaque(nom, famille, mat, surface, cfg, vers):
    """Plaque bombée posée sur une surface(x, y) (x, y dans [-1, 1]) : coins arrondis, bord rentré sous la surface
    de cfg["dessous"] m. Pièce ouverte au dos (caché)."""
    nu, nv = cfg["grille"]
    e, bo, coins, bord, sous = cfg["epaisseur"], cfg["bombe"], cfg["coins"], cfg["bord"], cfg["dessous"]

    def lieu(x, y, hors):
        k = 1.0 - coins * (x * y) ** 4
        x, y = x * k, y * k
        d = 1e-3
        q = surface(x, y)
        nrm = (surface(x + d, y) - surface(x - d, y)).cross(surface(x, y + d) - surface(x, y - d)).normalized()
        if nrm.dot(vers(q)) < 0:
            nrm = -nrm
        return q + nrm * hors
    sommets, rangs = [], []
    for i in range(-1, nv + 2):
        r = []
        for j in range(-1, nu + 2):
            dedans = 0 <= i <= nv and 0 <= j <= nu
            x = 2.0 * min(max(j, 0), nu) / nu - 1.0
            y = 2.0 * min(max(i, 0), nv) / nv - 1.0
            if dedans:
                h = e + bo * (1 - x * x) * (1 - y * y)
            else:
                x *= 1 + bord
                y *= 1 + bord
                h = -sous
            r.append(len(sommets))
            sommets.append(lieu(x, y, h))
        rangs.append(r)
    return _mailler(nom, famille, mat, sommets, rangs, False, vers)


class CraneFini(Crane):
    """Crâne d'A05 avec des joues et un menton doux (bosses de details.visage)."""

    def bosses(self, phi, t):
        d = details()["visage"]
        s = 0.0
        for (a, la, tb, lt, h), cotes in ((d["joues"], (1, -1)), (d["menton"], (1,))):
            for c in cotes:
                e = (phi - c * a + 180.0) % 360.0 - 180.0
                s += h * math.exp(-(e / la) ** 2 - ((t - tb) / lt) ** 2)
        return s * self.T


def tete_finie(pr, T):
    """Crâne à joues et menton doux, sans les anneaux cachés sous le bonnet ; cou d'A05."""
    c, d = config()["tete"], details()["visage"]
    cr = CraneFini(pr.menton, T)
    na, n = d["anneaux"], c["segments"]
    ts = [0.5 * (1.0 - math.cos(math.pi * k / na)) for k in range(na + 1)]
    ts = [t for t in ts if t <= d["cache_dessus"]] + [1.0]
    sommets, rangs = [], []
    for t in ts:
        if t in (0.0, 1.0):
            rangs.append([len(sommets)])
            sommets.append(cr.point(0.0, t))
            continue
        r = []
        for j in range(n):
            phi = -180.0 + 360.0 * j / n
            q = cr.point(phi, t)
            r.append(len(sommets))
            sommets.append(q + cr.dehors(q) * cr.bosses(phi, t))
        rangs.append(r)
    crane = _mailler("tete", "tete", "peau", sommets, rangs, True)
    cou = tete(pr, T)[0][1]
    return [crane, cou], cr


def bonnet_fini(cr):
    """Bonnet ample : dessus renflé au-dessus du revers et légèrement ondulé, dedans simplifié (moins de côtés et
    d'anneaux, caché dans la tête), revers épais d'épaisseur un peu irrégulière. Côtes en carte de normales."""
    c, d = config()["bonnet"], details()["bonnet"]
    T, n, m = cr.T, c["segments"], d["anneaux"]
    n2, m2 = d["segments_dedans"], d["anneaux_dedans"]
    bombe = Vector((0.0, -c["sommet_avance"] * T, c["sommet"] * T))
    t_d, e_d = d["dome"]
    rx_d, ry_d = cr.rayons(t_d)

    def dome(phi, t, e):
        """Au-dessus de t_d, coupole ronde (superellipse) au lieu du profil du crâne, qui finit en pointe."""
        if t <= t_d:
            return cr.point(phi, t, e)
        k = max(0.0, 1.0 - ((t - t_d) / (1.0 - t_d)) ** e_d) ** (1.0 / e_d)
        a, q = math.radians(phi), cr.point(phi, t, e)
        return Vector((rx_d * k * _se(math.sin(a), cr.p) * e, cr.yc - ry_d * k * _se(math.cos(a), cr.p) * e, q.z))

    def ondule(phi, u):
        return math.sin(math.radians(d["mou_ondes"] * phi) + 1.0) * math.sin(math.pi * u)

    def point(phi, u, dehors):
        tb = _bord_bonnet(phi)
        e = c["echelle_dedans"]
        if dehors:
            x = u / d["renfle_u"]
            e = c["echelle"] + d["renfle"] * (x * math.exp(1.0 - x)) ** 2
        q = dome(phi, tb + (1.0 - tb) * u, e) + bombe * (u ** 3)
        return q + cr.dehors(q) * (d["mou"] * T * ondule(phi, u)) if dehors else q
    sommets, rangs = [], []
    us = [math.sin(0.5 * math.pi * k / m) for k in range(m)]
    for u in us:
        rangs.append([len(sommets) + j for j in range(n)])
        sommets += [point(-180.0 + 360.0 * j / n, u, True) for j in range(n)]
    rangs.append([len(sommets)])
    sommets.append(point(0.0, 1.0, True))
    pc = _mailler("bonnet", "bonnet", "bonnet", sommets, rangs, True, vers=lambda q: cr.dehors(q))
    # dedans : mêmes bords, moitié moins de côtés, relié au bord du dessus
    v, f = pc.v, pc.f
    base = []
    for k in range(m2):
        base.append([len(v) + j for j in range(n2)])
        u = math.sin(0.5 * math.pi * k / m2)
        v += [point(-180.0 + 360.0 * j / n2, u, False) for j in range(n2)]
    pole = len(v)
    v.append(point(0.0, 1.0, False))
    r = n // n2
    dedans = []
    for j in range(n2):
        j2 = (j + 1) % n2
        for k in range(m2 - 1):
            dedans.append((base[k][j], base[k + 1][j], base[k + 1][j2], base[k][j2]))
        dedans.append((base[m2 - 1][j2], base[m2 - 1][j], pole))
        ext = [rangs[0][(j * r + i) % n] for i in range(r + 1)]
        for i in range(r):                                   # bord : éventail du côté intérieur vers le dessus
            dedans.append((ext[i + 1], ext[i], base[0][j] if i < (r + 1) // 2 else base[0][j2]))
        dedans.append((ext[(r + 1) // 2], base[0][j], base[0][j2]))
    pc.f = f + dedans
    pc.uvp = pc.uvp + [None] * len(dedans)
    pc.ferme = True
    if _volume(pc.v, pc.f) < 0:
        raise ValueError("bonnet : faces retournées")
    larg = 2 * math.pi * c["echelle"] * T * max(r[1] for r in cr.profil)
    pc.carte = {"relief": _relief_bonnet, "b": (0, m), "t": us + [1.0], "infos": {"tour": larg}}
    res = [pc]
    # revers : bourrelet mou
    rc = c["revers"]
    h, ep, ms = rc["hauteur"] * T, rc["epaisseur"] * T, d["revers_segments"]
    sv = []
    for k in range(ms):
        a = math.pi + 2 * math.pi * k / ms                    # couture UV au dos du revers (contre le bonnet)
        for j in range(n):
            phi = -180.0 + 360.0 * j / n
            tc = _bord_bonnet(phi) + rc["monte"] * h / cr.h
            q = cr.point(phi, tc, c["echelle"])
            dt = 0.5 * h / cr.h
            haut = (cr.point(phi, tc + dt, c["echelle"]) - cr.point(phi, tc - dt, c["echelle"])).normalized()
            dehors = cr.dehors(q)
            dehors = (dehors - haut * dehors.dot(haut)).normalized()
            centre = q + dehors * (rc["sortie"] * ep)
            e = 1.0 + d["revers_mou"] * math.sin(math.radians((d["mou_ondes"] + 2) * phi))
            sv.append(centre + dehors * (ep / 2 * e * _se(math.cos(a), rc["exposant"]))
                      + haut * (h / 2 * _se(math.sin(a), rc["exposant"])))
    rangs = [[k * n + j for j in range(n)] for k in range(ms)]
    rv = _mailler("revers", "revers", "bonnet", sv, rangs + [rangs[0]], True)
    rv.carte = {"relief": _relief_revers, "b": (1, ms - 1), "t": [k / ms for k in range(ms + 1)], "infos": {}}
    return res + [rv]


def _anneau_z(x, z, rx, ry, dx=0.0):
    return (Vector((x + dx, 0.0, z)), X, -Y, rx, ry)


def torse_fini(pr):
    """Sweat : drapé doux, bas côtelé resserré et ouvert dessous, col côtelé."""
    c, d, dc = config()["torse"], details()["sweat"], details()["col"]
    W = pr.W
    rc = (config()["tete"]["cou"]["rayon"] + c["col"]["tube"] + c["col"]["jeu"]) * pr.T
    haut = pr.z_col - pr.z_bas_sweat
    an, ts = [], d["ts"]
    for t in ts:
        rx, ry = _interp_lisse(c["profil"], t, 1) * W, _interp_lisse(c["profil"], t, 2) * W
        if t == ts[-1]:
            rx = ry = rc
        an.append(_anneau_z(0.0, pr.z_bas_sweat + t * haut, rx, ry))
    k, prof = d["creux"]
    n = d["segments"]
    pc, i0 = _loft_fini("sweat", "sweat", "sweat", an, n, c["exposant"], ("creux", k, prof * W),
                        _arrondis("sweat", W, pr.T)[1])
    t0, t1 = d["ondes_t"]
    for i, t in enumerate(ts):
        if not t0 < t < d["ts"][-3]:
            continue
        env = min(1.0, (t - t0) / (t1 - t0)) * min(1.0, (1.0 - t) / (1.0 - t1))
        for j, s in enumerate(pc.grille[0][i0 + i]):
            th = 2 * math.pi * j / n
            e = sum(a * math.sin(nb * th + ph) for nb, ph, a in d["ondes"]) * env * W
            pc.v[s] += Vector((math.cos(th), -math.sin(th), 0.0)) * (e * (1.0 - abs(math.cos(th)) ** 2))
    fins = len(pc.grille[0]) - i0 - len(ts)
    pc.carte = {"relief": _relief_sweat, "b": (i0, i0 + len(ts) - 1), "t": [ts[0]] * i0 + ts + [ts[-1]] * fins,
                "infos": {"epaule": pr.epaule, "bras": pr.dir_bras, "rayon": _interp(details()["manche"]["rayons"], 0.0, 1) * W}}
    tr = c["col"]["tube"] * pr.T
    nc, m = dc["segments"], dc["anneaux"]
    centre = Vector((0.0, 0.0, pr.z_col))
    v = []
    for k in range(m):
        ph = math.pi + 2 * math.pi * k / m                     # couture UV côté cou
        for j in range(nc):
            th = 2 * math.pi * j / nc
            rad = Vector((math.cos(th), -math.sin(th), 0.0))
            v.append(centre + rad * (rc + tr * math.cos(ph)) + Z * (tr * math.sin(ph)))
    rangs = [[k * nc + j for j in range(nc)] for k in range(m)]
    col = _mailler("col", "col", "sweat", v, rangs + [rangs[0]], True)
    col.carte = {"relief": _relief_col, "b": (0, m), "t": [k / m for k in range(m + 1)], "infos": {}}
    return [pc, col]


def bras_fini(pr):
    """Manche (coude et poignet sur leurs anneaux, manchette resserrée et ouverte), main à quatre doigts groupés et
    pouce à part ; côté droit en miroir."""
    mc, d, dm = config()["manches"], details()["manche"], details()["main"]
    hc = config()["mains"]
    W, di = pr.W, pr.dir_bras
    u = Vector((-di.z, 0.0, di.x))                             # vers le haut et l'extérieur
    lg = pr.B + mc["couvre_main"] * pr.main
    ts = sorted(set(d["ts"] + [0.5 * pr.B / lg, pr.B / lg]))
    an = []
    for t in ts:
        r = _interp_lisse(d["rayons"], t, 1) * W
        an.append((pr.epaule + di * (t * lg), u, -Y, r, r))
    k, prof = d["creux"]
    pc, i0 = _loft_fini("manche.L", "manche", "sweat", an, d["segments"], 2.0,
                        _arrondis("manche", mc["rayons"][0][1] * W, W)[0], ("creux", k, prof * lg), math.pi)
    fins = len(pc.grille[0]) - i0 - len(ts)
    pc.carte = {"relief": _relief_manche, "b": (i0, i0 + len(ts) - 1), "t": [ts[0]] * i0 + ts + [ts[-1]] * fins,
                "infos": {"phase": 180.0}}
    res = [pc]
    # main : grille de colonnes en travers de la main (dos puis paume), le dernier rang se ferme en ligne
    hl = pr.main
    larg, ep = hc["largeur"] * hl / 2, hc["epaisseur"] * hl / 2
    xs, p = dm["x"], dm["exposant"]
    colonnes = [(x, 1.0) for x in xs[:-1]] + [(x, -1.0) for x in reversed(xs[1:])]      # +1 : dos de la main (+u)
    s0, s1 = dm["sillon_debut"]

    def sillon(x):
        return sum(math.exp(-((x - g) / dm["sillon_largeur"]) ** 2) for g in dm["sillons"])

    def lieu(x, cote, t, l, e):
        s = min(1.0, max(0.0, (t - s0) / (s1 - s0)))
        s = s * s * (3 - 2 * s)
        recul = max(0.0, t - s0) / (1.0 - s0) * (dm["bout_rond"] * x * x + dm["bout_creux"] * sillon(x))
        tt = t - recul
        plie = dm["courbure"] * max(0.0, tt - s0) ** 2
        h = cote * ep * e * max(0.0, 1.0 - abs(x) ** p) ** (1.0 / p) * (1.0 - dm["sillon_creux"] * s * sillon(x))
        return pr.poignet + di * (tt * hl) - Y * (x * larg * l) + u * (h - plie * hl)
    sommets, rangs = [], []
    sommets.append(pr.poignet + di * (dm["profil"][0][0] * hl))
    rangs.append([0])
    for t, l, e in dm["profil"]:
        if e > 0.0:
            rangs.append([len(sommets) + j for j in range(len(colonnes))])
            sommets += [lieu(x, c, t, l, e) for x, c in colonnes]
        else:
            deb = len(sommets)
            sommets += [lieu(x, 0.0, t, l, 0.0) for x in xs]
            rangs.append([deb + xs.index(x) for x, _ in colonnes])
    mn = _mailler("main.L", "main", "peau", sommets, rangs, True)
    mn.carte = {"relief": _relief_main, "b": (1, len(rangs) - 1), "t": [dm["profil"][0][0]] + [r[0] for r in dm["profil"]],
                "infos": {"colonnes": [x for x, _ in colonnes] + [colonnes[0][0]]}}
    res.append(mn)
    pp = hc["pouce"]
    base = pr.poignet + di * (pp["position"] * hl) - Y * (pp["decale"][0] * larg) - u * (pp["decale"][1] * ep)
    a = math.radians(pp["angle_deg"])
    dp = (di * math.cos(a) - Y * math.sin(a)).normalized()
    rp = pp["rayon"] * hl
    pts = [base + dp * (pp["longueur"] * hl * k / 3) for k in range(4)]
    res.append(_piece("pouce.L", "pouce", "peau", tube(pts, [rp * e for e in pp["effile"]], dm["pouce_segments"], 2.0,
                                                       *_arrondis("pouce", rp, rp), ref=(0.0, -1.0, 0.0))))
    return res + _miroir(res)


def short_fini(pr):
    """Short : bassin, jambes à ourlet marqué et ouvertes en bas, poches et rabats posés sur la jambe."""
    c, d = config()["short"], details()["short"]
    W, L = pr.W, pr.L
    z_t = L + c["taille"] * pr.C
    an = [_anneau_z(0.0, z, c["bassin_largeur"] * W * k, c["bassin_profondeur"] * W * k)
          for z, k in ((z_t, c["bassin_haut"]), (L + 0.5 * (z_t - L), 1.0), (L, 1.0))]
    ej = d.get("entrejambe")                     # A07 : une seule culotte soudée au milieu, sans bassin à part
    res = [] if ej else [
        _piece("bassin", "bassin", "short", loft(an, c["segments"], c["bassin_exposant"], *_arrondis("bassin", W, L)))]
    x, z_h = pr.x_jambe, pr.ourlet
    z_top = L + c["jambe_haut"] * pr.C
    lg = z_top - z_h
    r0, r1 = c["jambe_rayon_haut"] * W, c["jambe_rayon_bas"] * W
    t_o, sur = d["ourlet"]
    nb, ph, amp = d["rayon_ondes"]

    def rayon(t):
        return r0 + (r1 - r0) * t + (sur * W if t > t_o else 0.0)

    def surface(th, t):
        r = rayon(min(t, t_o)) + amp * W * t * math.sin(nb * th + ph)
        pt = Vector((r * _se(math.cos(th), c["jambe_exposant"]),
                     -r * c["jambe_profondeur"] * _se(math.sin(th), c["jambe_exposant"]), 0.0))
        return Vector((x, 0.0, z_top - t * lg)) + pt
    ts, n = d["ts"], d["segments"]
    k, prof = d["creux"]
    if ej:
        pc = _culotte(ej, x, z_top, lg, r0 * c["jambe_profondeur"], rayon, surface, (k, prof * lg), lambda t: sur * W if t > t_o else 0.0)
        return res + _poches(d, x, surface, pc)
    an = [_anneau_z(x, z_top - t * lg, rayon(t), rayon(t) * c["jambe_profondeur"]) for t in ts]
    pc, i0 = _loft_fini("jambe_short.L", "jambe_short", "short", an, n, c["jambe_exposant"],
                        _arrondis("jambe_short", r0, r1)[0], ("creux", k, prof * lg), math.pi)
    for i, t in enumerate(ts):
        for j, s in enumerate(pc.grille[0][i0 + i]):
            th = 2 * math.pi * j / n + math.pi
            pc.v[s] += Vector((math.cos(th), -math.sin(th), 0.0)) * (amp * W * t * math.sin(nb * th + ph))
    fins = len(pc.grille[0]) - i0 - len(ts)
    pc.carte = {"relief": _relief_short, "b": (i0, i0 + len(ts) - 1), "t": [ts[0]] * i0 + ts + [ts[-1]] * fins,
                "infos": {"phase": 180.0}}
    return res + _poches(d, x, surface, pc)


def _culotte(ej, x, z_top, lg, demi_prof, rayon, surface, creux, epaisseur):
    """A07 : moitié gauche du short, d'un seul tenant de la taille à l'ourlet, soudée à la droite sur le plan x = 0
    (plus de bassin à part, donc plus de V entre les jambes).
      - `n` colonnes autour de la jambe, colonne 0 à l'intérieur (couture UV), n / 2 au dehors ;
      - au-dessus de l'entrejambe, la section est l'enveloppe des deux jambes : le tour extérieur de la jambe (de θ −90°
        à +90°), puis une ligne presque droite jusqu'au milieu ; les colonnes intérieures se replient sur les
        colonnes du milieu (aucune face) ;
      - le rang d'entrejambe suit le dessous de x = 0, plus bas au centre (couture d'entrejambe) ;
      - les rangs sont inclinés (z au milieu, z au dehors) comme le pli de l'aine."""
    n, jb = ej["segments"], ej["colonne_milieu"]
    jf, q = n - jb, n // 4
    sommets, rangs, ts = [], [], []

    def poser(p):
        sommets.append(p)
        return len(sommets) - 1

    def hauteur(rg, xp):
        return rg[0] + (rg[1] - rg[0]) * min(1.0, max(0.0, xp / (x + rayon(0.0))))

    def haut(rg, ech, bas=None):
        """Rang au-dessus de l'entrejambe ; bas : z du milieu de l'arche (rang d'entrejambe)."""
        r = [None] * n
        t = (z_top - 0.5 * (rg[0] + rg[1])) / lg
        for j in range(jb, jf + 1):
            th = 2 * math.pi * j / n + math.pi
            if q <= j <= n - q:
                p = surface(th, min(max(t, 0.0), 1.0))
            else:
                s = (q - j if j < q else j - (n - q)) / (q - jb)               # 0 : avant / arrière de la jambe, 1 : milieu
                bord = surface(2 * math.pi * (q if j < q else n - q) / n + math.pi, min(max(t, 0.0), 1.0))
                p = Vector((x * (1.0 - s), bord.y * (1.0 - ej["creux_milieu"] * s * s), 0.0))
            p.x, p.y = p.x * ech, p.y * ech
            p.z = hauteur(rg, p.x)
            r[j] = poser(p)
        ar, av = sommets[r[jb]], sommets[r[jf]]
        for j in list(range(jf + 1, n)) + list(range(jb)):
            if bas is None:
                r[j] = r[jf] if j > jf else r[jb]
            else:
                s = ((j if j < jb else j - n) + jb) / (2 * jb)                   # 0 devant, 1 derrière
                a = math.pi * s
                r[j] = poser(Vector((0.0, av.y + (ar.y - av.y) * 0.5 * (1.0 - math.cos(a)),
                                     av.z + (bas - av.z) * math.sin(a) ** ej["arche_exposant"])))
        rangs.append(r)
        ts.append(t)
    for z0, z1, ech in ej["rangs_haut"]:
        haut((z0, z1), ech)
    z0, z1, zb = ej["rang_entrejambe"]
    haut((z0, z1), 1.0, zb)
    i_e = len(rangs) - 1
    for z0, z1 in ej["rangs_jambe"]:
        r = []
        for j in range(n):
            th = 2 * math.pi * j / n + math.pi
            p = surface(th, min(1.0, max(0.0, (z_top - 0.5 * (z0 + z1)) / lg)))
            p.z = hauteur((z0, z1), p.x)
            r.append(poser(p))
        rangs.append(r)
        ts.append((z_top - 0.5 * (z0 + z1)) / lg)
    for t in ej["ts_bas"]:
        r = []
        for j in range(n):
            th = 2 * math.pi * j / n + math.pi
            p = surface(th, t)
            p += Vector((math.cos(th), -math.sin(th), 0.0)) * epaisseur(t)
            r.append(poser(p))
        rangs.append(r)
        ts.append(t)
    i_f = len(rangs) - 1
    k, prof = creux
    c = Vector((x, 0.0, z_top - ts[-1] * lg))
    for dz in (0.0, prof):
        rangs.append([poser(Vector((c.x + (sommets[s].x - c.x) * k, sommets[s].y * k, c.z + dz))) for s in rangs[i_f]])
    rangs.append([poser(c + Z * prof)])
    axe = Vector((x, 0.0, 0.0))
    pc = _mailler("jambe_short.L", "jambe_short", "short", sommets, rangs, True, vers=lambda p: p - axe - Z * p.z)
    # cloison du milieu : jamais exportée, sert aux contrôles (pièce fermée), comme le bouchon de la taille
    milieu = {s for i in range(i_e + 1) for s in rangs[i] if abs(sommets[s].x) < EPS}
    garde = [i for i, f in enumerate(pc.f) if not all(s in milieu for s in f)]
    pc.f, pc.uvp = [pc.f[i] for i in garde], [pc.uvp[i] for i in garde]
    contour = [rangs[i][jb] for i in range(i_e + 1)] + [rangs[i_e][j] for j in range(jb - 1, -1, -1)] \
        + [rangs[i_e][j] for j in range(n - 1, jf, -1)] + [rangs[i][jf] for i in range(i_e, -1, -1)]
    taille = [rangs[0][j] for j in range(jb, jf + 1)]
    for poly, d in ((contour, -X), (taille, Z)):
        nrm = Vector((0.0, 0.0, 0.0))
        for a, b in zip(poly, poly[1:] + poly[:1]):
            nrm += sommets[a].cross(sommets[b])
        pc.bouchons.append(tuple(poly if nrm.dot(d) > 0 else reversed(poly)))
    pc.soude = milieu
    pc.ferme = True
    # dessous de la pièce : le fond du bas ouvert doit regarder vers le sol
    pc.carte = {"relief": _relief_short, "b": (ej["rang_uv"], i_f), "t": ts + [ts[-1]] * 3, "infos": {"phase": 180.0}}
    pc.rangs = {"entrejambe": i_e, "ourlet": i_f, "milieu": (jb, jf)}
    return pc


def _poches(d, x, surface, pc):
    """Poche et rabat posés sur la jambe du short ; côté droit en miroir."""
    gauche = [pc]
    axe = Vector((x, 0.0, 0.0))

    def vers(q):
        w = q - axe
        return Vector((w.x, w.y, 0.0))
    for nom in ("poche", "rabat"):
        q = d[nom]
        a, (za, zb) = math.radians(q["angle"]), q["z"]
        pl = _plaque(f"{nom}.L", nom, "short", lambda sx, sy: surface(sx * a, (za + zb) / 2 - sy * (zb - za) / 2), q, vers)
        nu, nv = q["grille"]
        pl.carte = {"relief": _relief_plaque, "b": (0, nv + 2), "t": [k_ / (nv + 2) for k_ in range(nv + 3)],
                    "infos": {"grille": (nu, nv), "couture": q["couture"]}}
        gauche.append(pl)
    return gauche + _miroir(gauche)


class Chausson:
    """Surface de la tige d'une basket : point(th, k), th = angle dans l'anneau (−90° talon, 90° pointe), k = numéro
    d'anneau interpolé (table details.basket.anneaux)."""

    def __init__(self, pr):
        self.d, self.bc, self.pr = details()["basket"], config()["baskets"], pr
        self.larg = self.bc["largeur"] * pr.P / 2
        self.y_talon = self.bc["axe_cheville"] * pr.P
        an = self.d["anneaux"]
        self.table = [[k] + list(r) for k, r in enumerate(an)]

    def pointure(self, y):
        return _interp_lisse(self.d["pointure"], (self.y_talon - y) / self.pr.P, 1)

    def anneau(self, k):
        pr = self.pr
        sa, ha, sr, hr, l = (_interp_lisse(self.table, k, i) for i in range(1, 6))
        av = Vector((0.0, self.y_talon - sa * pr.P, pr.semelle + ha * pr.tige))
        ar = Vector((0.0, self.y_talon - sr * pr.P, pr.semelle + hr * pr.tige))
        return (av + ar) / 2, (av - ar).normalized(), l * self.larg, (av - ar).length / 2

    def point(self, th, k):
        c, v, rl, rv = self.anneau(k)
        p = self.d["exposant"]
        q = c + X * (rl * _se(math.cos(th), p)) + v * (rv * _se(math.sin(th), p))
        q.x = q.x * self.pointure(q.y) + self.pr.x_jambe
        return q

    def dehors(self, q):
        axe = Vector((self.pr.x_jambe, min(max(q.y, -self.pr.P * 0.5), 0.0), self.pr.semelle))
        return q - axe

    def normale(self, th, k):
        e = 1e-3
        n = (self.point(th + e, k) - self.point(th - e, k)).cross(self.point(th, k + e) - self.point(th, k - e)).normalized()
        return n if n.dot(self.dehors(self.point(th, k))) > 0 else -n


def jambes_fini(pr):
    """Jambe et chaussette d'A05 (chaussette côtelée), basket montante refaite : tige, semelle, bout, languette,
    lacets, œillets ; côté droit en miroir."""
    c, d = config()["jambes"], details()["basket"]
    bc, dc = config()["baskets"], details()["chaussette"]
    W, L, P = pr.W, pr.L, pr.P
    x = pr.x_jambe
    z0 = pr.semelle + c["bas_dans_tige"] * pr.tige
    z1 = pr.ourlet + c["haut_dans_short"] * L
    zc = c["chaussette_haut"] * L

    def rayon(z):
        return _interp_lisse(c["rayons"], (z - z0) / (z1 - z0), 1) * W
    dj = details()["jambe"]
    if dj.get("anneaux"):                                      # A07 : anneaux resserrés autour du genou
        zs = sorted([z0, z1, pr.cheville] + [pr.genou + dz for dz in dj["anneaux"]])
    else:
        zs = sorted(set([z0 + (z1 - z0) * k / dj["pas"] for k in range(dj["pas"] + 1)] + [pr.genou, pr.cheville]))
    g = [_piece("jambe.L", "jambe", "peau", loft([_anneau_z(x, z, rayon(z), rayon(z)) for z in zs],
                                                 dj["segments"], 2.0, *_arrondis("jambe", rayon(z0), rayon(z1))))]
    e = c["chaussette_ep"] * L
    zs = [z0 + (zc - z0) * k / dc["pas"] for k in range(dc["pas"] + 1)]
    pc, i0 = _loft_fini("chaussette.L", "chaussette", "chaussettes", [_anneau_z(x, z, rayon(z) + e, rayon(z) + e) for z in zs],
                        dc["segments"], 2.0, *_arrondis("chaussette", e, e))
    nr = len(pc.grille[0])
    pc.carte = {"relief": _relief_chaussette, "b": (i0 + 1, nr - 2), "t": [k / (nr - 1) for k in range(nr)], "infos": {}}
    g.append(pc)
    # tige
    ch = Chausson(pr)
    n, na = d["segments"], len(d["anneaux"])
    sommets, rangs = [], []

    def rang(k, ech=1.0, dz=0.0):
        rangs.append([len(sommets) + j for j in range(n)])
        ce, _, _, _ = ch.anneau(k)
        ce = ce + X * x
        for j in range(n):
            q = ch.point(-math.pi / 2 + 2 * math.pi * j / n, k)
            sommets.append(ce + (q - ce) * ech + Z * dz)
    rangs.append([0])
    sommets.append(ch.anneau(0)[0] + X * x)
    for k in range(na):
        rang(k)
    kc, prof = d["creux"]
    rang(na - 1, kc)
    rang(na - 1, kc, -prof * pr.tige)
    rangs.append([len(sommets)])
    sommets.append(ch.anneau(na - 1)[0] + X * x - Z * (prof * pr.tige))
    tg = _mailler("tige.L", "tige", "baskets", sommets, rangs, True)
    tg.carte = {"relief": _relief_tige, "b": (1, na), "t": [0] + list(range(na)) + [na - 1] * 3,
                "infos": {"phase": -90.0}}
    g.append(tg)
    # semelle : contour débordant, bord droit, filet en relief
    ds = d["semelle"]
    n = ds["segments"]
    deb = ds["debord"] * P
    sa, _, sr, _, l = d["anneaux"][1]
    ya, yr = ch.y_talon - sa * P - deb, ch.y_talon - sr * P + deb
    ce, rl, rv = Vector((x, (ya + yr) / 2, 0.0)), l * ch.larg + deb, (yr - ya) / 2
    sommets, rangs = [ce.copy()], [[0]]
    for h, ech in ds["rangs"]:
        rangs.append([len(sommets) + j for j in range(n)])
        for j in range(n):
            th = -math.pi / 2 + 2 * math.pi * j / n
            y = -rv * _se(math.sin(th), ds["exposant"]) * ech
            sommets.append(ce + Vector((rl * _se(math.cos(th), ds["exposant"]) * ech * ch.pointure(ce.y + y), y, h * pr.semelle)))
    rangs.append([len(sommets)])
    sommets.append(ce + Z * pr.semelle)
    sm = _mailler("semelle.L", "semelle", "semelle", sommets, rangs, True)
    nr = len(ds["rangs"])
    sm.carte = {"relief": _relief_semelle, "b": (1, nr), "t": [0.0] + [r[0] for r in ds["rangs"]] + [1.0], "infos": {}}
    g.append(sm)
    # bout rapporté
    db = d["bout"]
    a, (k0, k1) = math.radians(db["angle"]), db["k"]
    g.append(_plaque("bout.L", "bout", "semelle",
                     lambda sx, sy: ch.point(math.pi / 2 + sx * a, (k0 + k1) / 2 + sy * (k1 - k0) / 2), db, ch.dehors))
    # languette : lame souple de l'intérieur de la tige jusqu'au-dessus du bord
    dl = d["languette"]
    k0, k1 = dl["k"]
    pts = [ch.point(math.pi / 2, k0 + (k1 - k0) * i / 2) for i in range(3)]
    pts = [q + Y * (dl["recul"] * P) for q in pts]
    pts.append(pts[-1] + Z * (dl["monte"] * pr.tige) - Y * (dl["penche"] * P))
    g.append(_piece("languette.L", "languette", "baskets",
                    tube(pts, [dl["largeur"] * ch.larg] * len(pts), dl["segments"], dl["exposant"], (dl["arrondi"], 1), (dl["arrondi"], 1),
                         ref=(1.0, 0.0, 0.0), aplat=dl["epaisseur"] * P / (dl["largeur"] * ch.larg))))
    # lacets : barres d'un œillet à l'autre par-dessus la languette, deux boucles en haut
    la = d["lacets"]
    amax, np_ = math.radians(la["angle"]), la["points"]

    def sur(th, k, h):
        return ch.point(th, k) + ch.normale(th, k) * h
    for i, k in enumerate(la["k"]):
        pts = [sur(math.pi / 2 + amax * (2 * j / (np_ - 1) - 1), k, la["dessus"] if 0 < j < np_ - 1 else 0.0) for j in range(np_)]
        g.append(_piece(f"lacet_{i + 1}.L", "lacet", "semelle", tube(pts, [la["rayon"]] * np_, la["segments"], 2.0,
                                                                     (la["rayon"], 0), (la["rayon"], 0))))
    bo = la["boucles"]
    noeud = sur(math.pi / 2, la["k"][-1], la["dessus"] + la["rayon"])
    avant = ch.normale(math.pi / 2, la["k"][-1])
    for cote, nom in ((1.0, "a"), (-1.0, "b")):
        pts = []
        for j in range(bo["points"]):
            th = 2 * math.pi * j / (bo["points"] - 1)
            pts.append(noeud + X * (cote * bo["largeur"] * P * (1 - math.cos(th)) / 2)
                       - Z * (bo["hauteur"] * P * (math.sin(th) + (1 - math.cos(th)) / 2))
                       + avant * (bo["sortie"] * P * (1 - math.cos(th)) / 2))
        g.append(_piece(f"boucle_{nom}.L", "lacet", "semelle", tube(pts, [la["rayon"]] * len(pts), bo["segments"], 2.0,
                                                                    (la["rayon"], 0), (la["rayon"], 0))))
    oe = d["oeillets"]
    for i, k in enumerate(la["k"]):
        for cote, nom in ((1.0, "a"), (-1.0, "b")):
            th = math.pi / 2 + cote * math.radians(oe["angle"])
            q, nr_ = ch.point(th, k), ch.normale(th, k)
            u = _perp(nr_, X)
            w = nr_.cross(u)
            m = oe["segments"]
            v = [q - nr_ * oe["sortie"], q + nr_ * oe["sortie"]]
            v += [q + (u * math.cos(2 * math.pi * j / m) + w * math.sin(2 * math.pi * j / m)) * oe["rayon"] for j in range(m)]
            f = [(1, 2 + j, 2 + (j + 1) % m) for j in range(m)]
            pc = Piece(f"oeillet_{i + 1}{nom}.L", "oeillet", "semelle", v[1:], [tuple(s - 1 for s in t) for t in f], False)
            g.append(pc)
    return g + _miroir(g)


# ====================================================================== A06 : relief (hauteurs en m, tableaux numpy)
# Chaque fonction reçoit c = {a colonne, th angle (deg), t place le long de la pièce, P position, lu tour local (m),
# v distance le long de la pièce (m), V longueur totale (m), infos} et rend la hauteur du relief au-dessus de la surface.

def _np():
    import numpy
    return numpy


def _cotes(x, exposant):
    """Côte arrondie : 1 au milieu, 0 dans le creux (x entier)."""
    np = _np()
    return 1.0 - np.abs(2.0 * (x - np.floor(x)) - 1.0) ** exposant


def _creux(d, largeur):
    np = _np()
    return np.exp(-(2.0 * d / largeur) ** 2)


def _echelon(x, x0, x1):
    np = _np()
    s = np.clip((x - x0) / (x1 - x0), 0.0, 1.0)
    return s * s * (3 - 2 * s)


def _plis(c, plis):
    """Somme de plis [angle, t, demi-longueur, demi-largeur, inclinaison, relief]."""
    np = _np()
    h = np.zeros_like(c["a"])
    for a, t, lo, la, inc, r in plis:
        du = ((c["th"] - a + 180.0) % 360.0 - 180.0) / 360.0 * c["lu"]
        dv = (c["t"] - t) * c["V"]
        k = math.radians(inc)
        p, q = du * math.cos(k) + dv * math.sin(k), -du * math.sin(k) + dv * math.cos(k)
        h += r * np.exp(-(p / lo) ** 2 - (q / la) ** 2)
    return h


def _relief_bonnet(c):
    np, d = _np(), details()["bonnet"]
    x = c["a"] / c["n"] * d["cotes"]
    u, (u0, fondu) = c["t"], d["diminution"]
    k = _echelon(u, u0 - fondu / 2, u0 + fondu / 2)
    h = (1 - k) * _cotes(x, d["cote_exposant"]) + k * _cotes(x / 2, d["cote_exposant"])
    pas = c["lu"] / d["cotes"] * (1 + k)
    h = h * d["cote_relief"] * np.clip(pas / d["largeur_pleine"], 0.0, 1.0)
    return h + d["maille_relief"] * np.cos(2 * np.pi * c["v"] / d["maille_pas"]) * np.clip(pas / d["largeur_pleine"], 0.0, 1.0)


def _relief_revers(c):
    np, d = _np(), details()["bonnet"]
    return (d["revers_relief"] * _cotes(c["a"] / c["n"] * d["cotes"], d["cote_exposant"])
            + d["maille_relief"] * np.cos(2 * np.pi * c["v"] / d["maille_pas"]))


def _relief_sweat(c):
    np, d = _np(), details()["sweat"]
    i = c["infos"]
    bord = 1.0 - _echelon(c["t"], d["bord_cotes"], d["bord_cotes"] + d["fondu"])
    h = d["cote_relief"] * _cotes(c["a"] / c["n"] * d["cotes"], d["cote_exposant"]) * bord
    la, r = d["couture"]
    h -= r * _creux((c["t"] - d["bord_cotes"]) * c["V"], la)
    q = np.stack([np.abs(c["P"][..., 0]) - i["epaule"].x, c["P"][..., 1] - i["epaule"].y, c["P"][..., 2] - i["epaule"].z], -1)
    b = np.array(tuple(i["bras"]))
    s = q @ b
    dist = np.sqrt(np.maximum((q * q).sum(-1) - s * s, 0.0))
    h -= r * _creux(dist - i["rayon"] - d["couture_epaule"], la)
    return h + _plis(c, d["plis"]) * (1.0 - bord)


def _relief_col(c):
    d = details()["col"]
    return d["cote_relief"] * _cotes(c["a"] / c["n"] * d["cotes"], d["cote_exposant"])


def _relief_manche(c):
    d = details()["manche"]
    bord = _echelon(c["t"], d["bord_cotes"], d["bord_cotes"] + d["fondu"])
    la, r = d["couture"]
    return (d["cote_relief"] * _cotes(c["a"] / c["n"] * d["cotes"], d["cote_exposant"]) * bord
            - r * _creux((c["t"] - d["bord_cotes"]) * c["V"], la) + _plis(c, d["plis"]) * (1.0 - bord))


def _relief_short(c):
    d = details()["short"]
    la, r = d["couture"]
    cote = ((c["th"] + 180.0) % 360.0 - 180.0) / 360.0 * c["lu"]                 # couture de côté (sous la poche)
    dedans = 1.0 - _echelon(c["t"], d["ourlet"][0] - d["fondu"], d["ourlet"][0])
    return (-r * _creux((c["t"] - d["couture_ourlet"]) * c["V"], la) - r * _creux(cote, la) * dedans
            + _plis(c, d["plis"]) * dedans)


def _relief_plaque(c):
    """Surpiqûre : creux parallèle au bord de la plaque, à `place` du centre (1 = bord)."""
    np = _np()
    nu, nv = c["infos"]["grille"]
    place, la, r = c["infos"]["couture"]
    x = np.abs(2.0 * (c["a"] - 1) / nu - 1.0)
    y = np.abs(2.0 * (c["t"] * (nv + 2) - 1) / nv - 1.0)
    return -r * _creux(np.maximum(x, y) - place, la)


def _relief_main(c):
    np, d = _np(), details()["main"]
    cols = c["infos"]["colonnes"]
    x = np.interp(c["a"], np.arange(len(cols)), np.array(cols))
    s = _echelon(c["t"], *d["sillon_debut"])
    return -d["relief"] * s * sum(np.exp(-((x - g) / d["relief_largeur"]) ** 2) for g in d["sillons"])


def _relief_chaussette(c):
    d = details()["chaussette"]
    return d["cote_relief"] * _cotes(c["a"] / c["n"] * d["cotes"], d["cote_exposant"])


def _relief_tige(c):
    np, d = _np(), details()["basket"]["coutures"]
    la = d["largeur"]
    par_anneau = c["V"] / (len(details()["basket"]["anneaux"]) - 1)                  # longueur moyenne entre deux anneaux
    pointe = (c["th"] - 90.0 + 180.0) % 360.0 - 180.0
    a, k0, r = d["bande"]                                                          # bande des œillets, de chaque côté
    m = c["lu"] / 360.0
    haut = _echelon(c["t"], k0 - d["fondu"][0], k0 - d["fondu"][1])
    h = -r * _creux((np.abs(pointe) - a) * m, la) * haut
    h = h - r * _creux((c["t"] - k0 + d["devant"]) * par_anneau, la) * (np.abs(pointe) < a)
    a, r = d["talon"]
    h = h - r * _creux((np.abs(np.abs(pointe) - 180.0) - a) * m, la)
    k, r = d["tour"]
    return h - r * _creux((c["t"] - k) * par_anneau, la)


def _relief_semelle(c):
    t, la, r = details()["basket"]["semelle"]["filet"]
    return r * _creux(c["t"] - t, la)


# ====================================================================== assemblage

def construire_pieces(nom):
    """Toutes les pièces d'une variante (Python pur). La tête est construite deux fois : la 2e avec T corrigé
    pour que le sommet du bonnet soit exactement à la hauteur de la variante (menton fixe)."""
    pr = Proportions(nom)
    fini = details() is not None                 # A06 : modèle fini
    if fini:
        corps = torse_fini(pr) + bras_fini(pr) + short_fini(pr) + jambes_fini(pr)
    else:
        corps = torse(pr) + bras(pr) + short(pr) + jambes(pr)

    def groupe(T):
        tp, cr = tete_finie(pr, T) if fini else tete(pr, T)
        bo = bonnet_fini(cr) if fini else bonnet(cr)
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
    d = details()
    return {frozenset(p) for p in config()["emboitements"] + (d["emboitements"] if d else [])}


def _bvh(pc):
    return BVHTree.FromPolygons([tuple(p) for p in pc.v], pc.f + pc.bouchons)


def _enferme(arbre, p):
    """Vrai si le point est dans la pièce fermée : nombre impair de traversées, dans deux directions sur trois (A06 :
    la normale de la face la plus proche est ambiguë près d'une arête vive, comme le bord du bonnet)."""
    votes = 0
    for d in (Vector((0.31, 0.53, 0.79)).normalized(), Vector((-0.67, 0.23, -0.71)).normalized(),
              Vector((0.12, -0.91, 0.39)).normalized()):
        o, nb = p.copy(), 0
        while nb < 100:
            loc, _, _, _ = arbre.ray_cast(o, d)
            if loc is None:
                break
            nb += 1
            o = loc + d * 1e-6
        votes += nb % 2
    return votes >= 2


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
                if (p - loc).dot(nrm) < 0 and dist > pire[0] and _enferme(t, p):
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


# ====================================================================== A06 : UV, carte de normales, nœuds

def _grille_positions(pc):
    """Positions des sommets de la grille, tableau (rangs, colonnes + 1, 3) ; colonne de fermeture répétée."""
    np = _np()
    rangs, n, cyclique = pc.grille
    g = np.empty((len(rangs), n + 1 if cyclique else n, 3))
    for i, r in enumerate(rangs):
        for j in range(g.shape[1]):
            g[i, j] = tuple(pc.v[r[0] if len(r) == 1 else r[j % n]])
    return g


def cartes(pieces):
    """Déplie les pièces et calcule la carte de normales. Chaque pièce à relief reçoit un rectangle (colonnes en u,
    distance le long de la pièce en v), rangé par étagères de la plus haute à la plus basse : aucun chevauchement
    entre elles, gauche et droite comprises. Les faces sans relief partagent un petit carré neutre.
    Remplit pc.uv ; renvoie {normale (h, w, 3) dans [0, 1], hauteur (h, w) en m, ilots, occupation}, ligne 0 en bas."""
    np = _np()
    d = details()["textures"]
    N, mg = d["normale_px"], d["marge_px"]
    ilots = []
    for pc in pieces:
        if pc.carte is None:
            continue
        g = _grille_positions(pc)
        b0, b1 = pc.carte["b"]
        tours = np.linalg.norm(np.diff(g, axis=1), axis=2).sum(1)
        pas = np.linalg.norm(np.diff(g, axis=0), axis=2).mean(1)
        cumul = np.concatenate([[0.0], np.cumsum(pas)])
        V = cumul[b1] - cumul[b0]
        dens = d["densite"] * d["densites"][pc.famille]
        w = min(N - 2 * mg, int(round(tours[b0:b1 + 1].max() * dens)))
        h = max(4, int(round(V * dens)))
        ilots.append({"pc": pc, "g": g, "tours": tours, "cumul": cumul - cumul[b0], "V": V, "w": w, "h": h})
    ilots.sort(key=lambda i: (-i["h"], -i["w"], i["pc"].nom))
    etages, haut = [], 0                                # [y, hauteur, x libre] : premier étage où l'îlot entre
    plat = {"w": d["plat_px"], "h": d["plat_px"], "pc": None}
    for i in ilots + [plat]:
        lw, lh = i["w"] + 2 * mg, i["h"] + 2 * mg
        e = next((e for e in etages if e[1] >= lh and e[2] + lw <= N), None)
        if e is None:
            e = [haut, lh, 0]
            etages.append(e)
            haut += lh
        i["x"], i["y"] = e[2] + mg, e[0] + mg
        e[2] += lw
        if haut > N:
            tailles = " · ".join(f"{k['pc'].nom} {k['w']}x{k['h']}" for k in ilots)
            raise ValueError(f"UV : {tailles} : la carte {N} px est pleine ({i['pc'].nom if i['pc'] else 'carré neutre'}) : baisser densite")
    normale = np.zeros((N, N, 3))
    normale[:, :, 2] = 1.0
    hauteur = np.zeros((N, N))
    occupe = np.zeros((N, N), dtype=int)
    for i in ilots:
        pc, g = i["pc"], i["g"]
        n = g.shape[1] - 1
        cyclique = pc.grille[2]
        b0, b1 = pc.carte["b"]
        px = np.arange(-mg - 1, i["w"] + mg + 1) + 0.5
        py = np.arange(-mg - 1, i["h"] + mg + 1) + 0.5
        a = px / i["w"] * n
        a = a % n if cyclique else np.clip(a, 0.0, n)
        v = np.clip(py / i["h"] * i["V"], 0.0, i["V"])
        rg = np.arange(b0, b1 + 1)
        b = np.interp(v, i["cumul"][b0:b1 + 1], rg)
        ia, ib = np.minimum(a.astype(int), n - 1), np.minimum(b.astype(int), g.shape[0] - 2)
        fa, fb = (a - ia)[None, :, None], (b - ib)[:, None, None]
        P = ((g[ib][:, ia] * (1 - fa) + g[ib][:, ia + 1] * fa) * (1 - fb)
             + (g[ib + 1][:, ia] * (1 - fa) + g[ib + 1][:, ia + 1] * fa) * fb)
        A, Vv = np.meshgrid(a, v)
        t = np.interp(b, np.arange(len(pc.carte["t"])), np.array(pc.carte["t"], dtype=float))
        lu = np.interp(b, np.arange(g.shape[0]), i["tours"])
        ctx = {"a": A, "n": n, "th": A / n * 360.0 + pc.carte["infos"].get("phase", 0.0), "t": np.repeat(t[:, None], len(a), 1),
               "P": P, "lu": np.repeat(lu[:, None], len(a), 1), "v": Vv, "V": i["V"], "infos": pc.carte["infos"]}
        H = np.asarray(pc.carte["relief"](ctx)) + np.zeros_like(A)
        # pente = relief / distance parcourue sur la surface d'un texel à l'autre
        su = np.linalg.norm(P[:, 2:] - P[:, :-2], axis=2)[1:-1]
        sv = np.linalg.norm(P[2:] - P[:-2], axis=2)[:, 1:-1]
        lim = d["pas_min"] / d["densite"]                      # texel jamais compté plus petit (pôles, bords rabattus)
        pu = np.clip((H[:, 2:] - H[:, :-2])[1:-1] / np.maximum(su, lim), -d["pente_max"], d["pente_max"])
        pv = np.clip((H[2:] - H[:-2])[:, 1:-1] / np.maximum(sv, lim), -d["pente_max"], d["pente_max"])
        nr = np.dstack([-pu, -pv, np.ones_like(pu)])
        nr /= np.linalg.norm(nr, axis=2, keepdims=True)
        zone = (slice(i["y"] - mg, i["y"] + i["h"] + mg), slice(i["x"] - mg, i["x"] + i["w"] + mg))
        normale[zone], hauteur[zone] = nr, H[1:-1, 1:-1]
        occupe[zone] += 1
        # UV des coins
        cum = np.interp(np.arange(g.shape[0]), rg, i["cumul"][b0:b1 + 1]) / i["V"]
        plat_uv = ((plat["x"] + plat["w"] / 2) / N, (plat["y"] + plat["h"] / 2) / N)
        pc.uv = [tuple(((i["x"] + ca / n * i["w"]) / N, (i["y"] + float(cum[cb]) * i["h"]) / N) for ca, cb in coins)
                 if coins else tuple([plat_uv] * len(f)) for f, coins in zip(pc.f, pc.uvp)]
    zone = (slice(plat["y"] - mg, plat["y"] + plat["h"] + mg), slice(plat["x"] - mg, plat["x"] + plat["w"] + mg))
    occupe[zone] += 1
    if occupe.max() > 1:
        raise ValueError("UV : îlots qui se chevauchent")
    for pc in pieces:                                   # sans relief : projection dans le carré neutre
        if pc.uv is None:
            (x0, y0, z0), (x1, y1, z1) = pc.boite()
            k = max(x1 - x0, y1 - y0, z1 - z0)
            pc.uv = [tuple(((plat["x"] + ((pc.v[s].x - x0) + (pc.v[s].y - y0) * 0.5) / (1.5 * k) * plat["w"]) / N,
                            (plat["y"] + ((pc.v[s].z - z0) + (pc.v[s].y - y0) * 0.5) / (1.5 * k) * plat["h"]) / N) for s in f)
                     for f in pc.f]
    return {"normale": normale * 0.5 + 0.5, "hauteur": hauteur, "ilots": ilots, "occupation": float((occupe > 0).mean())}


def groupes(pieces):
    """{clé de nœud: [pièces]} d'après details.noeuds (« * » = le reste)."""
    nd = _sans_description(details()["noeuds"])
    res = {k: [] for k in nd}
    for pc in pieces:
        cle = next((k for k, l in nd.items() if pc.nom in l or pc.famille in l), None)
        res[cle or next(k for k, l in nd.items() if "*" in l)].append(pc)
    return res


def materiau_fini(nom, v, image=None, uv="UVMap"):
    """Aplat PBR (couleur, rugosité, métal 0) avec la carte de normales (tangente, OpenGL) si `image`."""
    import materiaux
    m = materiaux.pbr_materiau(nom, couleur=v["couleur"], rugosite=v["rugosite"])
    if image is not None:
        nt = m.node_tree
        cu = nt.nodes.new("ShaderNodeUVMap")
        cu.uv_map = uv
        t = nt.nodes.new("ShaderNodeTexImage")
        t.name = "NORMALE"
        t.image = image
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.space = "TANGENT"
        nm.uv_map = uv
        nt.links.new(cu.outputs["UV"], t.inputs["Vector"])
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], nt.nodes["BSDF"].inputs["Normal"])
    return m


def noeuds_finis(pieces, col, image, racine, sommets=None):
    """A07 : `sommets` (dict) reçoit {clé: [((pièce, i), sommet du maillage), …]} ; les sommets `soude` de deux pièces
    au même endroit (milieu du short) n'en font qu'un, pour un ombrage continu.
    Un objet maillé par groupe rigide (details.noeuds), plusieurs matériaux, UV et ombrage lisse, à l'origine du
    personnage. La carte de normales n'est branchée que sur les matériaux dont une pièce a du relief."""
    import bpy
    avec = {pc.mat for pc in pieces if pc.carte is not None}
    mats = {k: materiau_fini(f"MAT_personnage_{k}", v, image if k in avec else None) for k, v in materiaux_cfg().items()}
    res = {}
    for cle, lot in groupes(pieces).items():
        v, f, uv, im, noms = [], [], [], [], []
        soudes, place = {}, []
        for pc in lot:
            num = []
            for i, p in enumerate(pc.v):
                cle_s = tuple(round(c, 6) + 0.0 for c in p) if i in pc.soude else None
                if cle_s not in soudes:
                    if cle_s is not None:
                        soudes[cle_s] = len(v)
                    num.append(len(v))
                    v.append(tuple(p))
                else:
                    num.append(soudes[cle_s])
                place.append(((pc.nom, i), num[-1]))
            f += [tuple(num[s] for s in fa) for fa in pc.f]
            uv += pc.uv
            if pc.mat not in noms:
                noms.append(pc.mat)
            im += [noms.index(pc.mat)] * len(pc.f)
        if sommets is not None:
            sommets[cle] = place
        me = bpy.data.meshes.new(f"personnage__{cle}")
        me.from_pydata(v, [], f)
        if me.validate():
            raise ValueError(f"personnage__{cle} : maillage invalide corrigé par Blender")
        for k in noms:
            me.materials.append(mats[k])
        me.polygons.foreach_set("material_index", im)
        me.polygons.foreach_set("use_smooth", [True] * len(f))
        couche = me.uv_layers.new(name="UVMap")
        couche.data.foreach_set("uv", [c for fa in uv for q in fa for c in q])
        me.update()
        o = bpy.data.objects.new(f"personnage__{cle}", me)
        o["groupe"] = cle
        col.objects.link(o)
        o.parent = racine
        res[cle] = o
    return res, mats
