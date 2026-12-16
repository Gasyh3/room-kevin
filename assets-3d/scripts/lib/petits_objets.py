"""Petits objets des pièces en coupe (A03) : ceux qu'on clique (guitare et son support, écran et console, manette,
platine, vinyles, mangas).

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
    for p in parties:
        p["sommets"] = [_add(_mv(rot, s), t) for s in p["sommets"]]
        p["sat"] = {"sommets": [_add(_mv(rot, s), t) for s in p["sat"]["sommets"]],
                    "normales": [_mv(rot, n) for n in p["sat"]["normales"]],
                    "aretes": [_mv(rot, n) for n in p["sat"]["aretes"]]}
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
    """Objets rangés dans des cases (vinyles, mangas) : [(case, case_boite, [(clé, x0, x1, recul, couleur, données)])]
    en mètres, repère du meuble. Contrôle : tout tient dans la largeur de la case."""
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
            for i, bl in enumerate(c["blocs"]):
                w = bl["pochettes"] * md["epaisseur"]
                elems.append((f"bloc_{i}", x, x + w, bl["recul"], None, bl))
                x += w + md["ecart_blocs"]
            x -= md["ecart_blocs"]
        else:
            for i, s in enumerate(c["series"]):
                w = s["tomes"] * md["tome"][0]
                elems.append((f"serie_{i}", x, x + w, 0.0, s["couleur"], s))
                x += w + md["ecart_series"]
            x -= md["ecart_series"]
        if x > b[0] - md["jeu_cote"] + EPS:
            raise ValueError(f"{nom} : {o['nom']} ne tient pas dans la case {c['case']} ({x:.3f} > "
                             f"{b[0] - md['jeu_cote']:.3f})")
        res.append((cle_case, (a, b), elems))
    return res


def atlas(nom):
    """Disposition du petit atlas commun des petits objets d'une pièce : {"taille": (w, h), "regions": {clé:
    (x, y, w, h) px, y depuis le haut}, "pastilles": {clé: (x, y, w, h)}, "densite": px/m}. Une région par case
    rangée (largeur occupée × hauteur de l'objet, à `densite_px_m`), une pastille par couleur annexe et par couleur
    de série ; rangement en lignes, `marge_px` autour de chaque rectangle."""
    sa = style()["atlas"]
    W, H = sa["taille_px"]
    d, mg, ps = sa["densite_px_m"], sa["marge_px"], sa["pastille_px"]
    rects, pastilles = [], []
    for o in maison.petits_objets(nom):
        if o["type"] not in ("vinyles", "mangas"):
            continue
        md = style()["modeles"][o["type"]]
        haut = md["pochette"] if o["type"] == "vinyles" else md["tome"][2]
        for case, (a, b), elems in _rangement(nom, o):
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
    dalle = _quad("dalle", [(-dl / 2, yd, zd), (dl / 2, yd, zd), (dl / 2, yd, zd + dh), (-dl / 2, yd, zd + dh)], "ecran",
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
        rx, ry, rw, rh = at["regions"][(o["nom"], case)]
        x_case = elems[0][1]
        for cle, x0, x1, recul, couleur, _ in elems:
            u0 = rx + (x0 - x_case) * at["densite"]
            u1 = rx + (x1 - x_case) * at["densite"]
            y0 = a[1] + retrait + recul
            if o["type"] == "vinyles":
                dessus, cote = _uv_pastille(at, (o["nom"], "carton")), _uv_pastille(at, (o["nom"], "couverture"))
            else:
                dessus, cote = _uv_pastille(at, (o["nom"], "pages")), _uv_pastille(at, (o["nom"], couleur))
            uv = {"cote_0": _uv_rect(at, u0, ry, u1, ry + rh), "haut": dessus, "bas": dessus, "cote_2": dessus,
                  "cote_1": cote, "cote_3": cote}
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


# ====================================================================== nœuds d'une pièce (pur)

def _pose(nom, o):
    """Origine (x, y, z) et rotation (°) du repère des nœuds d'un objet, selon son support."""
    sup = o["support"]
    if sup["type"] == "sol":
        return (o["position"][0], o["position"][1], maison.piece(nom)["sol_z"]), float(o.get("rotation_deg", 0.0))
    m = _meuble(nom, sup["meuble"])
    if sup["type"] == "meuble":
        return (o["position"][0], o["position"][1], m["emprise"][1][2]), float(o.get("rotation_deg", 0.0))
    if sup["type"] == "cases":
        return (m["position"][0], m["position"][1], maison.piece(nom)["sol_z"]), float(m["rotation_deg"])
    raise ValueError(f"{nom} : {o['nom']} : support {sup['type']} inconnu")


def noeuds(nom):
    """Nœuds des petits objets d'une pièce : {nom court du nœud: {objet (entrée de maison.json), cle (None = nœud
    principal), origine, rotation_deg, parties (repère du nœud), monde (pièces dans le repère de la pièce),
    appuis, infos}}."""
    res = {}
    for o in maison.petits_objets(nom):
        if o["type"] not in _TYPES:
            raise ValueError(f"{nom} : type de petit objet inconnu : {o['type']}")
        r = _TYPES[o["type"]](nom, o, style()["modeles"][o["type"]])
        origine, rot = _pose(nom, o)
        rz = rotation(0.0, 0.0, rot)
        cles = {p["noeud"] for p in r["parties"]}
        for cle in sorted(cles, key=lambda c: (c is not None, c or "")):
            nn = o["nom"] if cle is None else o["noeuds"][cle]
            ps = [p for p in r["parties"] if p["noeud"] == cle]
            monde = _transformer([{"sommets": list(p["sommets"]), "sat": p["sat"], "cle": p["cle"], "mat": p["mat"],
                                   "faces": p["faces"]} for p in ps], rz, origine)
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
    ex = {"petit_objet": True, "objet": o["nom"], "type": o["type"] if n["cle"] is None else f"{o['type']}_{n['cle']}",
          "dimensions": [round(b[i] - a[i], 4) for i in range(3)],
          "support": o["support"]["type"] + (f":{o['support']['meuble']}" if "meuble" in o["support"] else "")}
    if o.get("zone_clic"):
        ex["zone_clic"] = o["zone_clic"]
    if n["cle"] == "dalle":
        e = _TYPES[o["type"]](nom, o, style()["modeles"][o["type"]])["infos"]["ecran"]
        ex.update({"ecran": True, "eteint": True, "largeur_m": e["largeur_m"], "hauteur_m": e["hauteur_m"],
                   "ratio": e["ratio"], "diagonale_pouces": e["diagonale_pouces"],
                   "normale_gltf": [round(v, 6) + 0.0 for v in maison.vers_gltf(*_normale_dalle(n))],
                   "uv": "TEXCOORD_0 : u de 0 à 1 de gauche à droite vu de face ; glTF : v = 0 en HAUT, 1 en bas"})
    if n["cle"] == "couvercle":
        ex["vitre"] = True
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
    """Points tirés tous les `pas` m sur les faces tournées vers la direction d (cosinus > cos_min)."""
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
                a, b, c = v[0], v[k], v[k + 1]
                lg = max(math.dist(a, b), math.dist(b, c), math.dist(c, a))
                m = max(1, math.ceil(lg / pas))
                for i in range(m):
                    for j in range(m - i):
                        u, w = (i + 1 / 3) / m, (j + 1 / 3) / m
                        if u + w <= 1:
                            pts.append(_add(a, _add(_mul(_sub(b, a), u), _mul(_sub(c, a), w))))
    return pts


def _obstacles_vue(nom, ns):
    obstacles = [(nm, _prepare(_sat_boite(q["monde"]))) for nm, (_, ps) in meubles.parties_monde(nom).items() for q in ps]
    for nn, n in ns.items():
        if n["cle"] in ("couvercle", "dalle"):
            continue
        obstacles += [(nn, _prepare(p["sat"])) for p in n["monde"]]
    return obstacles


def points_visibles(nom, nn, cles=None, ns=None):
    """Points visibles depuis la caméra des faces tournées vers elle des pièces `cles` (toutes si None) d'un nœud
    (mesure des teintes dans les aperçus). Les autres pièces du même nœud masquent aussi (la plaque et les micros
    posés sur le corps de la guitare)."""
    ns = ns or noeuds(nom)
    sc = style()["controle"]
    c = maison.camera_piece(nom)
    d, _ = maison.vers_camera(c["azimut_deg"], c["elevation_deg"])
    mesurees = [q for q in ns[nn]["monde"] if cles is None or q["cle"] in cles]
    obstacles = [(on, c_) for on, c_ in _obstacles_vue(nom, ns) if on != nn]
    obstacles += [(nn, _prepare(q["sat"])) for q in ns[nn]["monde"] if not any(q is m for m in mesurees)]
    pts = _echantillons(mesurees, d, sc["pas_visibilite"], sc["face_camera_min"])
    return [p for p in pts if not any(_rayon_convexe(_add(p, _mul(d, 1e-4)), d, c_) is not None
                                      for _, c_ in obstacles)]


def visibilite(nom, ns=None):
    """Part visible (information) de chaque nœud depuis la caméra de la pièce : points des faces tournées vers la
    caméra, rayon orthographique vers elle arrêté par un pavé de meuble ou une pièce opaque d'un autre nœud
    (couvercle fumé et dalle exclus des obstacles). {nœud: (visibles, total, {obstacle: nombre})}."""
    ns = ns or noeuds(nom)
    sc = style()["controle"]
    c = maison.camera_piece(nom)
    d, _ = maison.vers_camera(c["azimut_deg"], c["elevation_deg"])
    obstacles = _obstacles_vue(nom, ns)
    res = {}
    for nn, n in ns.items():
        if n["cle"] == "couvercle":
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
            dedans = e[0][0] - EPS <= a[0] and b[0] <= e[1][0] + EPS and e[0][1] - EPS <= a[1] and b[1] <= e[1][1] + EPS
            ou = f"sur le dessus de {m['nom']} (X {e[0][0]:+.3f} … {e[1][0]:+.3f}, Y {e[0][1]:+.3f} … {e[1][1]:+.3f})"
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
    # 2. aucun volume commun : entre objets, avec les meubles, avec la structure (séparation d'axes, enveloppes
    #    convexes) ; à l'intérieur d'un objet, seulement entre ses nœuds (guitare / support : contact au berceau)
    st = structure(nom)
    autres = [(f"meuble {nm}", _sat_boite(q["monde"])) for nm, (_, ps) in meubles.parties_monde(nom).items() for q in ps]
    autres += [(f"structure {k}", _sat_boite(bx)) for k, bx in st.items()]
    pieces_ = [(nn, n["objet"]["nom"], q) for nn, n in ns.items() for q in n["monde"]]
    pire, paires, contacts = (math.inf, None), 0, set()
    for i, (na, oa, qa) in enumerate(pieces_):
        ba = _boite_sat(qa["sat"])
        cand = [(f"{nb} {qb['cle']}", qb["sat"]) for nb, ob, qb in pieces_[i + 1:] if nb != na and
                not (oa == ob and qa["mat"] == "couvercle" or oa == ob and qb["mat"] == "couvercle")] + autres
        for qui, s in cand:
            if not _se_touchent(ba, _boite_sat(s)):
                continue
            paires += 1
            sep = _separation(qa["sat"], s)
            if sep < pire[0]:
                pire = (sep, f"{na} {qa['cle']} / {qui}")
            if sep <= 1e-6:
                contacts.add(f"{na} / {qui if qui.startswith(('meuble', 'structure')) else qui.split(' ')[0]}")
    bon = pire[0] >= -PENETRATION_MAX
    lignes.append(f"aucun volume commun : {len(pieces_)} pièces d'objets, {len(autres)} pavés de meubles et boîtes de "
                  f"structure, {paires} paires voisines testées (séparation d'axes) ; plus petite séparation "
                  f"{pire[0] * 1000:+.3f} mm ({pire[1]}) -> {'OK' if bon else 'ERREUR'} (enfoncement toléré "
                  f"{PENETRATION_MAX * 1000:g} mm) ; contacts francs : {sorted(contacts)}")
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
    for nn, (vus, total, caches) in visibilite(nom, ns).items():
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
        outils.lisser(o, style()["lissage_deg"])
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
        if o["type"] not in ("vinyles", "mangas"):
            continue
        md = style()["modeles"][o["type"]]
        rng = random.Random(o["graine"])
        for case, _, elems in _rangement(nom, o):
            x0, y0, w, h = at["regions"][(o["nom"], case)]
            x_case = elems[0][1]
            reg = np.zeros((h, w, 3))
            reg[:] = srgb(o["couleurs_annexes"]["carton" if o["type"] == "vinyles" else "pages"])
            for cle, xa, xb, _, couleur, donnees in elems:
                ca = int(round((xa - x_case) * at["densite"]))
                cb = int(round((xb - x_case) * at["densite"]))
                if o["type"] == "mangas":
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
