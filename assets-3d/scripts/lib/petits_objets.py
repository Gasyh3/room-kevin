"""Petits objets des pièces en coupe (A03) : ceux qu'on clique (guitare et son support, écran et console, manette,
platine, vinyles, mangas) ; A04 : la déco non cliquable (tringle et rideaux à deux états, affiches et leur image,
plante basse) et les compléments des zones de clic (pochettes posées de face, boîtiers de jeux). A11 : pochettes côte
à côte, une face par nœud (« image_1 » à « image_3 »), UV 0-1.

A04 : support « mur » (posé contre un mur de fond à `decalage_mur`) et « tringle » (rideaux pendus à la tringle) ;
pièces non convexes (nappe des rideaux, feuilles) décrites pour les contrôles par une liste de convexes
(`convexes`) ; rideaux : forme de base = ouverts, état « ferme » = morph target (`etats` d'une pièce, `noeuds(nom,
etat)` pour les contrôles, clé de forme Blender exportée en morph target glTF).

Réutilisable par le salon, le bureau et la chambre. Trois couches, comme `meubles.py` :
  1. description PURE (sans Blender) : `noeuds(nom)` donne, pour chaque petit objet de `pieces[].petits_objets`,
     ses nœuds (un nœud principal, parfois des nœuds à part : support de la guitare, dalle de l'écran, couvercle de
     la platine), leur pose (origine au centre de la base, posée sur son support ; rotation autour de Z) et leurs
     pièces dans le repère du nœud : prismes droits (pavés, cylindres, contours extrudés) et quadrilatères, avec
     sommets, faces, matériau et, pour l'atlas, UV ; proportions de `style_petits_objets.modeles` ;
     `atlas(nom)` : disposition du petit atlas commun (régions des tranches, pastilles unies) ;
  2. `controler(nom)` : contrôles chiffrés (pose sur le support à ± tolerance_pose, dans la bonne case, aucun
     volume commun par séparation d'axes entre pièces convexes, place de la guitare, points de passage et trajets,
     accès, visibilité depuis la caméra, budget de triangles, zones de clic) ;
  3. Blender : `construire` (un objet par nœud, `<pièce>__<nœud>`), `zones_clic`, `pixels_atlas`,
     `cuire_ao_commune` (UNE AO de 512 px pour tous les petits objets de la pièce, CONVENTIONS §7).

Aucune dimension n'est écrite ici : tout vient de maison.json (`style_petits_objets`, `pieces[].petits_objets`,
`style_meubles` pour les meubles porteurs). Les seules constantes du module sont les tolérances numériques.
"""

import math
import random

import maison
import meubles

EPS = 1e-9
PENETRATION_MAX = 1e-6          # m : au-delà, deux pièces ont un volume commun (contact franc toléré)
_TYPES = {}
I3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def style():
    return maison.style_petits_objets()


def _type(nom):
    def deco(f):
        _TYPES[nom] = f
        return f
    return deco


# ====================================================================== algèbre (pure)

def _mm(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def _mv(a, v):
    return tuple(sum(a[i][k] * v[k] for k in range(3)) for i in range(3))


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _mul(a, k):
    return tuple(x * k for x in a)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return tuple(x / n for x in a)


def rotation(rx=0.0, ry=0.0, rz=0.0):
    """Matrice d'une rotation d'Euler XYZ de Blender (degrés) : R = Rz · Ry · Rx."""
    a, b, c = (math.radians(v) for v in (rx, ry, rz))
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    rx_ = ((1, 0, 0), (0, ca, -sa), (0, sa, ca))
    ry_ = ((cb, 0, sb), (0, 1, 0), (-sb, 0, cb))
    rz_ = ((cc, -sc, 0), (sc, cc, 0), (0, 0, 1))
    return _mm(rz_, _mm(ry_, rx_))


def _aire2(poly):
    return 0.5 * sum(poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1] for i in range(len(poly)))


def _enveloppe(points):
    """Enveloppe convexe 2D (chaîne monotone), sens trigonométrique."""
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts

    def cote(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    bas, haut = [], []
    for p in pts:
        while len(bas) >= 2 and cote(bas[-2], bas[-1], p) <= EPS:
            bas.pop()
        bas.append(p)
    for p in reversed(pts):
        while len(haut) >= 2 and cote(haut[-2], haut[-1], p) <= EPS:
            haut.pop()
        haut.append(p)
    return bas[:-1] + haut[:-1]


# ====================================================================== pièces (prismes, quadrilatères)

def _prisme(cle, poly, c0, c1, mat, rot=I3, t=(0.0, 0.0, 0.0), uv=None, sans_bas=False):
    """Prisme droit : polygone `poly` [(a, b)] du plan local (a, b), extrudé selon c de c0 à c1, tourné par `rot`
    puis translaté de `t` (repère du nœud). Faces : « bas » (c0), « haut » (c1), « cote_i » (arête poly[i] ->
    poly[i + 1], sommets bas_i, bas_i+1, haut_i+1, haut_i : u le long de l'arête, v selon c). `uv` : {face: [(u, v)
    par sommet de la face]} (atlas). Pour les contrôles, l'enveloppe convexe du prisme (axes de séparation)."""
    poly = [tuple(map(float, p)) for p in poly]
    if _aire2(poly) < 0:
        poly.reverse()
    n = len(poly)
    loc = [(a, b, c0) for a, b in poly] + [(a, b, c1) for a, b in poly]
    sommets = [_add(_mv(rot, p), t) for p in loc]
    faces = [] if sans_bas else [("bas", tuple(reversed(range(n))))]
    faces.append(("haut", tuple(range(n, 2 * n))))
    for i in range(n):
        j = (i + 1) % n
        faces.append((f"cote_{i}", (i, j, n + j, n + i)))
    env = _enveloppe(poly)
    axe = _mv(rot, (0.0, 0.0, 1.0))
    normales, aretes = [axe], [axe]
    for i in range(len(env)):
        a, b = env[i], env[(i + 1) % len(env)]
        d = (b[0] - a[0], b[1] - a[1], 0.0)
        aretes.append(_unit(_mv(rot, d)))
        normales.append(_unit(_mv(rot, (d[1], -d[0], 0.0))))
    convexe = [_add(_mv(rot, (a, b, c)), t) for a, b in env for c in (c0, c1)]
    return {"cle": cle, "sommets": sommets, "faces": faces, "mat": mat, "uv": dict(uv or {}),
            "sat": {"sommets": convexe, "normales": normales, "aretes": aretes}, "noeud": None}


def _quad(cle, coins, mat, uv):
    """Quadrilatère plan (une face, tournée selon la règle de la main droite : coins dans l'ordre)."""
    n = _unit(_cross(_sub(coins[1], coins[0]), _sub(coins[3], coins[0])))
    aretes = [_unit(_sub(coins[1], coins[0])), _unit(_sub(coins[3], coins[0])), n]
    normales = [n] + [_unit(_cross(n, _sub(coins[(i + 1) % 4], coins[i]))) for i in range(4)]
    return {"cle": cle, "sommets": [tuple(c) for c in coins], "faces": [("face", (0, 1, 2, 3))], "mat": mat,
            "uv": {"face": list(uv)}, "sat": {"sommets": [tuple(c) for c in coins], "normales": normales,
                                             "aretes": aretes}, "noeud": None}


def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _sat_poly(sommets, faces):
    """Descripteur de séparation d'axes d'un polyèdre supposé convexe : normales des faces (triangulées en
    éventail) et directions des arêtes."""
    normales, aretes = [], []
    for f in faces:
        v = [sommets[i] for i in f]
        for k in range(1, len(v) - 1):
            n = _cross(_sub(v[k], v[0]), _sub(v[k + 1], v[0]))
            if _dot(n, n) > 1e-18:
                normales.append(_unit(n))
        for k in range(len(v)):
            a = _sub(v[(k + 1) % len(v)], v[k])
            if _dot(a, a) > 1e-18:
                aretes.append(_unit(a))
    return {"sommets": [tuple(s) for s in sommets], "normales": normales, "aretes": aretes}


def _orienter(sommets, faces):
    """Faces tournées vers l'extérieur (normale opposée au centre du polyèdre convexe)."""
    c = _mul(tuple(sum(s[i] for s in sommets) for i in range(3)), 1.0 / len(sommets))
    res = []
    for f in faces:
        v = [sommets[i] for i in f]
        n = _cross(_sub(v[1], v[0]), _sub(v[2], v[0]))
        res.append(tuple(reversed(f)) if _dot(n, _sub(v[0], c)) < 0 else tuple(f))
    return res


def _polyedre(cle, sommets, faces, mat, faces_cachees=()):
    """Polyèdre convexe quelconque (tronc de cône) : `faces` dessinées (orientées vers l'extérieur), `faces_cachees`
    seulement pour les contrôles (fond posé au sol)."""
    faces = _orienter(sommets, faces)
    tout = faces + _orienter(sommets, faces_cachees)
    return {"cle": cle, "sommets": [tuple(s) for s in sommets], "faces": [(f"face_{i}", f) for i, f in enumerate(faces)],
            "mat": mat, "uv": {}, "sat": _sat_poly(sommets, tout), "noeud": None}


def _tronc(cle, r0, r1, z0, z1, segments, mat, sans_bas=False):
    """Tronc de cône à `segments` côtés, d'axe Z (rayon r0 en z0, r1 en z1)."""
    a = [2 * math.pi * i / segments for i in range(segments)]
    s = [(r0 * math.cos(t), r0 * math.sin(t), z0) for t in a] + [(r1 * math.cos(t), r1 * math.sin(t), z1) for t in a]
    n = segments
    cotes = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    bas, haut = tuple(range(n)), tuple(range(n, 2 * n))
    return _polyedre(cle, s, cotes + [haut] + ([] if sans_bas else [bas]), mat, faces_cachees=[bas] if sans_bas else ())


def _sat_quad(coins):
    n = _unit(_cross(_sub(coins[1], coins[0]), _sub(coins[3], coins[0])))
    aretes = [_unit(_sub(coins[1], coins[0])), _unit(_sub(coins[3], coins[0])), n]
    normales = [n] + [_unit(_cross(n, _sub(coins[(i + 1) % 4], coins[i]))) for i in range(4)]
    return {"sommets": [tuple(c) for c in coins], "normales": normales, "aretes": aretes}


def _nappe(cle, profil, z0, z1, mat):
    """Nappe verticale (rideau) : profil [(x, y)] en x croissant extrudé de z0 à z1, une rangée de quadrilatères
    plans à sommets partagés (lissage continu) ; faces tournées vers -y (la pièce). Pour les contrôles : un
    convexe (quadrilatère plan) par segment du profil (`convexes`)."""
    n = len(profil)
    s = [(x, y, z0) for x, y in profil] + [(x, y, z1) for x, y in profil]
    faces = [(f"pli_{i}", (i, i + 1, n + i + 1, n + i)) for i in range(n - 1)]
    convexes = [_sat_quad([s[i], s[i + 1], s[n + i + 1], s[n + i]]) for i in range(n - 1)]
    tous = _sat_poly(s, [f for _, f in faces])
    return {"cle": cle, "sommets": s, "faces": faces, "mat": mat, "uv": {}, "sat": tous, "convexes": convexes,
            "noeud": None}


def _convexes(q):
    """Convexes d'une pièce pour les contrôles (séparation d'axes, lancer de rayons) : la pièce elle-même, ou la
    liste `convexes` d'une pièce non convexe (A04 : nappe des rideaux, feuilles)."""
    return q.get("convexes") or [q["sat"]]


def _boite(cle, mini, maxi, mat, **kw):
    """Pavé aligné sur les axes du nœud ; « cote_0 » = face -y (façade), cote_1 +x, cote_2 +y, cote_3 -x."""
    if not all(maxi[i] - mini[i] > EPS for i in range(3)):
        raise ValueError(f"pavé {cle} vide : {mini} -> {maxi}")
    return _prisme(cle, _rect(mini[0], mini[1], maxi[0], maxi[1]), mini[2], maxi[2], mat, **kw)


def _boite_c(cle, taille, centre, mat, rot=I3):
    """Pavé de `taille` centré en `centre`, tourné autour de son centre."""
    sx, sy, sz = taille
    return _prisme(cle, _rect(-sx / 2, -sy / 2, sx / 2, sy / 2), -sz / 2, sz / 2, mat, rot=rot, t=centre)


def _cylindre(cle, rayon, hauteur, segments, base, mat, rot=I3):
    """Cylindre à `segments` côtés, base au point `base`, axe = +Z local tourné par `rot`."""
    poly = [(rayon * math.cos(2 * math.pi * i / segments), rayon * math.sin(2 * math.pi * i / segments))
            for i in range(segments)]
    return _prisme(cle, poly, 0.0, hauteur, mat, rot=rot, t=base)


def _barre(cle, p0, p1, section, mat, au_sol=False):
    """Barre de section carrée de `p0` à `p1` ; `au_sol` : p0 relevé pour que le coin le plus bas soit à z = 0."""
    for _ in range(6 if au_sol else 1):
        d = _unit(_sub(p1, p0))
        a1 = _cross(d, (0.0, 0.0, 1.0))
        a1 = _unit(a1) if _dot(a1, a1) > EPS else (1.0, 0.0, 0.0)
        a2 = _cross(d, a1)
        rot = tuple(tuple((a1, a2, d)[j][i] for j in range(3)) for i in range(3))     # colonnes a1, a2, d
        if au_sol:
            p0 = (p0[0], p0[1], section / 2 * (abs(a1[2]) + abs(a2[2])))
    longueur = math.sqrt(_dot(_sub(p1, p0), _sub(p1, p0)))
    return _prisme(cle, _rect(-section / 2, -section / 2, section / 2, section / 2), 0.0, longueur, mat, rot=rot, t=p0)


def _transformer(parties, rot, t):
    """Applique rot puis t à des pièces (sommets, enveloppes, axes)."""
    def sat(s):
        return {"sommets": [_add(_mv(rot, v), t) for v in s["sommets"]], "normales": [_mv(rot, n) for n in s["normales"]],
                "aretes": [_mv(rot, n) for n in s["aretes"]]}
    for p in parties:
        p["sommets"] = [_add(_mv(rot, s), t) for s in p["sommets"]]
        p["sat"] = sat(p["sat"])
        if p.get("convexes"):
            p["convexes"] = [sat(s) for s in p["convexes"]]
    return parties


def triangles_partie(p):
    return sum(len(f) - 2 for _, f in p["faces"])


# ====================================================================== atlas commun (pur : disposition)

def _meuble(nom, nm):
    m = next((x for x in maison.meubles(nom) if x["nom"] == nm), None)
    if m is None:
        raise ValueError(f"{nom} : meuble porteur {nm} absent")
    return m


def _rangement(nom, o):
    """Objets rangés dans des cases (vinyles, mangas ; A04 : boîtiers de jeux, rangés comme les mangas) : [(case,
    case_boite, [(clé, x0, x1, recul, couleur, données)])]
    en mètres, repère du meuble. Contrôle : tout tient dans la largeur de la case. A10 : `vide_avant_bloc` (vinyles) met
    la place libre de la case avant ce bloc (sans lui, elle reste au bout) : les blocs suivants calent sur l'autre côté."""
    md = style()["modeles"][o["type"]]
    m = _meuble(nom, o["support"]["meuble"])
    cs = meubles.cases(m)
    res = []
    for c in o["cases"]:
        cle_case = tuple(c["case"]) if isinstance(c["case"], list) else c["case"]
        if cle_case not in cs:
            raise ValueError(f"{nom} : {o['nom']} dans la case {c['case']} absente de {m['nom']}")
        (a, b) = cs[cle_case]
        x = a[0] + md["jeu_cote"]
        elems = []
        if o["type"] == "vinyles":
            libre = (b[0] - a[0] - 2 * md["jeu_cote"] - (len(c["blocs"]) - 1) * md["ecart_blocs"]
                     - sum(bl["pochettes"] for bl in c["blocs"]) * md["epaisseur"])
            for i, bl in enumerate(c["blocs"]):
                w = bl["pochettes"] * md["epaisseur"]
                if i == c.get("vide_avant_bloc"):
                    x += max(libre, 0.0)
                elems.append((f"bloc_{i}", x, x + w, bl["recul"], None, bl))
                x += w + md["ecart_blocs"]
            x -= md["ecart_blocs"]
        else:
            for i, s in enumerate(c["series"]):
                w = s["tomes"] * md["tome"][0]
                elems.append((f"serie_{i}", x, x + w, 0.0, s.get("couleur"), s))
                x += w + md["ecart_series"]
            x -= md["ecart_series"]
        if x > b[0] - md["jeu_cote"] + EPS:
            raise ValueError(f"{nom} : {o['nom']} ne tient pas dans la case {c['case']} ({x:.3f} > "
                             f"{b[0] - md['jeu_cote']:.3f})")
        res.append((cle_case, (a, b), elems))
    return res


def _region_propre(c):
    """Vrai si la case a sa propre région dans l'atlas ; faux (A10) si ses blocs relisent les tranches d'une autre case
    (`tranches`). Une case ne mélange pas les deux."""
    relus = ["tranches" in bl for bl in c.get("blocs", [])]
    if any(relus) and not all(relus):
        raise ValueError(f"case {c['case']} : `tranches` sur tous les blocs ou sur aucun")
    return not any(relus)


def _region_bloc(nom, o, md, at, bl):
    """A10 : (u0, u1, y, hauteur) en px d'un bloc qui relit `pochettes` tranches d'un bloc d'une autre case, à partir de la
    tranche `debut` ; `miroir` = de droite à gauche."""
    s = bl["tranches"]
    case, _, elems = next(r for r in _rangement(nom, o) if r[0] == tuple(s["case"]))
    if (o["nom"], case) not in at["regions"]:
        raise ValueError(f"{nom} : {o['nom']} : la case {s['case']} n'a pas de région dans l'atlas")
    _, xs, _, _, _, source = elems[s["bloc"]]
    if s["debut"] < 0 or s["debut"] + bl["pochettes"] > source["pochettes"]:
        raise ValueError(f"{nom} : {o['nom']} : tranches {s} hors du bloc source ({source['pochettes']} pochettes)")
    rx, ry, _, rh = at["regions"][(o["nom"], case)]
    u0 = rx + (xs - elems[0][1] + s["debut"] * md["epaisseur"]) * at["densite"]
    u1 = u0 + bl["pochettes"] * md["epaisseur"] * at["densite"]
    return (u1, u0, ry, rh) if s["miroir"] else (u0, u1, ry, rh)


def atlas(nom):
    """Disposition du petit atlas commun des petits objets d'une pièce : {"taille": (w, h), "regions": {clé:
    (x, y, w, h) px, y depuis le haut}, "pastilles": {clé: (x, y, w, h)}, "densite": px/m}. Une région par case
    rangée (largeur occupée × hauteur de l'objet, à `densite_px_m`), une pastille par couleur annexe et par couleur
    de série ; rangement en lignes, `marge_px` autour de chaque rectangle. A04 : boîtiers de jeux (région par case,
    comme les mangas) ; A11 : plus de région pour les faces des pochettes posées de face (nœuds à part). A10 : pas de
    région pour une case dont les blocs relisent les tranches d'une autre (`tranches`)."""
    sa = style()["atlas"]
    W, H = sa["taille_px"]
    d, mg, ps = sa["densite_px_m"], sa["marge_px"], sa["pastille_px"]
    rects, pastilles = [], []
    for o in maison.petits_objets(nom):
        if o["type"] not in ("vinyles", "mangas", "jeux", "pochettes"):
            continue
        md = style()["modeles"][o["type"]]
        if o["type"] != "pochettes":             # A11 : pochettes de face : seulement la pastille de leur tranche
            haut = md["pochette"] if o["type"] == "vinyles" else md["tome"][2]
            for c, (case, (a, b), elems) in zip(o["cases"], _rangement(nom, o)):
                if not _region_propre(c):
                    continue
                larg = elems[-1][2] - elems[0][1]
                rects.append(((o["nom"], case), math.ceil(larg * d), math.ceil(haut * d)))
        for k in sorted(o.get("couleurs_annexes", {})):
            pastilles.append(((o["nom"], k), o["couleurs_annexes"][k]))
        if o["type"] == "mangas":
            for c in o["cases"]:
                for s in c["series"]:
                    if (o["nom"], s["couleur"]) not in [p[0] for p in pastilles]:
                        pastilles.append(((o["nom"], s["couleur"]), s["couleur"]))
    regions, pos = {}, {}
    x, y, h_ligne = 0, 0, 0
    for cle, w, h in rects + [(p[0], ps, ps) for p in pastilles]:
        if x + w + 2 * mg > W:
            x, y, h_ligne = 0, y + h_ligne, 0
        if y + h + 2 * mg > H or w + 2 * mg > W:
            raise ValueError(f"{nom} : atlas {W} × {H} px trop petit pour {cle} ({w} × {h} px)")
        (regions if cle in [r[0] for r in rects] else pos)[cle] = (x + mg, y + mg, w, h)
        x += w + 2 * mg
        h_ligne = max(h_ligne, h + 2 * mg)
    return {"taille": (W, H), "regions": regions, "pastilles": pos, "couleurs": dict(pastilles), "densite": d,
            "occupe_px": y + h_ligne}


def _uv_rect(at, x0, y0, x1, y1):
    """Coins (bas-gauche, bas-droit, haut-droit, haut-gauche) d'un rectangle de pixels (y depuis le haut) en UV
    (v = 0 en bas de l'image, comme Blender)."""
    W, H = at["taille"]
    u0, u1, v0, v1 = x0 / W, x1 / W, 1 - y1 / H, 1 - y0 / H
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def _uv_texel(at, u, vers, y):
    """A10 : centre du premier texel entier à partir du bord `u`, en allant vers `vers` : une couleur unie de l'atlas."""
    x = math.ceil(u - EPS) if vers > u else math.floor(u + EPS) - 1
    return _uv_rect(at, x + 0.25, math.floor(y) + 0.25, x + 0.75, math.floor(y) + 0.75)


def _uv_pastille(at, cle):
    x, y, w, h = at["pastilles"][cle]
    return _uv_rect(at, x + w / 4, y + h / 4, x + 3 * w / 4, y + 3 * h / 4)


# ====================================================================== modèles (pur)

@_type("guitare")
def _guitare(nom, o, md):
    """Guitare à double pan coupé debout, inclinée en arrière sur son support en A (nœud « support »)."""
    c = md["corps"]
    W, Hc, e, L = c["largeur"], c["hauteur"], c["epaisseur"], md["longueur"]
    droite = [tuple(p) for p in c["contour"]]
    contour = [(u * W / 2, v * Hc) for u, v in droite + [(-u, v) for (u, v) in reversed(droite[1:-1])]]
    rx = rotation(90.0, 0.0, 0.0)        # plan (a, b) -> (x, z) ; c -> -y : c = +e/2 est la face avant (y = -e/2)
    g = [_prisme("corps", contour, -e / 2, e / 2, "rouge_guitare", rot=rx)]
    pl = md["plaque"]
    g.append(_prisme("plaque", [(u * W / 2, v * Hc) for u, v in pl["contour"]], e / 2, e / 2 + pl["epaisseur"],
                     "blanc_casse", rot=rx))
    avant = e / 2 + pl["epaisseur"]
    sx, sy, sz = md["micros"]["taille"]
    for i, v in enumerate(md["micros"]["v"]):
        g.append(_boite(f"micro_{i}", (-sx / 2, -(avant + sy), v * Hc - sz / 2), (sx / 2, -avant, v * Hc + sz / 2),
                        "plastique"))
    sx, sy, sz = md["chevalet"]["taille"]
    v = md["chevalet"]["v"]
    g.append(_boite("chevalet", (-sx / 2, -(avant + sy), v * Hc - sz / 2), (sx / 2, -avant, v * Hc + sz / 2), "alu"))
    b = md["boutons"]
    for i, (u, v) in enumerate(b["positions"]):
        g.append(_cylindre(f"bouton_{i}", b["rayon"], b["hauteur"], b["segments"], (u * W / 2, -avant, v * Hc),
                           "plastique", rot=rx))
    m, th, to = md["manche"], md["tete"], md["touche"]
    y_av = -(e / 2 + m["avance"])                       # face avant du manche
    z0, z1 = m["debut_v"] * Hc, L - th["hauteur"]
    g.append(_boite("manche", (-m["largeur"] / 2, y_av, z0), (m["largeur"] / 2, y_av + m["epaisseur"], z1), "erable"))
    g.append(_boite("touche", (-to["largeur"] / 2, y_av - to["epaisseur"], z0), (to["largeur"] / 2, y_av, z1), "touche"))
    yc = y_av + m["epaisseur"] / 2
    g.append(_boite("tete", (-th["largeur"] / 2, yc - th["epaisseur"] / 2, z1), (th["largeur"] / 2, yc + th["epaisseur"] / 2, L),
                    "erable"))
    mc = md["mecaniques"]
    sx, sy, sz = mc["taille"]
    for cote in (-1, 1):
        for k in range(mc["par_cote"]):
            z = z1 + mc["premiere"] + k * mc["pas"]
            xa, xb = cote * th["largeur"] / 2, cote * (th["largeur"] / 2 + sx)
            g.append(_boite(f"mecanique_{'g' if cote < 0 else 'd'}{k}", (min(xa, xb), yc - sy / 2, z - sz / 2),
                            (max(xa, xb), yc + sy / 2, z + sz / 2), "alu"))
    if max(s[2] for p in g for s in p["sommets"]) > L + EPS:
        raise ValueError(f"{o['nom']} : guitare plus longue que {L} m")
    # inclinaison en arrière (le haut part vers +y), puis pose : point le plus bas sur le berceau, centre du bas du
    # corps au-dessus du milieu du berceau
    s = md["support"]
    S, Ls, Ps = s["section"], s["largeur"], s["profondeur"]
    alpha = md["inclinaison_deg"]
    rt = rotation(-alpha, 0.0, 0.0)
    _transformer(g, rt, (0.0, 0.0, 0.0))
    zc, bp = s["berceau_h"], s["berceau_profondeur"]
    y_ber = -Ps / 2 + bp / 2
    dz = zc - min(v[2] for p in g for v in p["sommets"])
    pose = (0.0, y_ber, dz)
    _transformer(g, I3, pose)

    def vers_support(p):                     # point du repère de la guitare debout -> repère du support
        return _add(_mv(rt, p), pose)
    sup = []
    for cote, nomc in ((-1, "g"), (1, "d")):
        x = cote * (Ls / 2 - S / 2)
        sup.append(_boite(f"pied_{nomc}", (x - S / 2, -Ps / 2, 0.0), (x + S / 2, Ps / 2, S), "noir_satine"))
        sup.append(_boite(f"poteau_{nomc}", (x - S / 2, y_ber - S / 2, S), (x + S / 2, y_ber + S / 2, zc - S), "noir_satine"))
        xl = cote * s["berceau_largeur"] / 2
        sup.append(_boite(f"levre_{nomc}", (min(xl, xl - cote * s["levre_l"]), y_ber - bp / 2, zc),
                          (max(xl, xl - cote * s["levre_l"]), y_ber - bp / 2 + s["levre_ep"], zc + s["levre_h"]), "noir_satine"))
    sup.append(_boite("traverse", (-Ls / 2 + S, Ps / 2 - S, 0.0), (Ls / 2 - S, Ps / 2, S), "noir_satine"))
    sup.append(_boite("berceau", (-s["berceau_largeur"] / 2, y_ber - bp / 2, zc - S), (s["berceau_largeur"] / 2, y_ber + bp / 2, zc),
                      "noir_satine"))
    # montant et fourche : dessinés dans le repère de la guitare debout (parallèles à son dos), puis inclinés avec
    # elle ; le coin le plus bas du montant touche le sol
    j = s["jeu_dos"]
    yd0, yd1 = e / 2 + j, e / 2 + j + S
    z_bas = (yd1 * math.sin(math.radians(alpha)) - dz) / math.cos(math.radians(alpha))
    hf = s["hauteur_fourche"]
    fl, fh = s["fourche"]
    mt = [_boite("montant", (-S / 2, yd0, z_bas), (S / 2, yd1, hf + fh / 2), "noir_satine"),
          _boite("fourche", (-fl / 2, y_av + m["epaisseur"] + j, hf - fh / 2), (fl / 2, yd1, hf + fh / 2), "noir_satine")]
    _transformer(mt, rt, pose)
    sup += mt
    haut_jambe = vers_support((0.0, (yd0 + yd1) / 2, s["jambe_v"] * hf))
    sup.append(_barre("jambe", (0.0, Ps / 2 - S / 2, 0.0), haut_jambe, S, "noir_satine", au_sol=True))
    for p in sup:
        p["noeud"] = "support"
    return {"parties": g + sup, "appuis": [{"noeud": None, "sur": ("support", "berceau")}],
            "infos": {"inclinaison_deg": alpha}}


@_type("moniteur")
@_type("tele")
def _tele(nom, o, md):
    """Écran plat sur pied : cadre, dos, col, socle (nœud principal) ; dalle 16:9 (nœud « dalle »), UV 0-1."""
    L, H, ep, cc = md["largeur"], md["hauteur"], md["epaisseur"], md["cadre_cote"]
    rw, rh = md["ratio"]
    dl = L - 2 * cc
    dh = dl * rh / rw
    if dh > H - 2 * cc + EPS:
        raise ValueError(f"{o['nom']} : dalle {dl:.3f} × {dh:.3f} m trop haute pour le cadre ({H} m)")
    sx, sy, sz = md["socle"]
    zb, r = md["hauteur_bas"], md["recul"]
    y0, y1 = r - ep / 2, r + ep / 2
    parties = [_boite("socle", (-sx / 2, -sy / 2, 0.0), (sx / 2, sy / 2, sz), "noir_cadre"),
               _boite("cadre", (-L / 2, y0, zb), (L / 2, y1, zb + H), "noir_cadre")]
    dx, dy, dzz = md["dos"]
    zc = zb + H / 2
    parties.append(_boite("dos", (-dx / 2, y1, zc - dzz / 2), (dx / 2, y1 + dy, zc + dzz / 2), "noir_cadre"))
    cx, cy = md["col"]
    parties.append(_boite("col", (-cx / 2, y1, sz), (cx / 2, y1 + cy, zc), "noir_cadre"))
    zd, yd = zb + (H - dh) / 2, y0 - md["decalage_dalle"]
    dalle = _quad("dalle", [(-dl / 2, yd, zd), (dl / 2, yd, zd), (dl / 2, yd, zd + dh), (-dl / 2, yd, zd + dh)],
                  f"ecran_{o['nom']}" if o.get("couleur_dalle") else "ecran",
                  [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
    dalle["noeud"] = "dalle"
    parties.append(dalle)
    diag = math.hypot(dl, dh) / 0.0254
    return {"parties": parties, "appuis": [],
            "infos": {"ecran": {"largeur_m": round(dl, 4), "hauteur_m": round(dh, 4), "ratio": f"{rw}:{rh}",
                                "diagonale_pouces": round(diag, 1)}}}


@_type("console")
def _console(nom, o, md):
    w, d, h = o["dimensions"]
    bx, by, bz = md["bande"]
    return {"parties": [_boite("corps", (-w / 2, -d / 2, 0.0), (w / 2, d / 2, h), "noir_mat"),
                        _boite("bande", (-bx / 2, -d / 2 - by, (h - bz) / 2), (bx / 2, -d / 2, (h + bz) / 2), "gris_clair")],
            "appuis": [], "infos": {}}


@_type("manette")
def _manette(nom, o, md):
    cx, cy, cz = md["corps"]
    px, py, pz = md["poignee"]
    p = [_boite("corps", (-cx / 2, -cy / 2, 0.0), (cx / 2, cy / 2, cz), "plastique")]
    for cote, nc in ((-1, "g"), (1, "d")):
        p.append(_boite_c(f"poignee_{nc}", (px, py, pz), (cote * md["poignee_ecart"], cy / 2 - py / 2, pz / 2), "plastique",
                          rot=rotation(0.0, 0.0, cote * md["poignee_angle_deg"])))
    st = md["stick"]
    for i, (x, y) in enumerate(st["positions"]):
        p.append(_cylindre(f"stick_{i}", st["rayon"], st["hauteur"], st["segments"], (x, y, cz), "gris_clair"))
    a, b, h = md["croix"]
    x, y = md["croix_position"]
    p.append(_boite("croix_h", (x - a / 2, y - b / 2, cz), (x + a / 2, y + b / 2, cz + h), "gris_clair"))
    p.append(_boite("croix_v", (x - b / 2, y - a / 2, cz), (x + b / 2, y + a / 2, cz + h), "gris_clair"))
    bo = md["bouton"]
    for i, (x, y) in enumerate(bo["positions"]):
        p.append(_cylindre(f"bouton_{i}", bo["rayon"], bo["hauteur"], bo["segments"], (x, y, cz), "gris_clair"))
    return {"parties": p, "appuis": [], "infos": {}}


@_type("platine")
def _platine(nom, o, md):
    """Socle, plaque, plateau, disque, étiquette, pivot, bras, boutons (nœud principal) ; couvercle fumé fermé
    (nœud « couvercle », cinq faces)."""
    L, P, H = o["dimensions"]
    sh, pe, pr = md["socle_h"], md["plaque_ep"], md["plaque_retrait"]
    p = [_boite("socle", (-L / 2, -P / 2, 0.0), (L / 2, P / 2, sh), "noir_mat"),
         _boite("plaque", (-L / 2 + pr, -P / 2 + pr, sh), (L / 2 - pr, P / 2 - pr, sh + pe), "alu")]
    zt = sh + pe
    pt, di, et = md["plateau"], md["disque"], md["etiquette"]
    cx, cy = pt["centre"]
    p.append(_cylindre("plateau", pt["rayon"], pt["hauteur"], pt["segments"], (cx, cy, zt), "alu"))
    z2 = zt + pt["hauteur"]
    p.append(_cylindre("disque", di["rayon"], di["hauteur"], pt["segments"], (cx, cy, z2), "disque"))
    z3 = z2 + di["hauteur"]
    p.append(_cylindre("etiquette", et["rayon"], et["hauteur"], et["segments"], (cx, cy, z3), "etiquette"))
    pv = md["pivot"]
    vx, vy = pv["centre"]
    p.append(_cylindre("pivot", pv["rayon"], pv["hauteur"], pv["segments"], (vx, vy, zt), "alu"))
    bx, by, bz = md["bras"]["taille"]
    rb = rotation(0.0, 0.0, md["bras"]["angle_deg"])
    centre = _add((vx, vy, zt + pv["hauteur"] - bz / 2), _mv(rb, (0.0, -by / 2, 0.0)))
    p.append(_boite_c("bras", (bx, by, bz), centre, "alu", rot=rb))
    bt = md["boutons"]
    sx, sy, sz = bt["taille"]
    for i, x in enumerate(bt["x"]):
        p.append(_boite(f"bouton_{i}", (x - sx / 2, -P / 2 - sy, sh / 2 - sz / 2), (x + sx / 2, -P / 2, sh / 2 + sz / 2), "alu"))
    haut = max(v[2] for q in p for v in q["sommets"])
    if haut > H - EPS:
        raise ValueError(f"{o['nom']} : platine de {haut:.3f} m sous un couvercle à {H} m")
    cv = _boite("couvercle", (-L / 2, -P / 2, sh), (L / 2, P / 2, H), "couvercle", sans_bas=True)
    cv["noeud"] = "couvercle"
    p.append(cv)
    return {"parties": p, "appuis": [], "infos": {}}


def _ranges(nom, o, md, hauteur, profondeur, retrait):
    """Pavés des objets rangés (vinyles, mangas) dans le repère du meuble porteur, UV de l'atlas : façade (-y) =
    tranches (région de la case), dessus et dessous = pastille « carton » ou « pages », côtés = couverture (vinyles)
    ou couleur de la série (mangas)."""
    at = atlas(nom)
    p = []
    for case, (a, b), elems in _rangement(nom, o):
        x_case = elems[0][1]
        for cle, x0, x1, recul, couleur, donnees in elems:
            if "tranches" in donnees:
                u0, u1, ry, rh = _region_bloc(nom, o, md, at, donnees)
            else:
                rx, ry, _, rh = at["regions"][(o["nom"], case)]
                u0 = rx + (x0 - x_case) * at["densite"]
                u1 = rx + (x1 - x_case) * at["densite"]
            y0 = a[1] + retrait + recul
            if o["type"] == "vinyles":
                dessus, cote = _uv_pastille(at, (o["nom"], "carton")), _uv_pastille(at, (o["nom"], "couverture"))
            elif o["type"] == "jeux":                    # A04 : dessus et côtés du bloc = plastique du boîtier
                dessus = cote = _uv_pastille(at, (o["nom"], "boitier"))
            else:
                dessus, cote = _uv_pastille(at, (o["nom"], "pages")), _uv_pastille(at, (o["nom"], couleur))
            uv = {"cote_0": _uv_rect(at, u0, ry, u1, ry + rh), "haut": dessus, "bas": dessus, "cote_2": dessus,
                  "cote_1": cote, "cote_3": cote}
            if "tranches" in donnees:                    # A10 : flanc de la couleur de la tranche du bord (visible côté vide)
                uv["cote_3"], uv["cote_1"] = _uv_texel(at, u0, u1, ry + rh / 2), _uv_texel(at, u1, u0, ry + rh / 2)
            nom_case = "_".join(map(str, case)) if isinstance(case, tuple) else str(case)
            p.append(_boite(f"{cle}_case_{nom_case}", (x0, y0, a[2]), (x1, y0 + profondeur, a[2] + hauteur), "atlas", uv=uv))
    return p


@_type("vinyles")
def _vinyles(nom, o, md):
    return {"parties": _ranges(nom, o, md, md["pochette"], md["pochette"], md["retrait"]), "appuis": [], "infos": {}}


@_type("mangas")
def _mangas(nom, o, md):
    t = md["tome"]
    return {"parties": _ranges(nom, o, md, t[2], t[1], md["retrait"]), "appuis": [], "infos": {}}


@_type("jeux")
def _jeux(nom, o, md):
    """A04 : boîtiers de jeux debout dans une case (rangés comme les mangas, un pavé par série)."""
    t = md["tome"]
    return {"parties": _ranges(nom, o, md, t[2], t[1], md["retrait"]), "appuis": [], "infos": {}}


def _objet(nom, nm):
    o = next((x for x in maison.petits_objets(nom) if x["nom"] == nm), None)
    if o is None:
        raise ValueError(f"{nom} : objet {nm} absent")
    return o


def _fenetre(nom, o):
    f = next((x for x in maison.ouvertures(nom) if x["nom"] == o["fenetre"]), None)
    if f is None:
        raise ValueError(f"{nom} : {o['nom']} : fenêtre {o['fenetre']} absente")
    return f


def _rx(x0, x1, z0, z1, c0, c1, mat, sans_bas=False):
    """Pavé dessiné dans le plan du mur (a = x, b = z) et extrudé vers la pièce (c de c0 à c1 -> y de -c0 à -c1) :
    sans_bas = sans la face côté mur (c0)."""
    return _prisme(None, _rect(x0, z0, x1, z1), c0, c1, mat, rot=rotation(90.0, 0.0, 0.0), sans_bas=sans_bas)


@_type("tringle")
def _tringle(nom, o, md):
    """A04 : tringle (repère du nœud : origine sur le mur au centre de la fenêtre, à la hauteur de l'axe ; x le long
    du mur, -y vers la pièce) : barre à `segments` côtés, deux supports (platine murale sans face arrière, bras)."""
    f = _fenetre(nom, o)
    dm = style()["decalage_mur"]
    r = md["diametre"] / 2
    yc = -(md["decollement"] - dm)                       # axe à `decollement` de la face du mur
    t0 = f["centre"] - o["position"][0]
    L = f["largeur"] + 2 * md["depassement"]
    barre = _cylindre("barre", r, L, md["segments"], (t0 - L / 2, yc, 0.0), "noir_satine", rot=rotation(0.0, 90.0, 0.0))
    p = [barre]
    pw, pe, ph = md["supports"]["platine"]
    b = md["supports"]["bras"]
    for i, t in enumerate(md["supports"]["t"]):
        x = t0 + t
        pl = _rx(x - pw / 2, x + pw / 2, -ph / 2, ph / 2, 0.0, pe, "noir_satine", sans_bas=True)
        pl["cle"] = f"platine_{i}"
        p.append(pl)
        p.append(_boite(f"bras_{i}", (x - b / 2, yc, -b / 2), (x + b / 2, -pe, b / 2), "noir_satine"))
    return {"parties": p, "appuis": [], "infos": {"axe_y": yc, "rayon": r}}


def _profil_pli(xa, xb, n, plis, a, yb):
    """Profil d'un pan : n + 1 points de xa à xb (x croissant), creux (y = yb) aux bords et tous les 1 / plis,
    crêtes à yb - 2a."""
    return [(xa + (xb - xa) * i / n, yb - a * (1 - math.cos(2 * math.pi * plis * i / n))) for i in range(n + 1)]


def _longueur(profil):
    return sum(math.dist(profil[i], profil[i + 1]) for i in range(len(profil) - 1))


@_type("rideaux")
def _rideaux(nom, o, md):
    """A04 : deux pans de lin pendus devant la tringle (repère du nœud = celui de la tringle). Forme de base =
    ouverts ; `etats["ferme"]` de chaque pan = mêmes sommets, fermés (morph target). Même longueur de tissu dans
    les deux états : l'amplitude des plis ouverts est recalculée (dichotomie)."""
    tr = _objet(nom, o["support"]["objet"])
    mt = style()["modeles"]["tringle"]
    f = _fenetre(nom, o)
    dm = style()["decalage_mur"]
    p = maison.piece(nom)
    t0 = f["centre"] - tr["position"][0]
    avant = mt["diametre"] / 2 * max(-math.sin(2 * math.pi * k / mt["segments"]) for k in range(mt["segments"]))
    yb = -(mt["decollement"] - dm) - avant - md["jeu_tringle"]          # dos des plis, devant la tringle
    z0 = p["sol_z"] + md["bas_sol"] - tr["position"][1]
    z1 = mt["diametre"] / 2                                                     # haut de la tringle
    n = md["plis"] * md["points_par_pli"]
    ext = f["largeur"] / 2 + md["debord_fenetre"]
    rc = md["recouvrement"] / 2
    ac = md["amplitude_ferme"]
    # pan sud (x < 0) : bord extérieur en t0 - ext ; pan nord (x > 0) : bord extérieur en t0 + ext
    fermes = {"sud": _profil_pli(t0 - ext, t0 + rc, n, md["plis"], ac, yb),
              "nord": _profil_pli(t0 - rc, t0 + ext, n, md["plis"], ac, yb)}
    longueur = _longueur(fermes["sud"])
    lo = md["largeur_ouvert"]

    def ouvert(cote, a):
        if cote == "sud":
            return _profil_pli(t0 - ext, t0 - ext + lo, n, md["plis"], a, yb)
        return _profil_pli(t0 + ext - lo, t0 + ext, n, md["plis"], a, yb)
    a0, a1 = ac, 1.0
    for _ in range(80):
        am = (a0 + a1) / 2
        a0, a1 = (am, a1) if _longueur(ouvert("sud", am)) < longueur else (a0, am)
    ao = (a0 + a1) / 2
    # recouvrement fermé : le pan nord passe devant le pan sud (avancé, puis rampe vers sa ligne)
    avance = 2 * ac + md["ecart_recouvrement"]
    x_plein = t0 + rc + md["ecart_recouvrement"]                   # au-delà du bord du pan sud
    x_fin = x_plein + md["rampe_recouvrement"]
    fermes["nord"] = [(x, y - avance * min(1.0, max(0.0, (x_fin - x) / (x_fin - x_plein)))) for x, y in fermes["nord"]]
    parties = []
    for cote in ("sud", "nord"):
        po = _nappe(f"pan_{cote}", ouvert(cote, ao), z0, z1, "lin")
        pf = _nappe(f"pan_{cote}", fermes[cote], z0, z1, "lin")
        po["etats"] = {md["morph"]: {"sommets": pf["sommets"], "sat": pf["sat"], "convexes": pf["convexes"]}}
        parties.append(po)
    return {"parties": parties, "appuis": [],
            "infos": {"amplitude_ouvert": ao, "amplitude_ferme": ac, "longueur_tissu": longueur, "dos_y": yb,
                      "haut_z": z1, "bas_z": z0}}


@_type("diplome")
@_type("affiche")
def _affiche(nom, o, md):
    """A04 : cadre noir (quatre baguettes sans face arrière, nœud principal) et image (nœud « image »,
    quadrilatère UV 0-1 en retrait derrière la face du cadre). Repère : origine sur le mur au milieu du bas du
    cadre, -y vers la pièce."""
    w, h = md["image"]
    rw, rh = md["ratio"]
    if abs(w / h - rw / rh) > 1e-9:
        raise ValueError(f"{o['nom']} : image {w} × {h} m hors du rapport {rw}:{rh}")
    c, e = md["cadre_face"], md["cadre_ep"]
    W, H = w + 2 * c, h + 2 * c
    p = []
    for cle, (x0, z0, x1, z1) in (("cadre_g", (-W / 2, 0.0, -w / 2, H)), ("cadre_d", (w / 2, 0.0, W / 2, H)),
                                  ("cadre_b", (-w / 2, 0.0, w / 2, c)), ("cadre_h", (-w / 2, H - c, w / 2, H))):
        q = _rx(x0, x1, z0, z1, 0.0, e, "noir_cadre", sans_bas=True)
        q["cle"] = cle
        p.append(q)
    yi = -(e - md["retrait_image"])
    img = _quad("image", [(-w / 2, yi, c), (w / 2, yi, c), (w / 2, yi, c + h), (-w / 2, yi, c + h)], f"image_{o['nom']}",
                [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
    img["noeud"] = "image"
    p.append(img)
    return {"parties": p, "appuis": [],
            "infos": {"image": {"largeur_m": w, "hauteur_m": h, "ratio": f"{rw}:{rh}", "image_px": list(md["image_px"])}}}


@_type("plante_haute")
@_type("plante_petite")
@_type("plante")
def _plante(nom, o, md):
    """A04 : plante basse : pot (tronc de cône, bord, terreau) et feuilles arquées en volumes opaques (une pièce
    par feuille, 10 sommets, 16 triangles ; trois convexes pour les contrôles). Tirage à graine fixe."""
    rng = random.Random(o["graine"])
    pt, bd, te, fe = md["pot"], md["bord"], md["terre"], md["feuilles"]
    seg = pt["segments"]
    zb = pt["hauteur"]
    zt = zb + bd["hauteur"]
    p = [_tronc("pot", pt["rayon_bas"], pt["rayon_haut"], 0.0, zb, seg, "terre_cuite", sans_bas=True),
         _tronc("bord", bd["rayon"], bd["rayon"], zb, zt, seg, "terre_cuite", sans_bas=True)]
    rt = bd["rayon"] - te["retrait"]
    zs = zt + te["epaisseur"]
    p.append(_tronc("terre", rt, rt, zt, zs, seg, "terre", sans_bas=True))
    nb = fe["nombre"]
    claires = set(rng.sample(range(nb), round(fe["claires"] * nb)))
    for k in range(nb):
        psi = 2 * math.pi * (k + rng.uniform(-fe["dispersion_azimut"], fe["dispersion_azimut"])) / nb
        L = rng.uniform(*fe["longueur"])
        w = rng.uniform(*fe["largeur"])
        phi0 = math.radians(rng.uniform(*fe["elevation_deg"]))
        c = math.radians(rng.uniform(*fe["courbure_deg"]))
        rb = rng.uniform(0.0, fe["rayon_base"])
        h = (math.cos(psi), math.sin(psi), 0.0)
        lat = (-math.sin(psi), math.cos(psi), 0.0)
        base = (rb * math.cos(psi), rb * math.sin(psi), zs)

        def point(t):
            dh = (math.sin(phi0) - math.sin(phi0 - c * t)) / c
            dz = (math.cos(phi0 - c * t) - math.cos(phi0)) / c
            return _add(base, _add(_mul(h, L * dh), (0.0, 0.0, L * dz)))

        def section(t, lw):
            ph = phi0 - c * t
            tg = (math.cos(ph) * h[0], math.cos(ph) * h[1], math.sin(ph))
            nm = _unit(_cross(lat, tg))                 # normale de la feuille (vers le haut)
            q = point(t)
            return [_add(q, _mul(lat, lw * w / 2)), _add(q, _mul(nm, fe["epaisseur"] / 2)),
                    _add(q, _mul(lat, -lw * w / 2)), _add(q, _mul(nm, -fe["epaisseur"] / 2))]
        s1 = section(fe["sections"][0], fe["largeurs_sections"][0])
        s2 = section(fe["sections"][1], fe["largeurs_sections"][1])
        bout = point(1.0)
        som = [base] + s1 + s2 + [bout]
        # trois morceaux convexes (base -> s1, s1 -> s2, s2 -> pointe) ; faces orientées vers l'extérieur du morceau
        morceaux = [([0] + [1 + i for i in range(4)], [(0, 1 + i, 1 + (i + 1) % 4) for i in range(4)]),
                    (list(range(1, 9)), [(1 + i, 1 + (i + 1) % 4, 5 + (i + 1) % 4, 5 + i) for i in range(4)]),
                    ([5 + i for i in range(4)] + [9], [(5 + i, 5 + (i + 1) % 4, 9) for i in range(4)])]
        orient = []
        for idx, fs in morceaux:
            ctr = _mul(tuple(sum(som[i][j] for i in idx) for j in range(3)), 1.0 / len(idx))
            for fc in fs:
                v = [som[i] for i in fc]
                nf = _cross(_sub(v[1], v[0]), _sub(v[2], v[0]))
                orient.append(tuple(reversed(fc)) if _dot(nf, _sub(v[0], ctr)) < 0 else fc)
        mat = "feuille_claire" if k in claires else "feuille"
        conv = [_sat_poly([base] + s1, [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (1, 2, 3, 4)]),
                _sat_poly(s1 + s2, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 1, 2, 3), (4, 5, 6, 7)]),
                _sat_poly(s2 + [bout], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (0, 1, 2, 3)])]
        p.append({"cle": f"feuille_{k}", "sommets": som, "faces": [(f"f{i}", fc) for i, fc in enumerate(orient)],
                  "mat": mat, "uv": {}, "sat": _sat_poly(som, orient), "convexes": conv, "noeud": None})
    haut = max(v[2] for q in p for v in q["sommets"])
    if haut > md["hauteur_max"] + EPS:
        raise ValueError(f"{o['nom']} : plante de {haut:.3f} m (au plus {md['hauteur_max']} m)")
    return {"parties": p, "appuis": [], "infos": {"hauteur": haut}}


# ====================================================================== A12 : petits objets du bureau (pur)

@_type("clavier")
def _clavier(nom, o, md):
    L, P, H = md["corps"]
    mg, j, n = md["marge"], md["jeu"], md["rangs"]
    p = [_boite("corps", (-L / 2, -P / 2, 0.0), (L / 2, P / 2, H), "noir_mat")]
    w, d = L - 2 * mg, (P - 2 * mg - (n - 1) * j) / n
    for k in range(n):
        y = -P / 2 + mg + k * (d + j)
        for i, (a, b) in enumerate(md["blocs"]):
            p.append(_boite(f"rang_{k}_{i}", (-L / 2 + mg + a * w, y, H), (-L / 2 + mg + b * w, y + d, H + md["touche_h"]),
                            "touche_clavier", sans_bas=True))
    return {"parties": p, "appuis": [], "infos": {}}


@_type("rehausseur")
def _rehausseur(nom, o, md):
    L, P, H = md["taille"]
    e = md["ep"]
    p = [_boite("tablette", (-L / 2, -P / 2, H - e), (L / 2, P / 2, H), "bois_clair_uni")]
    p += [_boite(f"joue_{i}", (x, -P / 2, 0.0), (x + e, P / 2, H - e), "bois_clair_uni") for i, x in enumerate((-L / 2, L / 2 - e))]
    return {"parties": p, "appuis": [], "infos": {}}


@_type("tapis_souris")
def _tapis_souris(nom, o, md):
    L, P, H = md["taille"]
    return {"parties": [_boite("tapis", (-L / 2, -P / 2, 0.0), (L / 2, P / 2, H), "tapis_souris", sans_bas=True)], "appuis": [],
            "infos": {}}


@_type("lattes")
def _lattes(nom, o, md):
    """Lattes verticales contre le mur (origine au milieu du bas), sans face arrière."""
    W, H = md["taille"]
    n, l = md["nombre"], md["largeur"]
    p = []
    for i in range(n):
        x = -W / 2 + i * (W - l) / (n - 1)
        q = _rx(x, x + l, 0.0, H, 0.0, md["epaisseur"], "bois_latte", sans_bas=True)
        q["cle"] = f"latte_{i}"
        p.append(q)
    return {"parties": p, "appuis": [], "infos": {}}


@_type("souris")
def _souris(nom, o, md):
    L, P, H = md["taille"]
    c = [(0.5, -0.25), (0.5, 0.25), (0.28, 0.5), (-0.28, 0.5), (-0.5, 0.25), (-0.5, -0.25), (-0.28, -0.5), (0.28, -0.5)]
    bas = [(x * L, y * P, 0.0) for x, y in c]
    haut = [(x * L * 0.7, y * P * 0.75, H) for x, y in c]
    n = len(c)
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n, 2 * n))]
    return {"parties": [_polyedre("corps", bas + haut, faces, "plastique", faces_cachees=[tuple(range(n))])], "appuis": [],
            "infos": {}}


@_type("lampe")
def _lampe(nom, o, md):
    r, h = md["socle"]
    t, s = md["tete"], md["segments"]
    pts = [tuple(q) for q in md["bras"]]
    p = [_cylindre("socle", r, h, s, (0.0, 0.0, 0.0), "moutarde")]
    p += [_barre(f"bras_{i}", pts[i], pts[i + 1], md["section"], "noir_satine") for i in range(len(pts) - 1)]
    tete = [_tronc("tete", t["r0"], t["r1"], -t["hauteur"], 0.0, s, "abat_jour", sans_bas=True),
            _tronc("diffuseur", t["r0"] * 0.96, t["r0"] * 0.9, -t["hauteur"] - 0.003, -t["hauteur"], s, "ampoule")]
    return {"parties": p + _transformer(tete, rotation(t["angle_deg"], 0.0, 0.0), pts[-1]), "appuis": [], "infos": {}}


@_type("tour_pc")
def _tour_pc(nom, o, md):
    """Tour PC : façade -y, côté vitré -x (nœud « couvercle »)."""
    L, P, H = md["taille"]
    e, z0, v = md["paroi"], md["pieds"], md["vitre_ep"]
    x0, x1, y0, y1 = -L / 2, L / 2, -P / 2, P / 2
    n = "noir_mat"
    p = [_boite(f"pied_{i}", (x0 + 0.02, y, 0.0), (x1 - 0.02, y + 0.04, z0), n) for i, y in enumerate((y0 + 0.03, y1 - 0.07))]
    p += [_boite("fond_bas", (x0, y0, z0), (x1, y1, z0 + e), n), _boite("dessus", (x0, y0, H - e), (x1, y1, H), n),
          _boite("facade", (x0, y0, z0 + e), (x1, y0 + e, H - e), n), _boite("arriere", (x0, y1 - e, z0 + e), (x1, y1, H - e), n),
          _boite("cote", (x1 - e, y0 + e, z0 + e), (x1, y1 - e, H - e), n)]
    xi, zi, hi = x1 - e, z0 + e, H - z0 - 2 * e                 # intérieur
    rv, ev = md["ventilateur"]
    nb = md["ventilateurs"]
    for i in range(nb):
        zc = zi + hi * (i + 0.5) / nb
        for cle, ray, c0, c1, mat in (("anneau", rv, 0.0, ev, "led_tour"), ("helice", rv * 0.82, ev, 2 * ev, "gris_clair")):
            p.append(_cylindre(f"{cle}_{i}", ray, c1 - c0, md["segments"], (0.0, y0 - c0, zc), mat, rot=rotation(90.0, 0.0, 0.0)))
    cx, cy, cz = md["carte"]
    zc = zi + hi / 2
    p.append(_boite("carte", (xi - cx, y1 - e - 0.02 - cy, zc - cz / 2), (xi, y1 - e - 0.02, zc + cz / 2), "carte"))
    gx, gy, gz = md["carte_graphique"]
    p.append(_boite("carte_graphique", (xi - cx - gx, y1 - e - 0.02 - gy, zc - 0.08), (xi - cx, y1 - e - 0.02, zc - 0.08 + gz), "alu"))
    vr, vl = md["ventirad"]
    p.append(_cylindre("ventirad", vr, vl, md["segments"], (xi - cx, y1 - 0.15, zc + 0.08), "led_tour", rot=rotation(0.0, -90.0, 0.0)))
    rx, ry, rz = md["reglette"]
    p.append(_boite("reglette", (x0 + 0.02, -ry / 2, H - e - rz), (x0 + 0.02 + rx, ry / 2, H - e), "led_tour"))
    vitre = _boite("vitre", (x0, y0 + e, z0 + e), (x0 + v, y1 - e, H - e), "verre_tour")
    vitre["noeud"] = "couvercle"
    p.append(vitre)
    return {"parties": p, "appuis": [], "infos": {}}


@_type("panneau_perfore")
def _panneau_perfore(nom, o, md):
    """Panneau contre le mur (origine au milieu du bas) : corps sans face avant ni arrière, face à trous (UV 0-1),
    plaquettes de l'objet [x, z, largeur, hauteur, couleur, rond]."""
    W, H = md["taille"]
    e = md["epaisseur"]
    corps = _rx(-W / 2, W / 2, 0.0, H, 0.0, e, "bois_clair_uni", sans_bas=True)
    corps["cle"] = "corps"
    corps["faces"] = [f for f in corps["faces"] if f[0] != "haut"]
    face = _quad("face", [(-W / 2, -e, 0.0), (W / 2, -e, 0.0), (W / 2, -e, H), (-W / 2, -e, H)], f"perfore_{o['nom']}",
                 [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
    p = [corps, face]
    c0 = e + md["entretoise"]
    c1 = c0 + md["plaquette_ep"]
    rr, re = md["rond"]
    for i, (x, z, l, h, coul, rond) in enumerate(o["plaquettes"]):
        if x < -W / 2 or x + l > W / 2 or z < 0 or z + h > H:
            raise ValueError(f"{o['nom']} : plaquette {i} hors du panneau")
        q = _rx(x, x + l, z, z + h, c0, c1, f"plaquette_{coul}")
        q["cle"] = f"plaquette_{i}"
        t = _rx(x + l / 2 - 0.01, x + l / 2 + 0.01, z + h * 0.8, z + h * 0.8 + 0.02, e, c0, "noir_satine", sans_bas=True)
        t["cle"] = f"attache_{i}"
        p += [q, t]
        if rond:
            p.append(_cylindre(f"rond_{i}", rr, re, md["segments"], (x + l / 2, -c1, z + h / 2), "ceramique", rot=rotation(90.0, 0.0, 0.0)))
    return {"parties": p, "appuis": [], "infos": {}}


@_type("etagere")
def _etagere(nom, o, md):
    L, P, e = md["taille"]
    s, ep, eh = md["equerre"]
    p = [_boite("tablette", (-L / 2, -P, eh), (L / 2, 0.0, eh + e), "bois_clair_uni")]
    for i, x in enumerate((-md["equerre_x"], md["equerre_x"])):
        p.append(_boite(f"equerre_{i}", (x - s / 2, -s / 2, 0.0), (x + s / 2, 0.0, eh), "noir_satine"))
        p.append(_boite(f"console_{i}", (x - s / 2, -ep, eh - s / 2), (x + s / 2, -s / 2, eh), "noir_satine"))
    return {"parties": p, "appuis": [], "infos": {}}


@_type("livres")
def _livres(nom, o, md):
    """Livres debout côte à côte, rangée centrée sur l'objet."""
    rng = random.Random(o["graine"])
    nb = len(maison.style_meubles()["materiaux"]["livres"]["couleurs"])
    ls = [(rng.uniform(*md["largeur"]), rng.uniform(*md["hauteur"])) for _ in range(o["nombre"])]
    x = -(sum(l for l, _ in ls) + md["ecart"] * (len(ls) - 1)) / 2
    p, avant = [], None
    for i, (l, h) in enumerate(ls):
        c = rng.choice([k for k in range(nb) if k != avant])
        avant = c
        d = md["profondeur"]
        p.append(_boite(f"livre_{i}", (x, -d / 2, 0.0), (x + l, d / 2, h), f"livre_{c}", sans_bas=True))
        x += l + md["ecart"]
    return {"parties": p, "appuis": [], "infos": {}}


@_type("tasse")
def _tasse(nom, o, md):
    h, r1, s = md["hauteur"], md["r1"], md["segments"]
    ax, ay, az = md["anse"]
    z0 = (h - az) / 2
    p = [_tronc("tasse", md["r0"], r1, 0.0, h, s, "ceramique", sans_bas=True),
         _cylindre("cafe", r1 * 0.85, 0.001, s, (0.0, 0.0, h), "touche")]
    y = -(md["r0"] + r1) / 2 * math.cos(math.pi / s)
    for i, (za, zb, ya, yb) in enumerate(((z0, z0 + ax, y - ay, y + 0.004), (z0 + az - ax, z0 + az, y - ay, y + 0.004),
                                          (z0 + ax, z0 + az - ax, y - ay, y - ay + ax))):
        p.append(_boite(f"anse_{i}", (-ax / 2, ya, za), (ax / 2, yb, zb), "ceramique"))
    return {"parties": p, "appuis": [], "infos": {}}


@_type("carnets")
def _carnets(nom, o, md):
    L, P, e = md["taille"]
    return {"parties": [_boite_c(f"carnet_{i}", (L, P, e), (0.0, 0.0, (i + 0.5) * e), f"livre_{c}", rot=rotation(0.0, 0.0, a))
                        for i, (c, a) in enumerate(zip(o["couleurs"], md["angles_deg"]))], "appuis": [], "infos": {}}


@_type("pot_crayons")
def _pot_crayons(nom, o, md):
    h, c = md["hauteur"], md["crayon"]
    mats = ("moutarde", "plaquette_c", "plaquette_a")
    return {"parties": [_tronc("pot", md["r0"], md["r1"], 0.0, h, md["segments"], "noir_satine", sans_bas=True)]
            + [_boite(f"crayon_{i}", (x - c / 2, y - c / 2, h), (x + c / 2, y + c / 2, z), mats[i % 3], sans_bas=True)
               for i, (x, y, z) in enumerate(md["crayons"])], "appuis": [], "infos": {}}


def image_diplome(o):
    """Image provisoire neutre d'un diplôme (h, w, 3) sRGB, ligne 0 = haut : papier, filet, barres à la place des lignes,
    pastille de la couleur de l'objet. Sans texte."""
    import numpy as np
    md = style()["modeles"]["diplome"]
    w, h = md["image_px"]
    k = 4
    y, x = np.mgrid[0:h * k, 0:w * k]
    x, y = (x + 0.5) / k / h, (y + 0.5) / k / h                 # unité : hauteur de l'image
    W = w / h

    def srgb(c):
        return np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    img = np.empty((h * k, w * k, 3))
    img[:] = srgb(md["papier"])
    m, f = md["marge"], md["filet"]
    d = np.minimum(np.minimum(x, W - x), np.minimum(y, 1 - y))
    img[(d >= m) & (d <= m + f)] = srgb(o["pastille"])
    for yc, l, e in ((0.24, 0.62, 0.075), (0.42, 0.8, 0.03), (0.5, 0.7, 0.03), (0.58, 0.76, 0.03), (0.8, 0.3, 0.02)):
        img[(np.abs(y - yc) <= e / 2) & (np.abs(x - W / 2 + (0.3 if yc > 0.7 else 0.0)) <= l / 2)] = srgb(md["encre"])
    img[(x - W * 0.76) ** 2 + (y - 0.78) ** 2 <= 0.075 ** 2] = srgb(o["pastille"])
    return img.reshape(h, k, w, k, 3).mean(axis=(1, 3))


def image_ecran(o):
    """Fond d'écran abstrait (h, w, 3) sRGB, ligne 0 = haut : vagues superposées ; `fond_u` = part du panorama montrée par
    l'écran, pour que les vagues continuent d'un écran à l'autre."""
    import numpy as np
    md = style()["modeles"][o["type"]]
    w, h = md["image_px"]
    k = 2
    u0, u1 = o["fond_u"]
    y, x = np.mgrid[0:h * k, 0:w * k]
    u, v = u0 + (u1 - u0) * (x + 0.5) / (w * k), 1.0 - (y + 0.5) / (h * k)
    cs = [np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]) for c in md["fond"]]
    img = np.empty((h * k, w * k, 3))
    img[:] = cs[-1]
    n = len(cs) - 1
    for i in range(n - 1, -1, -1):               # de la vague du fond (haute) à celle de devant (basse)
        haut = (i + 1) / (n + 0.6) + 0.13 * np.sin(2 * np.pi * (u * (1.0 + 0.35 * i) + 0.23 * i)) \
            + 0.04 * np.sin(2 * np.pi * (u * 2.7 + 0.41 * i))
        d = haut - v
        ombre = 0.72 + 0.28 * np.exp(-np.clip(d, 0, None) * 5.0)      # crête plus claire
        img = np.where((d >= 0)[..., None], cs[i] * ombre[..., None], img)
    return img.reshape(h, k, w, k, 3).mean(axis=(1, 3))


def image_perforee():
    """Face du panneau perforé (h, w, 3) sRGB : trous ronds au pas du modèle, grille centrée."""
    import numpy as np
    md = style()["modeles"]["panneau_perfore"]
    W, H = md["taille"]
    pas, n, k = md["pas_trou"], md["px_par_trou"], 4
    w, h = (int(round(v / pas)) * n for v in (W, H))
    y, x = np.mgrid[0:h * k, 0:w * k]
    x, y = ((x + 0.5) / k / n) % 1.0 - 0.5, ((y + 0.5) / k / n) % 1.0 - 0.5

    def srgb(c):
        return np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    img = np.where((x * x + y * y <= (md["rayon_trou"] / pas) ** 2)[..., None], srgb(md["trou"]), srgb(md["couleur"]))
    return img.reshape(h, k, w, k, 3).mean(axis=(1, 3))


def _dessus(nom, o):
    """Dessus d'un objet porteur (support « objet ») : ((x0, y0, z), (x1, y1, z)) dans le repère de la pièce."""
    origine, rot = _pose(nom, o)
    ps = _TYPES[o["type"]](nom, o, style()["modeles"][o["type"]])["parties"]
    a, b = boite(_transformer(ps, rotation(0.0, 0.0, rot), origine))
    return (a[0], a[1], b[2]), b


def _distance_mur(nom, o, mur):
    """Distance (m) de l'origine d'un objet à la face intérieure du mur `mur`, le long de +y local (le dos de
    l'objet doit être tourné vers ce mur)."""
    (x, y, _), rot = _pose(nom, o)
    p = maison.piece(nom)
    attendu = {"ouest": 90.0, "nord": 0.0}[mur]
    if abs((rot - attendu + 180) % 360 - 180) > 1e-9:
        raise ValueError(f"{o['nom']} : contre le mur {mur} avec rotation {rot}° (attendu {attendu}°)")
    return x - p["x"][0] if mur == "ouest" else p["y"][1] - y


@_type("pochettes")
def _pochettes(nom, o, md):
    """A11 : pochettes posées de face sur le dessus d'un meuble, côte à côte (`ecart` entre voisines), chacune adossée
    au mur `contre` par son arête haute (à decalage_mur), inclinée en arrière de inclinaison_deg, l'arête basse
    arrière sur le meuble. Corps (tranches et dos, sans face avant) dans le nœud principal ; face avant (-y) du rang k
    (1 = à gauche vu de face) dans le nœud « image_k », quadrilatère UV 0-1. A04 à A10 : l'une derrière l'autre."""
    at = atlas(nom)
    S, e, n = md["taille"], md["epaisseur"], len(o["couleurs_faces"])
    d = _distance_mur(nom, o, o["contre"]) - style()["decalage_mur"]
    rt = rotation(-md["inclinaison_deg"], 0.0, 0.0)
    t = (0.0, d - S * math.sin(math.radians(md["inclinaison_deg"])), 0.0)
    tranche = _uv_pastille(at, (o["nom"], "tranche"))
    p, contacts = [], []
    for k in range(1, n + 1):
        x0 = (k - 1 - n / 2) * S + (k - (n + 1) / 2) * md["ecart"]
        q = _boite(f"pochette_{k}", (x0, -e, 0.0), (x0 + S, 0.0, S), "atlas",
                   uv={c: tranche for c in ("haut", "bas", "cote_1", "cote_2", "cote_3")})
        q["faces"] = [f for f in q["faces"] if f[0] != "cote_0"]        # face avant : le nœud « image_k »
        img = _quad(f"face_{k}", [(x0, -e, 0.0), (x0 + S, -e, 0.0), (x0 + S, -e, S), (x0, -e, S)], f"face_{k}",
                    [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
        img["noeud"] = f"image_{k}"
        _transformer([q, img], rt, t)
        p += [q, img]
        contacts.append((q["cle"], ("mur", o["contre"])))
    return {"parties": p, "appuis": [], "infos": {"contacts": contacts, "pochette": {"largeur_m": S, "hauteur_m": S, "ratio": "1:1"}}}


def est_image(n):
    """Nœud dont l'application remplace l'image : affiche (A04) ou face de pochette (A11)."""
    return n["cle"] is not None and n["cle"].startswith("image")


# ====================================================================== nœuds d'une pièce (pur)

def _pose(nom, o):
    """Origine (x, y, z) et rotation (°) du repère des nœuds d'un objet, selon son support."""
    sup = o["support"]
    if sup["type"] == "sol":
        return (o["position"][0], o["position"][1], maison.piece(nom)["sol_z"]), float(o.get("rotation_deg", 0.0))
    if sup["type"] == "mur":                 # A04 : position = [t le long du mur, z] ; dos tourné vers le mur
        p, dm = maison.piece(nom), style()["decalage_mur"]
        t, z = o["position"]
        if sup["mur"] == "ouest":
            return (p["x"][0] + dm, t, z), 90.0
        if sup["mur"] == "nord":
            return (t, p["y"][1] - dm, z), 0.0
        raise ValueError(f"{nom} : {o['nom']} : mur {sup['mur']} (nord ou ouest)")
    if sup["type"] == "tringle":             # A04 : rideaux : repère de leur tringle
        return _pose(nom, _objet(nom, sup["objet"]))
    if sup["type"] == "objet":               # A12 : posé sur un autre petit objet (étagère)
        return (o["position"][0], o["position"][1], _dessus(nom, _objet(nom, sup["objet"]))[0][2]), float(o.get("rotation_deg", 0.0))
    m = _meuble(nom, sup["meuble"])
    if sup["type"] == "meuble":
        return (o["position"][0], o["position"][1], m["emprise"][1][2]), float(o.get("rotation_deg", 0.0))
    if sup["type"] == "cases":
        return (m["position"][0], m["position"][1], maison.piece(nom)["sol_z"]), float(m["rotation_deg"])
    raise ValueError(f"{nom} : {o['nom']} : support {sup['type']} inconnu")


def noeuds(nom, etat=None):
    """Nœuds des petits objets d'une pièce : {nom court du nœud: {objet (entrée de maison.json), cle (None = nœud
    principal), origine, rotation_deg, parties (repère du nœud), monde (pièces dans le repère de la pièce),
    appuis, infos}}. A04 : `etat` (par exemple « ferme ») : les pièces qui ont cet état (`etats`, rideaux) sont
    prises dans cet état (contrôles) ; None = forme de base (ouverts), celle du maillage exporté."""
    res = {}
    for o in maison.petits_objets(nom):
        if o["type"] not in _TYPES:
            raise ValueError(f"{nom} : type de petit objet inconnu : {o['type']}")
        r = _TYPES[o["type"]](nom, o, style()["modeles"][o["type"]])
        if etat is not None:
            for q in r["parties"]:
                if etat in q.get("etats", {}):
                    q.update(q["etats"][etat])
        origine, rot = _pose(nom, o)
        rz = rotation(0.0, 0.0, rot)
        cles = {p["noeud"] for p in r["parties"]}
        for cle in sorted(cles, key=lambda c: (c is not None, c or "")):
            nn = o["nom"] if cle is None else o["noeuds"][cle]
            ps = [p for p in r["parties"] if p["noeud"] == cle]
            monde = _transformer([{"sommets": list(p["sommets"]), "sat": p["sat"], "cle": p["cle"], "mat": p["mat"],
                                   "faces": p["faces"], "convexes": p.get("convexes")} for p in ps], rz, origine)
            res[nn] = {"objet": o, "cle": cle, "origine": origine, "rotation_deg": rot, "parties": ps, "monde": monde,
                       "appuis": r["appuis"] if cle is None else [], "infos": r["infos"] if cle is None else {}}
    return res


def boite(pieces):
    """Boîte englobante (mini, maxi) de pièces (sommets)."""
    pts = [v for p in pieces for v in p["sommets"]]
    return (tuple(min(v[i] for v in pts) for i in range(3)), tuple(max(v[i] for v in pts) for i in range(3)))


def extras(nom, nn, n):
    """Extras glTF d'un nœud de petit objet (contrat v2, CONVENTIONS §5)."""
    o = n["objet"]
    a, b = boite(n["parties"])
    sup = o["support"]
    cible = sup.get("meuble") or sup.get("mur") or sup.get("objet")
    ex = {"petit_objet": True, "objet": o["nom"], "type": o["type"] if n["cle"] is None else f"{o['type']}_{n['cle']}",
          "dimensions": [round(b[i] - a[i], 4) for i in range(3)],
          "support": sup["type"] + (f":{cible}" if cible else "")}
    if o.get("zone_clic"):
        ex["zone_clic"] = o["zone_clic"]
    if n["cle"] == "dalle":
        e = _TYPES[o["type"]](nom, o, style()["modeles"][o["type"]])["infos"]["ecran"]
        ex.update({"ecran": True, "eteint": True, "largeur_m": e["largeur_m"], "hauteur_m": e["hauteur_m"],
                   "ratio": e["ratio"], "diagonale_pouces": e["diagonale_pouces"],
                   "normale_gltf": [round(v, 6) + 0.0 for v in maison.vers_gltf(*_normale_dalle(n))],
                   "uv": "TEXCOORD_0 : u de 0 à 1 de gauche à droite vu de face ; glTF : v = 0 en HAUT, 1 en bas"})
        if o.get("fond_u"):                  # A12 : écran allumé, image en texture d'émission
            ex.update({"eteint": False, "image": f"{nom}_{nn}", "image_px": list(style()["modeles"][o["type"]]["image_px"])})
    if n["cle"] == "couvercle":
        ex["vitre"] = True
    if o["type"] == "pochettes" and n["cle"] is None:
        ex["image_noeuds"] = [f"{nom}__{o['noeuds'][k]}" for k in sorted(o["noeuds"])]
    if o["type"] == "pochettes" and est_image(n):     # A11 : face de pochette, remplacée par l'application (P04b)
        e = _TYPES[o["type"]](nom, o, style()["modeles"][o["type"]])["infos"]["pochette"]
        ex.update({"pochette": True, "rang": int(n["cle"].split("_")[1]), "largeur_m": e["largeur_m"],
                   "hauteur_m": e["hauteur_m"], "ratio": e["ratio"],
                   "normale_gltf": [round(v, 6) + 0.0 for v in maison.vers_gltf(*_normale_dalle(n))],
                   "uv": "TEXCOORD_0 : u de 0 à 1 de gauche à droite vu de face ; glTF : v = 0 en HAUT, 1 en bas"})
    if n["cle"] == "image":                  # A04 : image d'affiche, remplacée par l'application (P04)
        e = _TYPES[o["type"]](nom, o, style()["modeles"][o["type"]])["infos"]["image"]
        ex.update({"affiche": True, "largeur_m": e["largeur_m"], "hauteur_m": e["hauteur_m"], "ratio": e["ratio"],
                   "image_px": e["image_px"], "image": f"{nom}_{o['nom']}",
                   "normale_gltf": [round(v, 6) + 0.0 for v in maison.vers_gltf(*_normale_dalle(n))],
                   "uv": "TEXCOORD_0 : u de 0 à 1 de gauche à droite vu de face ; glTF : v = 0 en HAUT, 1 en bas"})
    if n["cle"] == "image" and o["type"] == "diplome":      # A12
        ex.update({"diplome": True, "rang": o["rang"]})
    if o["type"] in ("affiche", "diplome") and n["cle"] is None:
        ex["image_noeud"] = f"{nom}__{o['noeuds']['image']}"
    if o["type"] == "rideaux":               # A04 : deux états dans un maillage (forme de base + morph target)
        md = style()["modeles"]["rideaux"]
        ex.update({"rideau": True, "etat_defaut": md["etats"]["defaut"], "morph": md["morph"],
                   "jour": md["etats"]["jour"], "nuit": md["etats"]["nuit"]})
    return ex


def _normale_dalle(n):
    s = n["monde"][0]["sommets"]
    return _unit(_cross(_sub(s[1], s[0]), _sub(s[3], s[0])))


# ====================================================================== contrôles (pur)

def _separation(a, b):
    """Séparation de deux convexes (axes séparateurs : normales des faces et produits des arêtes) : > 0 = écart
    minimal le long du meilleur axe, < 0 = enfoncement (volume commun)."""
    axes = list(a["normales"]) + list(b["normales"])
    for u in a["aretes"]:
        for v in b["aretes"]:
            c = _cross(u, v)
            if _dot(c, c) > 1e-12:
                axes.append(_unit(c))
    meilleur = -math.inf
    for ax in axes:
        pa = [_dot(ax, v) for v in a["sommets"]]
        pb = [_dot(ax, v) for v in b["sommets"]]
        sep = max(min(pb) - max(pa), min(pa) - max(pb))
        meilleur = max(meilleur, sep)
    return meilleur


def _sat_boite(bx):
    (x0, y0, z0), (x1, y1, z1) = bx
    sommets = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    axes = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
    return {"sommets": sommets, "normales": axes, "aretes": axes}


def _boite_sat(s):
    return (tuple(min(v[i] for v in s["sommets"]) for i in range(3)), tuple(max(v[i] for v in s["sommets"]) for i in range(3)))


def _se_touchent(ba, bb, marge=1e-4):
    return all(ba[0][i] <= bb[1][i] + marge and bb[0][i] <= ba[1][i] + marge for i in range(3))


def structure(nom):
    """Boîtes de la structure d'une pièce construite (dalle, murs, chapeaux, LED, plinthes, menuiseries)."""
    st = dict(maison.elements(nom))
    for pl in maison.plinthes(nom):
        st[f"plinthe_{pl['mur']}"] = pl["boite"]
    for f in maison.menuiseries(nom):
        for cle, bx in f["boites"]:
            st[f"{f['nom']}_{cle}"] = bx
    return st


def emprises_sol(nom, ns=None):
    """Emprise au sol (rectangle englobant) des objets posés au sol : {objet: ((x0, y0, 0), (x1, y1, h))}."""
    ns = ns or noeuds(nom)
    res = {}
    for nn, n in ns.items():
        if n["objet"]["support"]["type"] != "sol":
            continue
        a, b = boite(n["monde"])
        o = n["objet"]["nom"]
        if o in res:
            a = tuple(min(a[i], res[o][0][i]) for i in range(3))
            b = tuple(max(b[i], res[o][1][i]) for i in range(3))
        res[o] = (a, b)
    return res


def zones(nom, ns=None):
    """Zones de clic de la pièce (A03) : par cible, boîte englobant les meubles qui la déclarent (`zone_clic`) et
    les petits objets qui la déclarent, agrandie de `marge_zone_clic` (côtés et dessus ; dessous : au sol ou
    sous l'objet le plus bas). {cible: {"boite", "meuble" (ou None), "objets": [nœuds]}}."""
    ns = ns or noeuds(nom)
    marge = maison.style_meubles()["marge_zone_clic"]
    res = {}
    for m in maison.meubles(nom):
        if m.get("zone_clic"):
            z = res.setdefault(m["zone_clic"], {"boites": [], "meuble": m["nom"], "objets": []})
            z["boites"].append(m["emprise"])
    for nn, n in ns.items():
        c = n["objet"].get("zone_clic")
        if c:
            z = res.setdefault(c, {"boites": [], "meuble": None, "objets": []})
            z["boites"].append(boite(n["monde"]))
            z["objets"].append(nn)
    for c, z in res.items():
        a = tuple(min(bx[0][i] for bx in z["boites"]) for i in range(3))
        b = tuple(max(bx[1][i] for bx in z["boites"]) for i in range(3))
        z["boite"] = ((a[0] - marge, a[1] - marge, max(maison.piece(nom)["sol_z"], a[2] - marge)),
                      (b[0] + marge, b[1] + marge, b[2] + marge))
    return res


def _prepare(s):
    """Convexe prêt pour le lancer de rayons : boîte englobante et demi-espaces (normale, borne) des deux côtés."""
    plans = []
    for n in s["normales"]:
        proj = [_dot(n, v) for v in s["sommets"]]
        plans.append((n, max(proj)))
        plans.append((_mul(n, -1.0), -min(proj)))
    return {"boite": _boite_sat(s), "plans": plans}


def _rayon_boite(p, d, bx):
    t0, t1 = 1e-6, math.inf
    for i in range(3):
        if abs(d[i]) < 1e-12:
            if p[i] < bx[0][i] or p[i] > bx[1][i]:
                return None
            continue
        ta, tb = (bx[0][i] - p[i]) / d[i], (bx[1][i] - p[i]) / d[i]
        t0, t1 = max(t0, min(ta, tb)), min(t1, max(ta, tb))
        if t0 > t1:
            return None
    return t0


def _rayon_convexe(p, d, c):
    """Entrée t > 0 d'un rayon p + t·d dans un convexe préparé (`_prepare`), ou None."""
    if _rayon_boite(p, d, c["boite"]) is None:
        return None
    t0, t1 = 1e-6, math.inf
    for n, h in c["plans"]:
        num, den = h - _dot(n, p), _dot(n, d)
        if abs(den) < 1e-12:
            if num < 0:
                return None
            continue
        t = num / den
        if den > 0:
            t1 = min(t1, t)
        else:
            t0 = max(t0, t)
        if t0 > t1:
            return None
    return t0


def _echantillons(parties, d, pas, cos_min):
    """Points tirés tous les `pas` m sur les faces tournées vers la direction d (cosinus > cos_min). A04 : rangées
    parallèles au plus long côté de chaque triangle, espacées de `pas` sur sa hauteur, un point tous les `pas` le
    long de chaque rangée : ≈ aire / pas² points (A03 : grille de m × m d'après le plus long côté, 2,45² / pas²
    points pour une bande de pli de rideau de 2,45 m × 1 cm)."""
    pts = []
    for p in parties:
        for cle, f in p["faces"]:
            v = [p["sommets"][i] for i in f]
            n = _cross(_sub(v[1], v[0]), _sub(v[-1], v[0]))
            if _dot(n, n) < 1e-14:
                continue
            if _dot(_unit(n), d) <= cos_min:
                continue
            for k in range(1, len(v) - 1):                 # éventail de triangles
                tri = (v[0], v[k], v[k + 1])
                i0 = max(range(3), key=lambda i: math.dist(tri[i], tri[(i + 1) % 3]))
                a, b, c = tri[i0], tri[(i0 + 1) % 3], tri[(i0 + 2) % 3]      # a-b = plus long côté, c opposé
                lab = math.dist(a, b)
                if lab < 1e-12:
                    continue
                h = math.sqrt(_dot(_cross(_sub(b, a), _sub(c, a)), _cross(_sub(b, a), _sub(c, a)))) / lab
                mh = max(1, math.ceil(h / pas))
                for j in range(mh):
                    w = (j + 0.5) / mh
                    pa, pb = _add(a, _mul(_sub(c, a), w)), _add(b, _mul(_sub(c, b), w))
                    m = max(1, math.ceil((1 - w) * lab / pas))
                    for i in range(m):
                        pts.append(_add(pa, _mul(_sub(pb, pa), (i + 0.5) / m)))
    return pts


def _obstacles_vue(nom, ns):
    obstacles = [(nm, _prepare(_sat_boite(q["monde"]))) for nm, (_, ps) in meubles.parties_monde(nom).items() for q in ps]
    for nn, n in ns.items():
        if n["cle"] in ("couvercle", "dalle"):
            continue
        obstacles += [(nn, _prepare(c)) for p in n["monde"] for c in _convexes(p)]
    return obstacles


def points_visibles(nom, nn, cles=None, ns=None, pas=None):
    """Points visibles depuis la caméra des faces tournées vers elle des pièces `cles` (toutes si None) d'un nœud
    (mesure des teintes dans les aperçus). Les autres pièces du même nœud masquent aussi (la plaque et les micros
    posés sur le corps de la guitare). `pas` : pas d'échantillonnage (A04 : mesures dans les aperçus à
    controle.pas_mesure, plusieurs points par pixel ; défaut controle.pas_visibilite)."""
    ns = ns or noeuds(nom)
    sc = style()["controle"]
    c = maison.camera_piece(nom)
    d, _ = maison.vers_camera(c["azimut_deg"], c["elevation_deg"])
    mesurees = [q for q in ns[nn]["monde"] if cles is None or q["cle"] in cles]
    obstacles = [(on, c_) for on, c_ in _obstacles_vue(nom, ns) if on != nn]
    obstacles += [(nn, _prepare(c)) for q in ns[nn]["monde"] if not any(q is m for m in mesurees) for c in _convexes(q)]
    pts = _echantillons(mesurees, d, pas or sc["pas_visibilite"], sc["face_camera_min"])
    return [p for p in pts if not any(_rayon_convexe(_add(p, _mul(d, 1e-4)), d, c_) is not None
                                      for _, c_ in obstacles)]


def visibilite(nom, ns=None, sans=()):
    """Part visible (information) de chaque nœud depuis la caméra de la pièce : points des faces tournées vers la
    caméra, rayon orthographique vers elle arrêté par un pavé de meuble ou une pièce opaque d'un autre nœud
    (couvercle fumé et dalle exclus des obstacles). {nœud: (visibles, total, {obstacle: nombre})}. `sans` : nœuds
    non mesurés (A04 : rideaux, grande surface d'information seulement ; ils restent des obstacles)."""
    ns = ns or noeuds(nom)
    sc = style()["controle"]
    c = maison.camera_piece(nom)
    d, _ = maison.vers_camera(c["azimut_deg"], c["elevation_deg"])
    obstacles = _obstacles_vue(nom, ns)
    res = {}
    for nn, n in ns.items():
        if n["cle"] == "couvercle" or nn in sans:
            continue
        pts = _echantillons(n["monde"], d, sc["pas_visibilite"], sc["face_camera_min"])
        vus, caches = 0, {}
        for p in pts:
            q = _add(p, _mul(d, 1e-4))
            touches = [(t, on) for on, c in obstacles if on != nn for t in [_rayon_convexe(q, d, c)] if t is not None]
            qui = min(touches)[1] if touches else None          # premier obstacle rencontré vers la caméra
            if qui is None:
                vus += 1
            else:
                caches[qui] = caches.get(qui, 0) + 1
        res[nn] = (vus, len(pts), caches)
    return res


def _dist_point_rect(p, r):
    dx = max(r[0][0] - p[0], 0.0, p[0] - r[1][0])
    dy = max(r[0][1] - p[1], 0.0, p[1] - r[1][1])
    return math.hypot(dx, dy)


def _dist_mur(nom, mur, v):
    """Distance d'un point à la face intérieure d'un mur de fond (positive dans la pièce)."""
    p = maison.piece(nom)
    if mur == "ouest":
        return v[0] - p["x"][0]
    if mur == "nord":
        return p["y"][1] - v[1]
    raise ValueError(f"mur {mur}")


def _dist_boites(a, b):
    return math.sqrt(sum(max(0.0, a[0][i] - b[1][i], b[0][i] - a[1][i]) ** 2 for i in range(3)))


def _sep_min(qs_a, qs_b):
    """Plus petite séparation (séparation d'axes) entre deux listes de pièces (leurs convexes), boîtes voisines."""
    pire = math.inf
    for qa in qs_a:
        for ca in _convexes(qa):
            ba = _boite_sat(ca)
            for qb in qs_b:
                for cb in _convexes(qb):
                    if _se_touchent(ba, _boite_sat(cb), marge=0.01):
                        pire = min(pire, _separation(ca, cb))
    return pire


def _pose_mur(nom, o, groupe, ns, tol):
    """A04 : pose des objets accrochés : support « mur » (dos à decalage_mur de la face intérieure du mur, dans le
    mur ; tringle : axe au-dessus de la fenêtre, décollement, centrage) et « tringle » (rideaux : dos des plis
    devant la barre, haut = haut de la barre, bas à bas_sol du sol, dans chaque état)."""
    p = maison.piece(nom)
    lignes, ok = [], True
    a, b = boite(groupe)
    sup = o["support"]
    hm = maison.style()["mur"]["hauteur"]
    if sup["type"] == "mur":
        mur = sup["mur"]
        d = min(_dist_mur(nom, mur, v) for v in [v for q in groupe for v in q["sommets"]])
        t0, t1 = (a[1], b[1]) if mur == "ouest" else (a[0], b[0])
        lim = p["y"] if mur == "ouest" else p["x"]
        dedans = lim[0] - EPS <= t0 and t1 <= lim[1] + EPS and p["sol_z"] - EPS <= a[2] and b[2] <= p["sol_z"] + hm
        bon = -EPS <= d <= tol + EPS and dedans
        lignes.append(f"boîte X {a[0]:+.3f} … {b[0]:+.3f}, Y {a[1]:+.3f} … {b[1]:+.3f}, Z {a[2]:.4f} … {b[2]:.3f} · dos à "
                      f"{d * 1000:+.3f} mm de la face intérieure du mur {mur} (0 à {tol * 1000:g} mm) · dans le mur {mur} : "
                      f"{'OK' if dedans else 'NON'} -> {'OK' if bon else 'ERREUR'}")
        ok &= bon
        if o["type"] == "tringle":
            md = style()["modeles"]["tringle"]
            f = _fenetre(nom, o)
            barre = next(q for q in groupe if q["cle"] == "barre")
            ba, bb = boite([barre])
            axe = tuple((ba[i] + bb[i]) / 2 for i in range(3))
            haut_f = p["sol_z"] + f["allege"] + f["hauteur"]
            e1 = axe[2] - haut_f - md["au_dessus_fenetre"]
            dec = _dist_mur(nom, mur, axe)
            e2 = dec - md["decollement"]
            e3 = (axe[1] if mur == "ouest" else axe[0]) - f["centre"]
            bon = max(abs(e1), abs(e2), abs(e3)) <= tol
            lignes.append(f"axe à z {axe[2]:.4f} m, {axe[2] - haut_f:.4f} m au-dessus du haut de la fenêtre ({haut_f:.2f} m ; "
                          f"attendu {md['au_dessus_fenetre']:g}) · à {dec:.4f} m du mur (attendu {md['decollement']:g}) · "
                          f"centre à {e3 * 1000:+.3f} mm du centre de la fenêtre · longueur {bb[1] - ba[1] if mur == 'ouest' else bb[0] - ba[0]:.3f} m "
                          f"-> {'OK' if bon else 'ERREUR'}")
            ok &= bon
        return lignes, ok
    # rideaux pendus à la tringle : dans chaque état
    md = style()["modeles"][o["type"]]
    tr = sup["objet"]
    for etat in [None] + [md["morph"]]:
        nsx = ns if etat is None else noeuds(nom, etat)
        rid = [q for k, v in nsx.items() if v["objet"]["nom"] == o["nom"] for q in v["monde"]]
        barre = [q for k, v in nsx.items() if v["objet"]["nom"] == tr for q in v["monde"] if q["cle"] == "barre"]
        ra, rb = boite(rid)
        _, bb = boite(barre)
        sep = _sep_min(rid, barre)
        e_haut = rb[2] - bb[2]
        e_bas = ra[2] - (p["sol_z"] + md["bas_sol"])
        bon = -PENETRATION_MAX <= sep <= tol + EPS and abs(e_haut) <= tol and abs(e_bas) <= tol
        nom_etat = md["etats"]["defaut"] if etat is None else etat
        lignes.append(f"{nom_etat} : boîte X {ra[0]:+.3f} … {rb[0]:+.3f}, Y {ra[1]:+.3f} … {rb[1]:+.3f}, Z {ra[2]:.4f} … "
                      f"{rb[2]:.4f} · dos des plis à {sep * 1000:+.3f} mm de la barre (0 à {tol * 1000:g} mm) · haut à "
                      f"{e_haut * 1000:+.3f} mm du haut de la barre · bas à {(ra[2] - p['sol_z']) * 1000:.1f} mm du sol "
                      f"(attendu {md['bas_sol'] * 1000:g} ± {tol * 1000:g}) -> {'OK' if bon else 'ERREUR'}")
        ok &= bon
    return lignes, ok


def _volumes(nom, ns, etat):
    """Aucun volume commun (séparation d'axes sur les convexes) entre pièces de nœuds différents, avec les pavés
    des meubles et les boîtes de la structure ; `etat` : état des pièces à deux états (None = forme de base)."""
    st = structure(nom)
    autres = [(f"meuble {nm}", _sat_boite(q["monde"])) for nm, (_, ps) in meubles.parties_monde(nom).items() for q in ps]
    autres += [(f"structure {k}", _sat_boite(bx)) for k, bx in st.items()]
    pieces_ = [(nn, n["objet"]["nom"], q, c) for nn, n in ns.items() for q in n["monde"] for c in _convexes(q)]
    pire, paires, contacts = (math.inf, None), 0, set()
    for i, (na, oa, qa, ca) in enumerate(pieces_):
        ba = _boite_sat(ca)
        cand = [(f"{nb} {qb['cle']}", cb) for nb, ob, qb, cb in pieces_[i + 1:] if nb != na and
                not (oa == ob and qa["mat"] == "couvercle" or oa == ob and qb["mat"] == "couvercle")] + autres
        for qui, s_ in cand:
            if not _se_touchent(ba, _boite_sat(s_)):
                continue
            paires += 1
            sep = _separation(ca, s_)
            if sep < pire[0]:
                pire = (sep, f"{na} {qa['cle']} / {qui}")
            if sep <= 1e-6:
                contacts.add(f"{na} / {qui if qui.startswith(('meuble', 'structure')) else qui.split(' ')[0]}")
    bon = pire[0] >= -PENETRATION_MAX
    quand = "" if etat is None else f" (état « {etat} » des pièces à deux états)"
    if etat is None and any(q.get("etats") for n in ns.values() for q in n["parties"]):
        quand = " (forme de base)"
    return [f"aucun volume commun{quand} : {len(pieces_)} convexes d'objets, {len(autres)} pavés de meubles et boîtes de "
            f"structure, {paires} paires voisines testées (séparation d'axes) ; plus petite séparation "
            f"{pire[0] * 1000:+.3f} mm ({pire[1]}) -> {'OK' if bon else 'ERREUR'} (enfoncement toléré "
            f"{PENETRATION_MAX * 1000:g} mm) ; contacts francs : {sorted(contacts)}"], bon


def _rideaux_controles(nom, ns, etats):
    """A04 : rideaux, dans chaque état : les deux pans sans volume commun (recouvrement fermé : le pan nord devant),
    jeu avec les meubles ≥ jeu_meubles_min (ouverts et fermés), part de la vitre couverte (projection sur le mur)."""
    lignes, ok = [], True
    ms = meubles.parties_monde(nom)
    for nn, n in ns.items():
        o = n["objet"]
        if o["type"] != "rideaux" or n["cle"] is not None:
            continue
        md = style()["modeles"]["rideaux"]
        mur = _objet(nom, o["support"]["objet"])["support"]["mur"]
        f = next(x for x in maison.menuiseries(nom) if x["nom"] == o["fenetre"])
        for etat in [None] + etats:
            nsx = ns if etat is None else noeuds(nom, etat)
            pans = nsx[nn]["monde"]
            nom_etat = md["etats"]["defaut"] if etat is None else etat
            # pans entre eux
            sep = _sep_min([pans[0]], [pans[1]])
            if sep == math.inf:                  # aucune paire à moins de 10 mm : écart des boîtes
                sep = _dist_boites(boite([pans[0]]), boite([pans[1]]))
            bon = sep >= -PENETRATION_MAX
            lignes.append(f"{nn} {nom_etat} : {pans[0]['cle']} / {pans[1]['cle']} : plus petite séparation "
                          f"{sep * 1000:+.3f} mm -> {'OK' if bon else 'ERREUR'}")
            ok &= bon
            # jeu avec les meubles
            jeux_ = {}
            for nm, (_, ps) in ms.items():
                jeux_[nm] = min(_dist_boites(_boite_sat(c), q["monde"]) for pa in pans for c in _convexes(pa) for q in ps)
            proches = sorted(jeux_.items(), key=lambda t: t[1])[:3]
            bon = proches[0][1] >= md["jeu_meubles_min"] - EPS
            lignes.append(f"{nn} {nom_etat} : jeu avec les meubles " + ", ".join(f"{k} {v * 1000:.1f} mm" for k, v in proches)
                          + f" (au moins {md['jeu_meubles_min'] * 1000:g} mm) -> {'OK' if bon else 'ERREUR'}")
            ok &= bon
            # couverture de la vitre (projection sur le plan du mur : t le long du mur, z)
            it = 1 if mur == "ouest" else 0
            spans = sorted((min(v[it] for v in q["sommets"]), max(v[it] for v in q["sommets"]),
                            min(v[2] for v in q["sommets"]), max(v[2] for v in q["sommets"])) for q in pans)
            couvert = total = 0.0
            for vt in f["vitres"]:
                t0, t1 = min(v[it] for v in vt), max(v[it] for v in vt)
                z0, z1 = min(v[2] for v in vt), max(v[2] for v in vt)
                total += (t1 - t0) * (z1 - z0)
                inter = []
                for a0, a1, c0, c1 in spans:
                    lo, hi = max(t0, a0), min(t1, a1)
                    if hi > lo and c0 <= z0 + EPS and c1 >= z1 - EPS:
                        inter.append((lo, hi))
                inter.sort()
                long_ = 0.0
                cur = None
                for lo, hi in inter:
                    if cur is None or lo > cur[1]:
                        if cur:
                            long_ += cur[1] - cur[0]
                        cur = [lo, hi]
                    else:
                        cur[1] = max(cur[1], hi)
                if cur:
                    long_ += cur[1] - cur[0]
                couvert += long_ * (z1 - z0)
            part = couvert / total
            ferme = etat is not None
            bon = part >= 1 - 1e-9 if ferme else True
            lignes.append(f"{nn} {nom_etat} : vitre de {f['nom']} couverte à {100 * part:.1f} % ({couvert:.3f} / "
                          f"{total:.3f} m², projection sur le mur {mur})"
                          + (" (100 % attendu)" if ferme else " (information : part de la vitre masquée rideaux ouverts)")
                          + f" -> {'OK' if bon else 'ERREUR'}")
            ok &= bon
    return lignes, ok


def _pochettes_controles(nom, ns):
    """A11 : pochettes posées de face : écart entre voisines (= `ecart`), rangs de gauche à droite à l'écran, aucune
    devant une autre et aucune devant la platine depuis la caméra (bloquants) ; part de chaque face cachée par un objet
    opaque et part vue à travers le couvercle fumé (information). Une seule direction à contrôler : la caméra est
    orthographique, d'azimut et d'élévation fixes ; la vue d'ensemble et les vues de zone ne changent que le point
    visé et l'échelle (CONVENTIONS §12)."""
    objets = [n["objet"] for n in ns.values() if n["objet"]["type"] == "pochettes" and n["cle"] is None]
    lignes, ok = [], True
    c = maison.camera_piece(nom)
    d, _ = maison.vers_camera(c["azimut_deg"], c["elevation_deg"])
    droite, _ = maison.axes_camera(c["azimut_deg"], c["elevation_deg"])
    sc = style()["controle"]

    def arrete(p, convexes):
        return any(_rayon_convexe(_add(p, _mul(d, 1e-4)), d, x) is not None for x in convexes)
    for o in objets:
        md = style()["modeles"][o["type"]]
        corps = {q["cle"]: q for q in ns[o["nom"]]["monde"]}
        faces = {k: ns[o["noeuds"][f"image_{k}"]] for k in range(1, len(o["couleurs_faces"]) + 1)}
        for k in list(faces)[1:]:
            e = _separation(corps[f"pochette_{k - 1}"]["sat"], corps[f"pochette_{k}"]["sat"])
            bon = abs(e - md["ecart"]) <= PENETRATION_MAX
            lignes.append(f"{o['nom']} : {k - 1} et {k} côte à côte, écart {e * 1000:.3f} mm (attendu {md['ecart'] * 1000:g}) -> "
                          f"{'OK' if bon else 'ERREUR'}")
            ok &= bon
        milieux = [sum(_dot(v, droite) for v in n["monde"][0]["sommets"]) / 4 for n in faces.values()]
        bon = milieux == sorted(milieux)
        lignes.append(f"{o['nom']} : rangs {list(faces)} de gauche à droite à l'écran -> {'OK' if bon else 'ERREUR'}")
        ok &= bon
        volumes = {k: [_prepare(corps[f"pochette_{k}"]["sat"]), _prepare(n["monde"][0]["sat"])] for k, n in faces.items()}
        opaques = [(on, x) for on, x in _obstacles_vue(nom, ns) if on not in {o["nom"], *o["noeuds"].values()}]
        fumes = [_prepare(x) for n in ns.values() if n["cle"] == "couvercle" for q in n["monde"] for x in _convexes(q)]
        for k, n in faces.items():
            pts = _echantillons(n["monde"], d, sc["pas_mesure"], sc["face_camera_min"])
            devant = sum(arrete(p, [x for j, v in volumes.items() if j != k for x in v]) for p in pts)
            qui = {}
            libres = []
            for p in pts:
                on = next((on for on, x in opaques if arrete(p, [x])), None)
                if on is None:
                    libres.append(p)
                else:
                    qui[on] = qui.get(on, 0) + 1
            fume = sum(arrete(p, fumes) for p in libres)
            bon = len(pts) > 0 and devant == 0
            lignes.append(f"{o['noeuds'][f'image_{k}']} : cachée par une autre pochette {devant} / {len(pts)} points -> "
                          f"{'OK' if bon else 'ERREUR'} · visible {100 * len(libres) / max(1, len(pts)):.1f} %, dont "
                          f"{100 * fume / max(1, len(pts)):.1f} % à travers un couvercle fumé · cachée par "
                          + (", ".join(f"{a} {100 * b / len(pts):.1f} %" for a, b in sorted(qui.items())) or "rien"))
            ok &= bon
        for nn, n in ns.items():
            if n["objet"]["type"] != "platine":
                continue
            pts = _echantillons(n["monde"], d, sc["pas_mesure"], sc["face_camera_min"])
            caches = sum(arrete(p, [x for v in volumes.values() for x in v]) for p in pts)
            bon = len(pts) > 0 and caches == 0
            lignes.append(f"{nn} : masquée par {o['nom']} {caches} / {len(pts)} points -> {'OK' if bon else 'ERREUR'}")
            ok &= bon
    return lignes, ok


def masquage(nom, ns=None):
    """A04 : part de chaque gros meuble et de chaque objet cliquable que la déco posée au sol (plante) masque depuis
    la caméra : points de leurs faces tournées vers la caméra visibles sans la déco et cachés par elle, sur les
    points visibles sans elle. Seuil : `controle.masquage_max`. Renvoie (lignes, ok)."""
    ns = ns or noeuds(nom)
    sc = style()["controle"]
    deco = [nn for nn, n in ns.items() if n["objet"]["type"].startswith("plante") and n["objet"]["support"]["type"] == "sol"]
    if not deco:
        return [], True
    c = maison.camera_piece(nom)
    d, _ = maison.vers_camera(c["azimut_deg"], c["elevation_deg"])
    obstacles = _obstacles_vue(nom, ns)
    plante = [(on, c_) for on, c_ in obstacles if on in deco]
    autres = [(on, c_) for on, c_ in obstacles if on not in deco]
    cibles = {nm: [_boite(f"{nm}_{i}", q["monde"][0], q["monde"][1], "x") for i, q in enumerate(ps)]
              for nm, (_, ps) in meubles.parties_monde(nom).items()}
    cibles.update({nn: n["monde"] for nn, n in ns.items() if n["objet"].get("zone_clic") and n["cle"] != "couvercle"})
    lignes, ok, pire = [], True, (0.0, None)
    for nm, parties in cibles.items():
        pts = _echantillons(parties, d, sc["pas_visibilite"], sc["face_camera_min"])
        touches = [q for q in pts if any(_rayon_convexe(_add(q, _mul(d, 1e-4)), d, c_) is not None for _, c_ in plante)]
        if not touches:
            continue
        libres = [q for q in pts if not any(_rayon_convexe(_add(q, _mul(d, 1e-4)), d, c_) is not None
                                            for on, c_ in autres if on != nm)]
        caches = [q for q in touches if q in libres]
        part = len(caches) / max(1, len(libres))
        pire = max(pire, (part, nm))
        lignes.append(f"masquage par {', '.join(deco)} : {nm} {100 * part:.1f} % ({len(caches)} / {len(libres)} points "
                      f"visibles sans elle)")
    bon = pire[0] <= sc["masquage_max"]
    lignes.append(f"masquage par {', '.join(deco)} depuis la caméra : au plus {100 * pire[0]:.1f} % "
                  f"({pire[1] or 'aucun point masqué'}) sur {len(cibles)} gros meubles et objets cliquables (au plus "
                  f"{100 * sc['masquage_max']:g} %) -> {'OK' if bon else 'ERREUR'}")
    return lignes, bon


def controler(nom):
    """Contrôles chiffrés des petits objets d'une pièce ; renvoie (lignes, tout_ok)."""
    sp, sm = style(), maison.style_meubles()
    tol = sp["tolerance_pose"]
    p = maison.piece(nom)
    lignes, ok = [], True
    ns = noeuds(nom)
    ms = {m["nom"]: m for m in maison.meubles(nom)}
    # 1. pose sur le support (± tolerance_pose) et dans le support (dessus du meuble, case, pièce, place)
    for nn, n in ns.items():
        o = n["objet"]
        if n["cle"] is not None and o["support"]["type"] != "cases":
            continue                           # nœuds à part : posés avec le nœud principal (contrôle de l'objet)
        groupe = [q for k, v in ns.items() if v["objet"] is o for q in v["monde"]]
        a, b = boite(groupe)
        sup = o["support"]
        if sup["type"] == "sol":
            bas = p["sol_z"]
            dedans = p["x"][0] - EPS <= a[0] and b[0] <= p["x"][1] + EPS and p["y"][0] - EPS <= a[1] and b[1] <= p["y"][1] + EPS
            ou = "dans la pièce"
            g = maison.place_guitare(nom) if o["type"] == "guitare" else None
            if g is not None:
                dans_place = g[0][0] - EPS <= a[0] and b[0] <= g[1][0] + EPS and g[0][1] - EPS <= a[1] and b[1] <= g[1][1] + EPS
                ou += f" et dans place_guitare X {g[0][0]:+.3f} … {g[1][0]:+.3f}, Y {g[0][1]:+.3f} … {g[1][1]:+.3f}"
                dedans &= dans_place
        elif sup["type"] == "meuble":
            m = ms[sup["meuble"]]
            bas = m["emprise"][1][2]
            e = m["emprise"]
            if o.get("contre"):                # A04 : adossé au mur : seule la base (arêtes posées) est sur le meuble
                pts = [v for q in groupe for v in q["sommets"] if v[2] <= a[2] + tol]
                ba, bb = boite([{"sommets": pts}])
            else:
                ba, bb = a, b
            dedans = e[0][0] - EPS <= ba[0] and bb[0] <= e[1][0] + EPS and e[0][1] - EPS <= ba[1] and bb[1] <= e[1][1] + EPS
            ou = (f"{'base ' if o.get('contre') else ''}sur le dessus de {m['nom']} (X {e[0][0]:+.3f} … {e[1][0]:+.3f}, "
                  f"Y {e[0][1]:+.3f} … {e[1][1]:+.3f})")
        elif sup["type"] == "objet":           # A12 : sur une étagère
            e = _dessus(nom, _objet(nom, sup["objet"]))
            bas = e[0][2]
            base = [v for q in groupe for v in q["sommets"] if v[2] <= a[2] + tol]
            dedans = all(e[0][i] - EPS <= v[i] <= e[1][i] + EPS for v in base for i in (0, 1))
            ou = f"base sur le dessus de {sup['objet']}"
        elif sup["type"] in ("mur", "tringle"):
            ls, bon_ = _pose_mur(nom, o, groupe, ns, tol)
            noms = [k for k, v in ns.items() if v["objet"] is o]
            for ligne in ls:
                lignes.append(f"{' + '.join(noms)} ({o['type']}) : {ligne}")
            ok &= bon_
            continue
        else:
            m = ms[sup["meuble"]]
            cs = meubles.cases(m)
            rz = rotation(0.0, 0.0, m["rotation_deg"])
            org = (m["position"][0], m["position"][1], p["sol_z"])
            ecarts, hors = [], []
            for q in n["monde"]:
                qa, qb = boite([q])
                trouve = None
                for k, (ca, cb) in cs.items():
                    wa, wb = boite(_transformer([{"sommets": [(x, y, z) for x in (ca[0], cb[0]) for y in (ca[1], cb[1])
                                                               for z in (ca[2], cb[2])], "sat": _sat_boite((ca, cb))}], rz, org))
                    if all(wa[i] - EPS <= qa[i] and qb[i] <= wb[i] + EPS for i in range(3)):
                        trouve = (k, wa)
                if trouve is None:
                    hors.append(q["cle"])
                    continue
                ecarts.append(abs(qa[2] - trouve[1][2]))
                if not q["cle"].endswith("_case_" + ("_".join(map(str, trouve[0])) if isinstance(trouve[0], tuple) else str(trouve[0]))):
                    hors.append(f"{q['cle']} (dans la case {trouve[0]})")
            bon = not hors and max(ecarts) <= tol
            cases_ = [c["case"] for c in o["cases"]]
            lignes.append(f"{nn} ({o['type']}) : {len(n['monde'])} pavés dans les cases {cases_} de {m['nom']} · "
                          f"posés sur le fond de leur case à {max(ecarts) * 1000:.3f} mm au plus (± {tol * 1000:g} mm) · "
                          f"hors de leur case : {hors or 'aucun'} -> {'OK' if bon else 'ERREUR'}")
            ok &= bon
            if o["type"] == "vinyles":         # A10 : par case, place libre et retrait sur la façade du meuble
                md = sp["modeles"]["vinyles"]
                for case, (ca, cb), elems in _rangement(nom, o):
                    bords = [ca[0]] + [x for e in elems for x in (e[1], e[2])] + [cb[0]]
                    vides = [bords[i + 1] - bords[i] for i in range(0, len(bords), 2)]
                    k = vides.index(max(vides))
                    ou = "à gauche" if k == 0 else "à droite" if k == len(elems) else f"entre les blocs {k - 1} et {k}"
                    avant = md["retrait"] + min(e[3] for e in elems)
                    fond = cb[1] - ca[1] - md["retrait"] - md["pochette"] - max(e[3] for e in elems)
                    bon = min(vides) >= 0 and avant >= 0 and fond >= 0
                    lignes.append(f"{nn} case {case} : {len(elems)} blocs, {sum(e[5]['pochettes'] for e in elems)} pochettes · plus "
                                  f"grand vide {vides[k] * 100:.1f} cm {ou}, sur {(cb[0] - ca[0]) * 100:.1f} · façade à {avant * 1000:.0f} mm "
                                  f"au moins, fond à {fond * 1000:.0f} mm au moins -> {'OK' if bon else 'ERREUR'}")
                    ok &= bon
            continue
        ecart = a[2] - bas
        bon = abs(ecart) <= tol and dedans
        noms = [k for k, v in ns.items() if v["objet"] is o]
        lignes.append(f"{' + '.join(noms)} ({o['type']}) : boîte X {a[0]:+.3f} … {b[0]:+.3f}, Y {a[1]:+.3f} … {b[1]:+.3f}, "
                      f"Z {a[2]:.4f} … {b[2]:.3f} · rotation {n['rotation_deg']:g}° · posé à {ecart * 1000:+.3f} mm de "
                      f"son support (z {bas:.3f}, ± {tol * 1000:g} mm) · {ou} : {'OK' if dedans else 'NON'} -> "
                      f"{'OK' if bon else 'ERREUR'}")
        ok &= bon
    # 1b. appuis internes (guitare sur le berceau de son support)
    for nn, n in ns.items():
        for ap in n["appuis"]:
            o = n["objet"]
            porteur = ns[o["noeuds"][ap["sur"][0]]]
            piece_ = next(q for q in porteur["monde"] if q["cle"] == ap["sur"][1])
            pa, pb = boite([piece_])
            bas = min((v for q in n["monde"] for v in q["sommets"]), key=lambda v: v[2])
            sous = pa[0] - EPS <= bas[0] <= pb[0] + EPS and pa[1] - EPS <= bas[1] <= pb[1] + EPS
            bon = abs(bas[2] - pb[2]) <= tol and sous
            lignes.append(f"{nn} sur {o['noeuds'][ap['sur'][0]]} ({ap['sur'][1]}) : point le plus bas ({bas[0]:+.3f} ; "
                          f"{bas[1]:+.3f} ; {bas[2]:.4f}) à {(bas[2] - pb[2]) * 1000:+.3f} mm du dessus du {ap['sur'][1]} "
                          f"(± {tol * 1000:g} mm), au-dessus de lui : {'oui' if sous else 'NON'} -> {'OK' if bon else 'ERREUR'}")
            ok &= bon
    # 1c. A04 : contacts déclarés (pochettes : contre le mur ; A11 : toutes)
    for nn, n in ns.items():
        for cle, cible in n["infos"].get("contacts", []):
            q = next(x for x in n["monde"] if x["cle"] == cle)
            if cible[0] == "mur":
                d = min(_dist_mur(nom, cible[1], v) for v in q["sommets"])
                quoi = f"la face intérieure du mur {cible[1]}"
            else:
                d = _separation(q["sat"], next(x for x in n["monde"] if x["cle"] == cible[1])["sat"])
                quoi = cible[1]
            bon = -PENETRATION_MAX <= d <= tol
            lignes.append(f"{nn} : {cle} appuyée contre {quoi} : écart {d * 1000:+.3f} mm (0 à {tol * 1000:g} mm) -> "
                          f"{'OK' if bon else 'ERREUR'}")
            ok &= bon
    # 1d. A11 : pochettes côte à côte, jamais l'une devant l'autre, platine jamais masquée
    ls, bon = _pochettes_controles(nom, ns)
    lignes += ls
    ok &= bon
    # 2. aucun volume commun : entre objets, avec les meubles, avec la structure (séparation d'axes, enveloppes
    #    convexes) ; à l'intérieur d'un objet, seulement entre ses nœuds (guitare / support : contact au berceau).
    #    A04 : pour chaque état des pièces à deux états (rideaux ouverts, puis fermés) ; contrôles des rideaux
    etats = sorted({e for n in ns.values() for q in n["parties"] for e in q.get("etats", {})})
    for etat in [None] + etats:
        ls, bon = _volumes(nom, ns if etat is None else noeuds(nom, etat), etat)
        lignes += ls
        ok &= bon
    if etats:
        ls, bon = _rideaux_controles(nom, ns, etats)
        lignes += ls
        ok &= bon
    # 3. objets au sol : place de la guitare, distances aux meubles (information : le seuil de passage vaut entre
    #    gros meubles), points de passage et trajets à rayon_personnage au moins
    r = sm["rayon_personnage"]
    sol = emprises_sol(nom, ns)
    obs = dict(meubles.obstacles(nom))
    for k, e in sol.items():
        proches = sorted((meubles._distance_rect(e, v), nm) for nm, v in obs.items())[:3]
        lignes.append(f"au sol {k} : emprise X {e[0][0]:+.3f} … {e[1][0]:+.3f}, Y {e[0][1]:+.3f} … {e[1][1]:+.3f} · "
                      f"meubles les plus proches (information) : "
                      + ", ".join(f"{nm} {d:.3f} m" for d, nm in proches))
        obs[f"objet {k}"] = e
    wps = {w["nom"]: w for w in maison.points_de_passage(nom)}
    for k, e in sol.items():                   # A04 : chaque objet au sol, du côté des points de passage et trajets
        dw, qw = min((_dist_point_rect(w["position"], e), w["nom"]) for w in wps.values())
        dt, qt = min((meubles._distance_segment_rect(w["position"], wps[v]["position"], e), f"{w['nom']} → {v}")
                     for w in wps.values() for v in w["voisins"])
        bon = min(dw, dt) >= r - EPS
        lignes.append(f"au sol {k} : à {dw:.3f} m du point de passage le plus proche ({qw}), à {dt:.3f} m du trajet le "
                      f"plus proche ({qt}) (au moins {r:g} m) -> {'OK' if bon else 'ERREUR'}")
        ok &= bon
    for w in wps.values():
        d, qui = min((_dist_point_rect(w["position"], e), n_) for n_, e in obs.items())
        bon = d >= r - EPS
        lignes.append(f"wp {w['nom']} ({w['position'][0]:+.2f} ; {w['position'][1]:+.2f}) : à {d:.3f} m de {qui} "
                      f"(meubles et objets au sol ; {'OK' if bon else 'ERREUR'}, rayon {r:g} m)")
        ok &= bon
    vus = set()
    for w in wps.values():
        for v in w["voisins"]:
            if (v, w["nom"]) in vus:
                continue
            vus.add((w["nom"], v))
            d, qui = min((meubles._distance_segment_rect(w["position"], wps[v]["position"], e), n_) for n_, e in obs.items())
            bon = d >= r - EPS
            lignes.append(f"trajet {w['nom']} → {v} : à {d:.3f} m de {qui} au plus près (meubles et objets au sol ; "
                          f"{'OK' if bon else 'ERREUR'}, rayon {r:g} m)")
            ok &= bon
    # 4. accès : chaque objet au sol atteignable depuis l'apparition ; position libre la plus proche
    grille = meubles.positions_libres(nom)
    for k, e in sol.items():
        rect = ((e[0][0], e[0][1]), (e[1][0], e[1][1]))
        bon, pos, d = meubles.acces(nom, rect, grille)
        wp = next((w for w in wps.values() if w["nom"] == k), None)
        dw = _dist_point_rect(wp["position"], e) if wp else None
        lignes.append(f"accès à {k} : position libre reliée à l'apparition la plus proche ({pos[0]:+.3f} ; {pos[1]:+.3f}) "
                      f"à {d:.3f} m de l'emprise -> {'OK' if bon else 'ERREUR'} (au plus {r + grille[0]:.2f} m)"
                      + (f" · wp {k} à {dw:.3f} m de l'emprise" if wp else ""))
        ok &= bon
    # 4b. A04 : déco au sol (plante) : masquage des gros meubles et des objets cliquables depuis la caméra
    ls, bon = masquage(nom, ns)
    lignes += ls
    ok &= bon
    # 5. budget de triangles
    tri = {nn: sum(triangles_partie(q) for q in n["parties"]) for nn, n in ns.items()}
    total = sum(tri.values())
    bon = total <= sp["budget_triangles"]
    lignes.append("triangles : " + ", ".join(f"{k} {v}" for k, v in tri.items()) + f" · total {total} / budget "
                  f"{sp['budget_triangles']} -> {'OK' if bon else 'ERREUR'}")
    ok &= bon
    # 6. zones de clic : englobent leurs objets, sans volume commun entre elles
    zs = zones(nom, ns)
    for c, z in sorted(zs.items()):
        a, b = z["boite"]
        lignes.append(f"zone {c} : X {a[0]:+.3f} … {b[0]:+.3f}, Y {a[1]:+.3f} … {b[1]:+.3f}, Z {a[2]:.3f} … {b[2]:.3f} "
                      f"({b[0] - a[0]:.2f} × {b[1] - a[1]:.2f} × {b[2] - a[2]:.2f} m) · meuble {z['meuble']} · objets "
                      f"{z['objets']}")
    cz = sorted(zs)
    for i, c1 in enumerate(cz):
        for c2 in cz[i + 1:]:
            v = maison.volume_commun(zs[c1]["boite"], zs[c2]["boite"])
            if v > 1e-12:
                lignes.append(f"zones {c1} et {c2} : volume commun {v:.6f} m³ -> ERREUR")
                ok = False
    lignes.append(f"zones de clic : {len(zs)} ({', '.join(cz)}), aucun volume commun entre elles"
                  if ok else "zones de clic : voir plus haut")
    return lignes, ok


def lignes_visibilite(nom, ns=None):
    res = []
    sans = [nn for nn, n in (ns or noeuds(nom)).items() if n["objet"]["type"] == "rideaux"]
    for nn, (vus, total, caches) in visibilite(nom, ns, sans).items():
        if total == 0:
            continue
        top = sorted(caches.items(), key=lambda t: -t[1])[:3]
        res.append(f"{nn} : {100 * vus / total:.0f} % visible depuis la caméra ({vus} / {total} points)"
                   + (" · masqué par " + ", ".join(f"{k} {100 * v / total:.0f} %" for k, v in top) if top else ""))
    return res


# ====================================================================== Blender

def construire(nom, col, mats):
    """Un objet par nœud, `<pièce>__<nœud>` : maillage des pièces (repère du nœud), posé par sa transformation
    (origine, rotation autour de Z) ; couche REPETE (UV de l'atlas, de la dalle, sinon nulles) ; extras. `mats` :
    clé de matériau -> matériau Blender. Renvoie {nœud: objet}."""
    import bmesh
    import bpy
    import materiaux
    import outils
    res = {}
    for nn, n in noeuds(nom).items():
        me = bpy.data.meshes.new(f"{nom}__{nn}")
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new(materiaux.UV_REPETE)
        slots = []
        for q in n["parties"]:
            vs = [bm.verts.new(v) for v in q["sommets"]]
            if q["mat"] not in slots:
                slots.append(q["mat"])
            for cle, f in q["faces"]:
                face = bm.faces.new([vs[i] for i in f])
                face.material_index = slots.index(q["mat"])
                uv = q["uv"].get(cle)
                for k, lp in enumerate(face.loops):
                    lp[uvl].uv = uv[k] if uv else (0.0, 0.0)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(f"{nom}__{nn}", me)
        col.objects.link(o)
        for s in slots:
            me.materials.append(mats[s])
        md = style()["modeles"][n["objet"]["type"]]
        outils.lisser(o, md.get("lissage_deg", style()["lissage_deg"]))
        etats = sorted({e for q in n["parties"] for e in q.get("etats", {})})
        if etats:                                # A04 : morph targets (shape keys), poids 0 = forme de base
            o.shape_key_add(name="Basis", from_mix=False)
            for e in etats:
                k = o.shape_key_add(name=e, from_mix=False)
                co = [v for q in n["parties"] for v in q.get("etats", {}).get(e, q)["sommets"]]
                if len(co) != len(k.data):
                    outils.erreur(f"{o.name} : état {e} : {len(co)} sommets pour {len(k.data)}")
                for d, v in zip(k.data, co):
                    d.co = v
                k.value = 0.0
        o.location = n["origine"]
        o.rotation_euler = (0.0, 0.0, math.radians(n["rotation_deg"]))
        for k, v in extras(nom, nn, n).items():
            o[k] = v
        res[nn] = o
    bpy.context.view_layer.update()
    return res


def zones_clic(nom, col):
    """Volumes de clic de la pièce (contrat v2) : une boîte par cible (`zones`), sans matériau ; extras
    `cliquable`, `cible`, `meuble` (si un meuble la déclare), `objets` (nœuds des petits objets englobés)."""
    import outils
    res = []
    for c, z in sorted(zones(nom).items()):
        a, b = z["boite"]
        o = outils.boite(f"{nom}__zone_clic_{c}", a, b, col, chanfrein=0)
        o["cliquable"] = True
        o["cible"] = c
        if z["meuble"]:
            o["meuble"] = z["meuble"]
        o["objets"] = list(z["objets"])
        o.hide_render = True
        o.display_type = "WIRE"
        res.append(o)
    return res


def _hex_lin(h):
    import palette
    return palette.hex_vers_lineaire(h)[:3]


def composition(w, h, c):
    """A04 : composition abstraite (images des affiches) de w × h px, sRGB dans [0, 1], ligne 0
    = haut : fond uni, c["formes"] formes du style c["style"] (cercles, bandes, blocs, arcs) dans c["couleurs"], puis
    une forme d'accent (c["accent"]) ; tirage à graine fixe (c["graine"]), tailles de style_petits_objets.composition,
    anticrénelage par sur-échantillonnage. Sans texte ni motif figuratif."""
    import numpy as np
    sc = style()["composition"]
    st = sc[c["style"]]
    k = sc["sur_echantillonnage"]
    rng = random.Random(c["graine"])
    m = min(w, h)
    yy, xx = np.mgrid[0:h * k, 0:w * k]
    x = (xx + 0.5) / k / m                       # coordonnées en petits côtés, origine en haut à gauche
    y = (yy + 0.5) / k / m
    W, H = w / m, h / m

    def srgb(hx):
        return np.array([int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    img = np.empty((h * k, w * k, 3))
    img[:] = srgb(c["fond"])

    def forme(accent):
        if c["style"] == "cercles":
            r = rng.uniform(*st["rayon_accent" if accent else "rayon"])
            cx, cy = rng.uniform(0, W), rng.uniform(0, H)
            return (x - cx) ** 2 + (y - cy) ** 2 <= r * r
        if c["style"] == "bandes":
            a = math.radians(rng.uniform(*st["angle_deg"]))
            lw = rng.uniform(*st["largeur_accent" if accent else "largeur"])
            cy = rng.uniform(0, H)
            d = (y - cy - (x - W / 2) * math.tan(a)) * math.cos(a)
            return np.abs(d) <= lw / 2
        if c["style"] == "blocs":
            cote = st["cote_accent" if accent else "cote"]
            bw, bh = rng.uniform(*cote), rng.uniform(*cote)
            db = st["debord"]
            x0, y0 = rng.uniform(-db * bw, W - (1 - db) * bw), rng.uniform(-db * bh, H - (1 - db) * bh)
            return (x >= x0) & (x <= x0 + bw) & (y >= y0) & (y <= y0 + bh)
        if c["style"] == "arcs":
            bord = rng.randrange(4)
            cx, cy = [(rng.uniform(0, W), 0.0), (W, rng.uniform(0, H)), (rng.uniform(0, W), H), (0.0, rng.uniform(0, H))][bord]
            r = rng.uniform(*st["rayon"])
            ep = rng.uniform(*st["epaisseur_accent" if accent else "epaisseur"])
            a0 = math.radians(rng.uniform(0, 360))
            ouv = math.radians(rng.uniform(*st["ouverture_deg"]))
            d = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
            ang = (np.arctan2(y - cy, x - cx) - a0) % (2 * math.pi)
            return (np.abs(d - r) <= ep / 2) & (ang <= ouv)
        raise ValueError(f"style de composition inconnu : {c['style']}")
    for i in range(c["formes"]):
        img[forme(False)] = srgb(c["couleurs"][rng.randrange(len(c["couleurs"]))])
    img[forme(True)] = srgb(c["accent"])
    return img.reshape(h, k, w, k, 3).mean(axis=(1, 3))


def pixels_atlas(nom):
    """Pixels (h, w, 3) sRGB dans [0, 1], ligne 0 = haut, de l'atlas commun : tranches des mangas (un tome par bande
    verticale, trait de séparation, bande et pastille de couleur, sans texte) et des pochettes (rayures de 1 à 3
    pochettes par couleur), pastilles unies ; bords étendus de `marge_px`. Graines de maison.json."""
    import numpy as np
    at = atlas(nom)
    W, H = at["taille"]
    sa = style()["atlas"]
    mg = sa["marge_px"]
    px = np.full((H, W, 3), 0.5)

    def srgb(h):
        return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])

    def etendre(x, y, w, h):
        px[y:y + h, x - mg:x] = px[y:y + h, x:x + 1]
        px[y:y + h, x + w:x + w + mg] = px[y:y + h, x + w - 1:x + w]
        px[y - mg:y, x - mg:x + w + mg] = px[y:y + 1, x - mg:x + w + mg]
        px[y + h:y + h + mg, x - mg:x + w + mg] = px[y + h - 1:y + h, x - mg:x + w + mg]

    for o in maison.petits_objets(nom):
        if o["type"] not in ("vinyles", "mangas", "jeux"):
            continue
        md = style()["modeles"][o["type"]]
        rng = random.Random(o["graine"])
        for case, _, elems in _rangement(nom, o):
            if (o["nom"], case) not in at["regions"]:      # A10 : tranches relues dans une autre case, rien à dessiner
                continue
            x0, y0, w, h = at["regions"][(o["nom"], case)]
            x_case = elems[0][1]
            reg = np.zeros((h, w, 3))
            reg[:] = srgb(o["couleurs_annexes"][{"vinyles": "carton", "mangas": "pages", "jeux": "boitier"}[o["type"]]])
            for cle, xa, xb, _, couleur, donnees in elems:
                ca = int(round((xa - x_case) * at["densite"]))
                cb = int(round((xb - x_case) * at["densite"]))
                if o["type"] == "jeux":             # A04 : un boîtier par bande, couleur unie, bandeau en haut
                    n = donnees["tomes"]
                    for t in range(n):
                        ta = ca + int(round(t * (cb - ca) / n))
                        tb = ca + int(round((t + 1) * (cb - ca) / n))
                        reg[:, ta:tb] = srgb(donnees["couleurs"][t % len(donnees["couleurs"])])
                        b0, b1 = (int(round(f * h)) for f in md["bandeau"])
                        reg[b0:b1, ta:tb] = srgb(o["couleurs_annexes"]["bandeau"])
                        reg[:, ta:ta + 1] *= sa["trait_tome"]
                elif o["type"] == "mangas":
                    n = donnees["tomes"]
                    blanc, coul = srgb(o["couleurs_annexes"]["blanc"]), srgb(couleur)
                    fond, bande = (blanc, coul) if donnees["tranche"] == "blanche" else (coul, blanc)
                    for t in range(n):
                        ta = ca + int(round(t * (cb - ca) / n))
                        tb = ca + int(round((t + 1) * (cb - ca) / n))
                        k = 1 + rng.uniform(-md["variation_clarte"], md["variation_clarte"])
                        reg[:, ta:tb] = fond * k
                        b0, b1 = (int(round(f * h)) for f in md["bande"])
                        reg[b0:b1, ta:tb] = bande * k
                        p0, p1 = (int(round(f * h)) for f in md["pastille"])
                        mx = max(1, (tb - ta) // 4)
                        reg[p0:p1, ta + mx:tb - mx] = bande * k
                        reg[:, ta:ta + 1] *= sa["trait_tome"]        # trait de séparation entre deux tomes
                else:
                    couleurs = [srgb(c) for c in o["couleurs"]]
                    n = donnees["pochettes"]
                    i = 0
                    while i < n:
                        run = rng.randint(1, 3)
                        c = couleurs[rng.randrange(len(couleurs))] * (1 + rng.uniform(-sa["variation_pochettes"], sa["variation_pochettes"]))
                        ia = ca + int(round(i * (cb - ca) / n))
                        ib = ca + int(round(min(n, i + run) * (cb - ca) / n))
                        reg[:, ia:max(ib, ia + 1)] = c
                        i += run
                    reg[:, ca:ca + 1] *= sa["bord_bloc"]              # bord du bloc
            px[y0:y0 + h, x0:x0 + w] = np.clip(reg, 0, 1)
            etendre(x0, y0, w, h)
    for cle, (x, y, w, h) in at["pastilles"].items():
        px[y:y + h, x:x + w] = srgb(at["couleurs"][cle])
        etendre(x, y, w, h)
    return px


def cuire_ao_commune(nom, objets, col, masques, dossier, taille, reglages):
    """AO COMMUNE des petits objets d'une pièce (CONVENTIONS §7) : couche AO de tous les objets dépliée ensemble
    (Smart UV Project sur tous les objets à la fois : îlots rangés dans un seul carré [0, 1], proportionnels à leur
    surface), une seule image `<pièce>_petits_objets_ao` de `taille` px cuite en une fois (les objets s'occultent
    entre eux et sont occultés par la structure et les meubles ; `masques` cachés), traitée (plancher, flou),
    écrite puis RELUE depuis le PNG. Matériaux d'origine remis, puis remplacés par leur copie avec l'AO (une copie
    par matériau de base, partagée par tous les objets). Renvoie (image, densités {objet: px/m médian})."""
    import bpy
    import numpy as np
    import cuisson
    import materiaux
    import outils
    for o in objets:
        if materiaux.UV_AO not in o.data.uv_layers:
            o.data.uv_layers.new(name=materiaux.UV_AO)
        o.data.uv_layers.active = o.data.uv_layers[materiaux.UV_AO]
    outils.selectionner(objets)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(15), margin_method="SCALED", island_margin=0.01,
                             area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    densites = {}
    for o in objets:
        co = np.empty(len(o.data.loops) * 2, dtype=np.float32)
        o.data.uv_layers[materiaux.UV_AO].data.foreach_get("uv", co)
        if co.min() < -1e-4 or co.max() > 1 + 1e-4:
            outils.erreur(f"UV AO de {o.name} hors de [0, 1] : {co.min():.4f} … {co.max():.4f}")
        dens, _ = cuisson.densite_texels(o, materiaux.UV_AO, taille, aire_min=1e-6)
        densites[o.name] = float(np.median(dens))
        noms = [u.name for u in o.data.uv_layers]
        if noms != [materiaux.UV_REPETE, materiaux.UV_AO]:
            outils.erreur(f"couches UV de {o.name} : {noms}")
    scene = bpy.context.scene
    cuisson.regler_cycles(scene, reglages["echantillons"], reglages["distance"])
    caches = [c for c in scene.collection.children if c.name != col.name and not c.hide_render]
    for c in caches:
        c.hide_render = True
    etats = [(o, o.hide_render) for o in masques]
    for o in masques:
        o.hide_render = True
    img = cuisson.image(f"{nom}_petits_objets_ao_cuisson", taille, non_couleur=True)
    cible = cuisson.materiau_opaque_cible(f"CUISSON_ao_{nom}_petits_objets", img)
    origine = {o: list(o.data.materials) for o in objets}
    for o in objets:
        for i in range(len(o.data.materials)):
            o.data.materials[i] = cible
    cuisson.cuire(objets, "AO")
    mini, moy = cuisson.traiter_ao(img, reglages["plancher"], reglages["flou"])
    chemin = cuisson.enregistrer(img, dossier, f"{nom}_petits_objets_ao.png")
    print(f"[cuisson] AO commune {nom} petits objets ({len(objets)} objets, {taille} px) : min {mini:.3f} moyenne "
          f"{moy:.3f} -> {chemin.split('/')[-1].split(chr(92))[-1]}")
    if mini > 0.95:
        outils.erreur(f"AO commune {nom} uniforme (min {mini:.3f}) : rayons non occultés ?")
    for o, h in etats:
        o.hide_render = h
    for c in caches:
        c.hide_render = False
    bpy.data.materials.remove(cible)
    bpy.data.images.remove(img)
    import os
    ao = bpy.data.images.load(os.path.join(dossier, f"{nom}_petits_objets_ao.png"), check_existing=False)
    ao.name = f"{nom}_petits_objets_ao"
    ao.colorspace_settings.name = "Non-Color"
    copies = {}
    for o in objets:
        o.data.uv_layers.active = o.data.uv_layers[materiaux.UV_REPETE]
        for i, m in enumerate(origine[o]):
            if m.name not in copies:
                copies[m.name] = materiaux.avec_ao(m, ao, f"__{nom}_petits_objets")
            o.data.materials[i] = copies[m.name]
    return ao, densites
