"""Gros meubles des pièces en coupe (A02) : canapé, fauteuil, tapis, bibliothèque, meuble à cases, meuble bas.

Réutilisable par le salon, le bureau et la chambre. Trois couches :
  1. `parties(m)` : description PURE (sans Blender) d'un meuble en pavés dans son repère local (origine au sol au
     centre de l'emprise, largeur selon X, profondeur selon Y, façade vers −Y local), à partir de son type et des
     proportions de `maison.json` (`style_meubles.modeles`) ; `parties_monde(nom)` : tous les pavés de tous les
     meubles d'une pièce dans le repère de la pièce (pieds posés sur un tapis relevés de son épaisseur) ;
  2. `controler(nom)` : contrôles chiffrés de l'implantation (emprise, murs, structure, chevauchements entre
     pavés, passages, fenêtres, place de la guitare, points de passage et trajets du personnage) ;
  3. `construire(nom, col, mats)` : un objet Blender par meuble, `<pièce>__<meuble>`, pavés fusionnés,
     transformation = position et rotation de maison.json (origine au sol au centre de l'emprise, CONVENTIONS
     §3) ; `zones_clic(nom, col, objets)` : volumes de clic des meubles qui en déclarent un.

Aucune dimension n'est écrite ici : tout vient de maison.json (`style_meubles`, `pieces[].meubles`). Les seules
constantes du module sont la tolérance des comparaisons et le libellé des contrôles.
"""

import math

import maison

EPS = 1e-6
_TYPES = {}


def _lissage():
    """Angles de lissage et limite du Bevel des chanfreins (`style_meubles.modeles.lissage`, A02b)."""
    return maison.style_meubles()["modeles"]["lissage"]


def est_tapis(m):
    """Meuble posé à plat, qui ne gêne pas le passage : tapis rectangulaire (A02) ou rond (A12)."""
    return m["type"] in ("tapis", "tapis_rond")


def _pave(cle, a, b, mat, chanfrein, segments=1, pied=False, lisse=None, cotes=None, coins=None):
    """Pavé (boîte locale) ; `lisse` = angle de lissage (°), par défaut celui des chanfreins droits. A12 : `cotes` =
    cylindre vertical à ce nombre de côtés inscrit dans la boîte ; `coins` = huit sommets d'un pied incliné (ordre de
    `_pave_maillage`), la boîte est alors sa boîte englobante. Les contrôles se font toujours sur la boîte."""
    if not all(b[i] - a[i] > EPS for i in range(3)):
        raise ValueError(f"pavé {cle} vide : {a} -> {b}")
    if lisse is None:
        lisse = _lissage()["chanfrein_deg"]
    return {"cle": cle, "boite": (tuple(a), tuple(b)), "mat": mat, "chanfrein": chanfrein, "segments": segments,
            "pied": pied, "lisse": lisse, "cotes": cotes, "coins": coins}


def _type(nom):
    def deco(f):
        _TYPES[nom] = f
        return f
    return deco


def _pieds(L, P, md, mat="bois"):
    x0, y0 = -L / 2, -P / 2
    r, c, h = md["pied_retrait"], md["pied_cote"], md["pieds_h"]
    res = []
    for i, (px, py) in enumerate(((x0 + r, y0 + r), (-x0 - r - c, y0 + r), (x0 + r, -y0 - r - c),
                                  (-x0 - r - c, -y0 - r - c))):
        res.append(_pave(f"pied_{i}", (px, py, 0.0), (px + c, py + c, h), mat, md["chanfrein"], pied=True))
    return res


@_type("canape")
@_type("fauteuil")
def _siege(m, md):
    """Canapé ou fauteuil : pieds en bois, socle, accoudoirs pleine profondeur et dossier entre les accoudoirs en
    tissu ; coussins d'assise (dessus = `assise`) et de dossier arrondis (Bevel de `segments_coussin` segments)."""
    L, P, H = m["dimensions"]
    x0, x1, y0, y1 = -L / 2, L / 2, -P / 2, P / 2
    hp, zs = md["pieds_h"], md["pieds_h"] + md["socle_h"]
    a, d, j = md["accoudoir_l"], md["dossier_ep"], md["jeu_coussins"]
    assise = m["assise"]
    if not zs < assise < H or assise + md["coussin_dossier_h"] > H + EPS or zs + md["accoudoir_h"] > H + EPS:
        raise ValueError(f"{m['nom']} : proportions impossibles (socle {zs}, assise {assise}, hauteur {H})")
    ch, cc, sc = md["chanfrein"], md["chanfrein_coussin"], md["segments_coussin"]
    lc = _lissage()["coussin_deg"]               # pavés arrondis en tissu (coussins, accoudoirs, dossier)
    res = _pieds(L, P, md)
    res.append(_pave("socle", (x0, y0, hp), (x1, y1, zs), "tissu", ch))
    res.append(_pave("accoudoir_g", (x0, y0, zs), (x0 + a, y1, zs + md["accoudoir_h"]), "tissu", cc, sc, lisse=lc))
    res.append(_pave("accoudoir_d", (x1 - a, y0, zs), (x1, y1, zs + md["accoudoir_h"]), "tissu", cc, sc, lisse=lc))
    res.append(_pave("dossier", (x0 + a, y1 - d, zs), (x1 - a, y1, H), "tissu", cc, sc, lisse=lc))
    n = md["coussins"]
    xa, xb = x0 + a, x1 - a
    w = (xb - xa - (n + 1) * j) / n
    for i in range(n):
        u0 = xa + j + i * (w + j)
        res.append(_pave(f"coussin_{i}", (u0, y0, zs), (u0 + w, y1 - d, assise), "tissu", cc, sc, lisse=lc))
        res.append(_pave(f"coussin_dossier_{i}", (u0, y1 - d - md["coussin_dossier_ep"], assise),
                         (u0 + w, y1 - d, assise + md["coussin_dossier_h"]), "tissu", cc, sc, lisse=lc))
    return res


@_type("bibliotheque")
def _bibliotheque(m, md):
    """Côtés, dessus, socle, fond, étagères en bois ; livres en blocs unis (graine fixe) dans les compartiments
    listés par `livres.compartiments` (0 = en bas)."""
    L, P, H = m["dimensions"]
    x0, x1, y0, y1 = -L / 2, L / 2, -P / 2, P / 2
    e, f, s, n, ch = md["panneau"], md["fond"], md["socle_h"], md["compartiments"], md["chanfrein"]
    res = [
        _pave("cote_g", (x0, y0, 0.0), (x0 + e, y1, H), "bois", ch),
        _pave("cote_d", (x1 - e, y0, 0.0), (x1, y1, H), "bois", ch),
        _pave("dessus", (x0 + e, y0, H - e), (x1 - e, y1, H), "bois", ch),
        _pave("socle", (x0 + e, y0, 0.0), (x1 - e, y0 + e, s), "bois", ch),
        _pave("fond", (x0 + e, y1 - f, s + e), (x1 - e, y1, H - e), "bois", 0.0),
        _pave("etagere_0", (x0 + e, y0, s), (x1 - e, y1 - f, s + e), "bois", ch),
    ]
    hc = (H - e - (s + e) - (n - 1) * e) / n
    if hc <= 0:
        raise ValueError(f"{m['nom']} : compartiments de hauteur {hc}")
    bas = [s + e + k * (hc + e) for k in range(n)]
    for k in range(1, n):
        res.append(_pave(f"etagere_{k}", (x0 + e, y0, bas[k] - e), (x1 - e, y1 - f, bas[k]), "bois", ch))
    lv = md["livres"]
    nb_couleurs = len(maison.style_meubles()["materiaux"]["livres"]["couleurs"])
    import random
    rng = random.Random(lv["graine"])
    for k in lv["compartiments"]:
        xa, xb = x0 + e, x1 - e
        fin = xa + lv["remplissage"] * (xb - xa)
        x, i = xa, 0
        while True:
            w = rng.uniform(*lv["largeur_bloc"])
            if x + w > fin:
                break
            h = min(rng.uniform(*lv["hauteur"]), hc - 2 * e)
            p = rng.uniform(*lv["profondeur"])
            c = rng.randrange(nb_couleurs)
            res.append(_pave(f"livres_{k}_{i}", (x, y0 + lv["retrait"], bas[k]), (x + w, y0 + lv["retrait"] + p, bas[k] + h),
                             f"livre_{c}", 0.0))
            x += w + lv["ecart"]          # écart entre deux blocs : pas de faces confondues
            i += 1
    return res


@_type("meuble_vinyle")
def _cases(m, md):
    """Caisson à cases ouvertes (`colonnes` × `rangees`) : côtés, dessus, dessous, fond, étagères et montants."""
    L, P, H = m["dimensions"]
    x0, x1, y0, y1 = -L / 2, L / 2, -P / 2, P / 2
    e, f, c, r, ch = md["panneau"], md["fond"], md["colonnes"], md["rangees"], md["chanfrein"]
    res = [
        _pave("cote_g", (x0, y0, 0.0), (x0 + e, y1, H), "bois", ch),
        _pave("cote_d", (x1 - e, y0, 0.0), (x1, y1, H), "bois", ch),
        _pave("dessus", (x0 + e, y0, H - e), (x1 - e, y1, H), "bois", ch),
        _pave("dessous", (x0 + e, y0, 0.0), (x1 - e, y1, e), "bois", ch),
        _pave("fond", (x0 + e, y1 - f, e), (x1 - e, y1, H - e), "bois", 0.0),
    ]
    w = (L - 2 * e - (c - 1) * e) / c
    h = (H - 2 * e - (r - 1) * e) / r
    for k in range(1, r):
        z = e + k * h + (k - 1) * e
        res.append(_pave(f"etagere_{k}", (x0 + e, y0, z), (x1 - e, y1 - f, z + e), "bois", ch))
    for k in range(1, c):
        x = x0 + e + k * w + (k - 1) * e
        for j in range(r):
            z = e + j * (h + e)
            res.append(_pave(f"montant_{k}_{j}", (x, y0, z), (x + e, y1 - f, z + h), "bois", ch))
    return res


@_type("meuble_tele")
def _bas(m, md):
    """Meuble bas sur pieds : caisson, niche ouverte à gauche (largeur `niche_l`), `portes` portes à droite."""
    L, P, H = m["dimensions"]
    x0, x1, y0, y1 = -L / 2, L / 2, -P / 2, P / 2
    e, f, hp, ch = md["panneau"], md["fond"], md["pieds_h"], md["chanfrein"]
    res = _pieds(L, P, md)
    res += [
        _pave("cote_g", (x0, y0, hp), (x0 + e, y1, H), "bois", ch),
        _pave("cote_d", (x1 - e, y0, hp), (x1, y1, H), "bois", ch),
        _pave("dessus", (x0 + e, y0, H - e), (x1 - e, y1, H), "bois", ch),
        _pave("dessous", (x0 + e, y0, hp), (x1 - e, y1, hp + e), "bois", ch),
        _pave("fond", (x0 + e, y1 - f, hp + e), (x1 - e, y1, H - e), "bois", 0.0),
    ]
    xs = x0 + e + md["niche_l"]
    res.append(_pave("separation", (xs, y0, hp + e), (xs + e, y1 - f, H - e), "bois", ch))
    j, n = md["jeu_porte"], md["portes"]
    xa, xb = xs + e + j, x1 - e - j
    w = (xb - xa - (n - 1) * j) / n
    for i in range(n):
        u0 = xa + i * (w + j)
        res.append(_pave(f"porte_{i}", (u0, y0, hp + e + j), (u0 + w, y0 + md["ep_porte"], H - e - j), "bois", ch))
    return res


@_type("tapis")
def _tapis(m, md):
    L, P, H = m["dimensions"]
    return [_pave("tapis", (-L / 2, -P / 2, 0.0), (L / 2, P / 2, H), "tapis", md["chanfrein"])]


# ====================================================================== A12 : meubles du bureau

def _pied_incline(cle, x0, x1, y, h, c, mat):
    """Pied de section carrée `c`, du sol (x0 = bord bas) au dessous de la traverse (x1 = bord haut), à la profondeur y."""
    coins = [(x0, y, 0.0), (x0 + c, y, 0.0), (x0 + c, y + c, 0.0), (x0, y + c, 0.0),
             (x1, y, h), (x1 + c, y, h), (x1 + c, y + c, h), (x1, y + c, h)]
    return _pave(cle, (min(x0, x1), y, 0.0), (max(x0, x1) + c, y + c, h), mat, 0.0, coins=coins)


@_type("bureau_treteaux")
def _bureau_treteaux(m, md):
    """Plateau sur tréteaux : pour chaque x de `treteaux`, une traverse sous le plateau, quatre pieds écartés, deux barres."""
    L, P, H = m["dimensions"]
    e, c, r, d = md["plateau_ep"], md["section"], md["retrait"], md["ecart_pieds"]
    tl, th = md["traverse"]
    res = [_pave("plateau", (-L / 2, -P / 2, H - e), (L / 2, P / 2, H), "bois_clair", md["chanfrein"])]
    y0, y1 = -P / 2 + r, P / 2 - r
    zt, zb = H - e, md["barre_h"]
    for i, x in enumerate(m["treteaux"]):
        res.append(_pave(f"traverse_{i}", (x - tl / 2, y0, zt - th), (x + tl / 2, y1, zt), "metal_noir", 0.0))
        for cote, n in ((-1, "g"), (1, "d")):
            haut = x + tl / 2 if cote > 0 else x - tl / 2 - c           # contre la traverse, jusqu'au plateau
            bas = haut + cote * d
            for k, y in enumerate((y0, y1 - c)):
                res.append(_pied_incline(f"pied_{i}_{n}{k}", bas, haut, y, zt, c, "metal_noir"))
            xb = bas + (haut - bas) * zb / zt
            res.append(_pave(f"barre_{i}_{n}", (xb, y0 + c, zb), (xb + c, y1 - c, zb + c), "metal_noir", 0.0))
    return res


@_type("caisson_tiroirs")
def _caisson_tiroirs(m, md):
    L, P, H = m["dimensions"]
    x0, y0, j = -L / 2, -P / 2, md["jeu"]
    ys, yf = y0 + md["saillie_poignee"], y0 + md["saillie_poignee"] + md["ep_facade"]
    res = [_pave("corps", (x0, yf, 0.0), (-x0, -y0, H), "laque_blanche", md["chanfrein"])]
    n = md["tiroirs"]
    h = (H - (n + 1) * j) / n
    pl, ph = md["poignee"]
    for i in range(n):
        z = j + i * (h + j)
        res.append(_pave(f"tiroir_{i}", (x0 + j, ys, z), (-x0 - j, yf, z + h), "bois_clair", md["chanfrein"]))
        zp = z + 0.75 * h
        res.append(_pave(f"poignee_{i}", (-pl / 2, y0, zp), (pl / 2, ys, zp + ph), "metal_noir", 0.0))
    return res


@_type("chaise_bureau")
def _chaise_bureau(m, md):
    """Chaise de bureau : croix à roulettes, colonne, platine, assise et dossier en tissu, montant, accoudoirs. A12b : `appui_tete` null = pas d'appui-tête,
    le montant s'arrête alors à `montant_prise` de la hauteur du dossier, contre son dos."""
    L, P, H = m["dimensions"]
    y0, y1, za = -P / 2, P / 2, m["assise"]
    ch, cc, sc, lc, seg = md["chanfrein"], md["chanfrein_coussin"], md["segments_coussin"], _lissage()["coussin_deg"], md["segments"]
    rl, rw, rh = md["roulette"]
    bl, bw, bh = md["branche"]
    rm, rc = md["moyeu_r"], md["colonne_r"]
    n = "metal_noir"
    res = []
    for i, (ux, uy) in enumerate(((1, 0), (0, 1), (-1, 0), (0, -1))):
        def carre(d0, d1, w, z0, z1, cle, **k):
            a = (ux * d0 - uy * w / 2, uy * d0 - ux * w / 2)
            b = (ux * d1 + uy * w / 2, uy * d1 + ux * w / 2)
            return _pave(cle, (min(a[0], b[0]), min(a[1], b[1]), z0), (max(a[0], b[0]), max(a[1], b[1]), z1), n, ch, **k)
        res.append(carre(bl - rl, bl, rw, 0.0, rh, f"roulette_{i}", pied=True))
        res.append(carre(rm, bl, bw, rh, rh + bh, f"branche_{i}"))
    px, py, pz = md["platine"]
    zs = za - md["assise_ep"]
    res.append(_pave("moyeu", (-rm, -rm, rh), (rm, rm, rh + 2 * bh), n, 0.0, cotes=seg))
    res.append(_pave("colonne", (-rc, -rc, rh + 2 * bh), (rc, rc, zs - pz), n, 0.0, cotes=seg))
    res.append(_pave("platine", (-px / 2, -py / 2, zs - pz), (px / 2, py / 2, zs), n, ch))
    ym = y1 - md["dossier_ep"]                      # avant du montant ; le coussin de dossier est devant lui
    yc = ym - md["coussin_dossier_ep"]
    al = md["assise_l"]
    res.append(_pave("assise", (-al / 2, y0, zs), (al / 2, yc, za), "tissu_chaise", cc, sc, lisse=lc))
    mw, mep = md["montant"]
    res.append(_pave("equerre", (-mw / 2, py / 2, zs - pz), (mw / 2, ym + mep, zs), n, ch))
    zd = md["dossier_bas"]
    if md["appui_tete"]:
        tl, th = md["appui_tete"]
        hd = H - th - md["appui_tete_jeu"]          # haut du dossier
        zm = H - th / 2
    else:
        hd = H
        zm = zd + md["montant_prise"] * (hd - zd)
    res.append(_pave("montant", (-mw / 2, ym, zs), (mw / 2, ym + mep, zm), n, ch))
    dl = md["dossier_l"]
    res.append(_pave("dossier", (-dl / 2, yc, zd), (dl / 2, ym, hd), "tissu_chaise", md["chanfrein_dossier"], sc, lisse=lc))
    if md["appui_tete"]:
        res.append(_pave("appui_tete", (-tl / 2, yc, H - th), (tl / 2, ym, H), "tissu_chaise", md["chanfrein_dossier"], sc, lisse=lc))
    aw, ap, ae = md["accoudoir"]
    zc, ya = md["accoudoir_h"], md["accoudoir_y"]
    for cote, k in ((-1, "g"), (1, "d")):
        def boite(xa, xb, *reste):
            a, b = sorted((cote * xa, cote * xb))
            (ya0, za0), (yb0, zb0) = reste
            return (a, ya0, za0), (b, yb0, zb0)
        xe = L / 2
        a, b = boite(px / 2, xe - 0.008, (ya - bw / 2, zs - pz), (ya + bw / 2, zs))
        res.append(_pave(f"bras_{k}", a, b, n, ch))
        a, b = boite(xe - 0.03, xe - 0.008, (ya - bw / 2, zs), (ya + bw / 2, zc - ae))
        res.append(_pave(f"support_{k}", a, b, n, ch))
        a, b = boite(xe - aw, xe, (ya - ap / 2, zc - ae), (ya + ap / 2, zc))
        res.append(_pave(f"accoudoir_{k}", a, b, n, 0.006))
    return res


@_type("pouf")
def _pouf(m, md):
    L, P, H = m["dimensions"]
    r, h, c = md["socle_retrait"], md["socle_h"], md["segments"]
    return [_pave("socle", (-L / 2 + r, -P / 2 + r, 0.0), (L / 2 - r, P / 2 - r, h), "metal_noir", 0.0, cotes=c),
            _pave("corps", (-L / 2, -P / 2, h), (L / 2, P / 2, H), "tissu", md["chanfrein"], md["segments_coussin"],
                  lisse=_lissage()["coussin_deg"], cotes=c)]


@_type("tapis_rond")
def _tapis_rond(m, md):
    L, P, H = m["dimensions"]
    return [_pave("tapis", (-L / 2, -P / 2, 0.0), (L / 2, P / 2, H), "tapis", md["chanfrein"], cotes=md["segments"])]


def parties(m):
    """Pavés d'un meuble (repère local), selon son type et son modèle de maison.json."""
    if m["type"] not in _TYPES:
        raise ValueError(f"type de meuble inconnu : {m['type']}")
    return _TYPES[m["type"]](m, maison.style_meubles()["modeles"][m["type"]])


def parties_monde(nom):
    """{meuble: (m, [pavé avec 'monde' = boîte dans le repère de la pièce])} ; les pieds posés sur un tapis sont
    raccourcis de son épaisseur (le dessus du meuble reste de niveau)."""
    ms = maison.meubles(nom)
    tapis = [(t["emprise"], t) for t in ms if est_tapis(t)]
    res = {}
    for m in ms:
        ps = parties(m)
        for p in ps:
            a, b = maison.boite_monde(p["boite"], m["position"], m["rotation_deg"])
            if p["pied"] and not est_tapis(m):
                for (ta, tb), t in tapis:
                    if t["type"] == "tapis_rond" and max(math.dist(t["position"], (x, y)) for x in (a[0], b[0])
                                                         for y in (a[1], b[1])) > t["dimensions"][0] / 2:
                        continue                 # A12 : pied hors du disque
                    if ta[0] - EPS <= a[0] and b[0] <= tb[0] + EPS and ta[1] - EPS <= a[1] and b[1] <= tb[1] + EPS:
                        a = (a[0], a[1], tb[2])
                        p["boite"] = ((p["boite"][0][0], p["boite"][0][1], tb[2]), p["boite"][1])
                        p["sur_tapis"] = True
            p["monde"] = (a, b)
        res[m["nom"]] = (m, ps)
    return res


# ====================================================================== contrôles (sans Blender)

def _distance_rect(a, b):
    """Distance horizontale entre deux rectangles ((x0, y0, …), (x1, y1, …)) ; 0 s'ils se touchent ou se coupent."""
    dx = max(0.0, max(a[0][0], b[0][0]) - min(a[1][0], b[1][0]))
    dy = max(0.0, max(a[0][1], b[0][1]) - min(a[1][1], b[1][1]))
    return math.hypot(dx, dy)


def points_proches(a, b, fraction=0.5):
    """Segment le plus court entre deux rectangles disjoints (pour la cote du plan) ; s'ils se recouvrent sur un
    axe, le segment est posé à `fraction` du recouvrement."""
    pts = []
    for i in range(2):
        lo, hi = max(a[0][i], b[0][i]), min(a[1][i], b[1][i])
        if lo <= hi:                         # recouvrement sur cet axe
            pts.append((lo + fraction * (hi - lo), lo + fraction * (hi - lo)))
        elif a[1][i] < b[0][i]:
            pts.append((a[1][i], b[0][i]))
        else:
            pts.append((a[0][i], b[1][i]))
    return (pts[0][0], pts[1][0]), (pts[0][1], pts[1][1])


def _distance_point_rect(p, r):
    dx = max(r[0][0] - p[0], 0.0, p[0] - r[1][0])
    dy = max(r[0][1] - p[1], 0.0, p[1] - r[1][1])
    return math.hypot(dx, dy)


def _distance_segment_rect(p, q, r):
    """Distance d'un segment à un rectangle plein (échantillonnage fin : 1 mm)."""
    n = max(2, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 0.001))
    return min(_distance_point_rect((p[0] + (q[0] - p[0]) * t / n, p[1] + (q[1] - p[1]) * t / n), r)
               for t in range(n + 1))


def obstacles(nom):
    """Emprises au sol des meubles qui gênent le passage (tout sauf les tapis)."""
    return {m["nom"]: m["emprise"] for m in maison.meubles(nom) if not est_tapis(m)}


def passages(nom):
    """Distances horizontales entre les meubles (sauf tapis), deux à deux : [(a, b, distance)], triées. A12 : deux
    éléments d'un même `ensemble` (bureau en L et son caisson) forment un seul obstacle, sans passage entre eux."""
    obs = obstacles(nom)
    noms = sorted(obs)
    ens = {m["nom"]: m.get("ensemble") for m in maison.meubles(nom)}
    res = [(a, b, _distance_rect(obs[a], obs[b])) for i, a in enumerate(noms) for b in noms[i + 1:]
           if ens[a] is None or ens[a] != ens[b]]
    return sorted(res, key=lambda t: t[2])


def controler(nom):
    """Contrôles chiffrés de l'implantation des meubles d'une pièce ; renvoie (lignes, tout_ok)."""
    sm = maison.style_meubles()
    p = maison.piece(nom)
    (x0, x1), (y0, y1) = p["x"], p["y"]
    lignes, ok = [], True
    pm = parties_monde(nom)
    # 1. dans l'emprise utile, au-dessus du sol ; contre le mur déclaré, à jeu_mur
    for nm, (m, ps) in pm.items():
        (a, b) = m["emprise"]
        dedans = x0 - EPS <= a[0] and b[0] <= x1 + EPS and y0 - EPS <= a[1] and b[1] <= y1 + EPS \
            and min(q["monde"][0][2] for q in ps) >= -EPS
        mur = m.get("contre")
        if mur == "ouest":
            ecart = a[0] - x0
        elif mur == "nord":
            ecart = y1 - b[1]
        else:
            ecart = None
        contre = ecart is None or abs(ecart - sm["jeu_mur"]) < EPS
        lignes.append(f"{nm} ({m['type']}) : emprise X {a[0]:+.3f} … {b[0]:+.3f}, Y {a[1]:+.3f} … {b[1]:+.3f}, "
                      f"H {b[2]:.3f} · rotation {m['rotation_deg']:g}° · {len(ps)} pavés · dans la pièce "
                      f"{'OK' if dedans else 'ERREUR'}"
                      + (f" · contre le mur {mur} à {ecart * 100:.1f} cm ({'OK' if contre else 'ERREUR'}, jeu "
                         f"{sm['jeu_mur'] * 100:g} cm)" if mur else "")
                      + (" · pieds sur le tapis relevés de "
                         f"{max(q['monde'][0][2] for q in ps if q.get('sur_tapis')) * 100:g} cm"
                         if any(q.get("sur_tapis") for q in ps) else ""))
        ok &= dedans and contre
    # 2. aucun pavé ne traverse la structure (dalle, murs, chapeaux, LED, plinthes, menuiseries) ni un autre pavé
    structure = dict(maison.elements(nom))
    for pl in maison.plinthes(nom):
        structure[f"plinthe_{pl['mur']}"] = pl["boite"]
    for f in maison.menuiseries(nom):
        for cle, bx in f["boites"]:
            structure[f"{f['nom']}_{cle}"] = bx
    tous = [(nm, q) for nm, (_, ps) in pm.items() for q in ps]
    v_struct = sum(maison.volume_commun(q["monde"], bx) for _, q in tous for bx in structure.values())
    v_entre, v_dedans, paires = 0.0, 0.0, 0
    for i, (na, qa) in enumerate(tous):
        for nb, qb in tous[i + 1:]:
            v = maison.volume_commun(qa["monde"], qb["monde"])
            paires += 1
            if na == nb:
                v_dedans += v
            else:
                v_entre += v
    bon = v_struct < 1e-12 and v_entre < 1e-12 and v_dedans < 1e-12
    lignes.append(f"aucun chevauchement : {len(tous)} pavés, {paires} paires ; volume commun avec la structure "
                  f"({len(structure)} boîtes) {v_struct:.9f} m³ · entre meubles {v_entre:.9f} m³ · à l'intérieur "
                  f"d'un meuble {v_dedans:.9f} m³ -> {'OK' if bon else 'ERREUR'}")
    ok &= bon
    # 3. passages entre les meubles (sauf tapis) ; A02b : une paire déclarée dans `exceptions_passage` n'a pas à
    #    laisser passer le personnage (aucun contact tout de même : contrôle 2) ; l'exception doit servir
    exceptions = maison.exceptions_passage(nom)
    for a, b, d in passages(nom):
        if frozenset((a, b)) in exceptions:
            utile = d < sm["passage_min"] - EPS
            bon = d > EPS and utile
            lignes.append(f"passage {a} ↔ {b} : {d:.3f} m (EXCEPTION déclarée, {exceptions[frozenset((a, b))]['decision']} :"
                          f" passage non exigé, sans contact -> {'OK' if bon else 'ERREUR'}"
                          + ("" if utile else ", exception inutile : à retirer") + ")")
        else:
            bon = d >= sm["passage_min"] - EPS
            lignes.append(f"passage {a} ↔ {b} : {d:.3f} m ({'OK' if bon else 'ERREUR'}, minimum {sm['passage_min']:g} m)")
        ok &= bon
    # 4. devant une fenêtre : rien de plus haut que l'allège, sauf un meuble nommé dans `exceptions_fenetre` (A09) ;
    #    l'exception doit servir
    exc_fen = maison.exceptions_fenetre(nom)
    for o in maison.ouvertures(nom):
        if o["type"] != "fenetre":
            continue
        t0, t1 = o["centre"] - o["largeur"] / 2, o["centre"] + o["largeur"] / 2
        prof = sm["profondeur_devant_fenetre"]
        if o["mur"] == "ouest":
            zone = ((x0, t0, 0.0), (x0 + prof, t1, 0.0))
        else:
            zone = ((t0, y1 - prof, 0.0), (t1, y1, 0.0))
        devant = [(m["nom"], m["emprise"][1][2]) for m in maison.meubles(nom)
                  if _distance_rect(m["emprise"], zone) == 0.0
                  and min(m["emprise"][1][0], zone[1][0]) - max(m["emprise"][0][0], zone[0][0]) > EPS
                  and min(m["emprise"][1][1], zone[1][1]) - max(m["emprise"][0][1], zone[0][1]) > EPS]
        hauts = [d for d in devant if d[1] > o["allege"] + EPS]
        trop = [d for d in hauts if (d[0], o["nom"]) not in exc_fen]
        proche = min((_distance_rect(m["emprise"], zone) if not any(m["nom"] == d[0] for d in devant) else 0.0,
                      m["nom"]) for m in maison.meubles(nom))
        lignes.append(f"devant {o['nom']} (zone de {prof:g} m) : {devant or 'aucun meuble'} · plus haut que l'allège "
                      f"({o['allege']:g} m), hors exceptions : {trop or 'aucun'} -> {'OK' if not trop else 'ERREUR'} · meuble le plus "
                      f"proche de la zone : {proche[1]} à {proche[0]:.3f} m")
        ok &= not trop
        for (nm, nf), e in exc_fen.items():
            if nf != o["nom"]:
                continue
            h = next((d[1] for d in hauts if d[0] == nm), None)
            lignes.append(f"devant {nf} : {nm} " + (f"dépasse l'allège de {h - o['allege']:.3f} m (EXCEPTION déclarée, {e['decision']}) -> OK"
                                                    if h is not None else "ne dépasse pas l'allège, exception inutile : à retirer -> ERREUR"))
            ok &= h is not None
    # 5. place de la guitare libre
    g = maison.place_guitare(nom)
    if g is not None:
        gb = ((g[0][0], g[0][1], 0.0), (g[1][0], g[1][1], 0.0))
        dedans = [m["nom"] for m in maison.meubles(nom)
                  if min(m["emprise"][1][0], gb[1][0]) - max(m["emprise"][0][0], gb[0][0]) > EPS
                  and min(m["emprise"][1][1], gb[1][1]) - max(m["emprise"][0][1], gb[0][1]) > EPS]
        lignes.append(f"place de la guitare X {g[0][0]:+.3f} … {g[1][0]:+.3f}, Y {g[0][1]:+.3f} … {g[1][1]:+.3f} "
                      f"({g[1][0] - g[0][0]:.2f} × {g[1][1] - g[0][1]:.2f} m) : {dedans or 'libre'} -> "
                      f"{'OK' if not dedans else 'ERREUR'}")
        ok &= not dedans
        # A02b : place atteignable depuis l'apparition (grille des positions libres du personnage)
        grille = positions_libres(nom)
        bon, pos, d = acces(nom, g, grille)
        lignes.append(f"accès à la place de la guitare : grille de {grille[0] * 100:g} cm, {len(grille[1])} positions "
                      f"libres, {len(grille[2])} reliées à l'apparition ; la plus proche ({pos[0]:+.3f} ; {pos[1]:+.3f}) "
                      f"à {d:.3f} m de la place -> {'OK' if bon else 'ERREUR'} (au plus rayon + pas = "
                      f"{sm['rayon_personnage'] + grille[0]:.2f} m)")
        ok &= bon
        for m in maison.meubles(nom):              # information : accès aux meubles cliquables
            if m.get("zone_clic"):
                e = m["emprise"]
                bon_m, pos_m, d_m = acces(nom, ((e[0][0], e[0][1]), (e[1][0], e[1][1])), grille)
                lignes.append(f"accès à {m['nom']} (information) : position la plus proche ({pos_m[0]:+.3f} ; "
                              f"{pos_m[1]:+.3f}) à {d_m:.3f} m -> {'atteignable' if bon_m else 'NON atteignable'}")
    # 6. points de passage et trajets du personnage à rayon_personnage au moins des meubles (sauf tapis)
    r = sm["rayon_personnage"]
    obs = obstacles(nom)
    wps = {w["nom"]: w for w in maison.points_de_passage(nom)}
    for w in wps.values():
        d, qui = min((_distance_point_rect(w["position"], e), n) for n, e in obs.items())
        bon = d >= r - EPS
        lignes.append(f"wp {w['nom']} ({w['position'][0]:+.2f} ; {w['position'][1]:+.2f}) : à {d:.3f} m de {qui} "
                      f"({'OK' if bon else 'ERREUR'}, rayon du personnage {r:g} m)")
        ok &= bon
    vus = set()
    for w in wps.values():
        for v in w["voisins"]:
            if (v, w["nom"]) in vus:
                continue
            vus.add((w["nom"], v))
            d, qui = min((_distance_segment_rect(w["position"], wps[v]["position"], e), n) for n, e in obs.items())
            bon = d >= r - EPS
            lignes.append(f"trajet {w['nom']} → {v} : à {d:.3f} m de {qui} au plus près "
                          f"({'OK' if bon else 'ERREUR'}, rayon {r:g} m)")
            ok &= bon
    # 7. A02b : pose assise des points de passage qui déclarent `assise` (devant le siège, sur l'axe de sa façade)
    for w in wps.values():
        if not w.get("assise"):
            continue
        pa = maison.pose_assise(nom, w["assise"])
        m = next(x for x in maison.meubles(nom) if x["nom"] == w["assise"])
        fx, fy = m["facade"]
        vx, vy = w["position"][0] - pa["point_blender"][0], w["position"][1] - pa["point_blender"][1]
        devant, lateral = vx * fx + vy * fy, abs(vx * fy - vy * fx)
        d = _distance_point_rect(w["position"], m["emprise"])
        bon = devant > 0 and lateral < m["dimensions"][0] / 2 and d >= r - EPS
        lignes.append(f"assise wp {w['nom']} -> {w['assise']} : hauteur {pa['hauteur_m']:g} m · point "
                      f"({pa['point_blender'][0]:+.3f} ; {pa['point_blender'][1]:+.3f}) · regard "
                      f"{pa['rotation_y_deg']:g}° (glTF) · wp à {devant:.3f} m devant le point, écart latéral "
                      f"{lateral:.3f} m, à {d:.3f} m du siège -> {'OK' if bon else 'ERREUR'}")
        ok &= bon
    return lignes, ok


def positions_libres(nom):
    """Positions libres du personnage (A02b) : grille de pas `pas_controle_acces` sur l'emprise utile réduite de
    `rayon_personnage`, centres à `rayon_personnage` au moins de tout meuble (sauf tapis) et de la place de la
    guitare (occupée dès A03) ; puis celles reliées à
    `apparition` de proche en proche (4-voisinage). Renvoie (pas, {(i, j): (x, y)} libres, ensemble des reliées)."""
    sm = maison.style_meubles()
    p = maison.piece(nom)
    r, pas = sm["rayon_personnage"], sm["pas_controle_acces"]
    (x0, x1), (y0, y1) = p["x"], p["y"]
    obs = list(obstacles(nom).values())
    g = maison.place_guitare(nom)
    if g is not None:
        obs.append(((g[0][0], g[0][1], 0.0), (g[1][0], g[1][1], 0.0)))
    nx, ny = int(round((x1 - x0) / pas)), int(round((y1 - y0) / pas))
    libres = {}
    for i in range(nx):
        for j in range(ny):
            x, y = x0 + (i + 0.5) * pas, y0 + (j + 0.5) * pas
            if x0 + r - EPS <= x <= x1 - r + EPS and y0 + r - EPS <= y <= y1 - r + EPS \
                    and all(_distance_point_rect((x, y), e) >= r - EPS for e in obs):
                libres[(i, j)] = (x, y)
    app = next(w for w in maison.points_de_passage(nom) if w["nom"] == "apparition")["position"]
    depart = min(libres, key=lambda k: math.hypot(libres[k][0] - app[0], libres[k][1] - app[1]))
    relies, pile = {depart}, [depart]
    while pile:
        i, j = pile.pop()
        for k in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if k in libres and k not in relies:
                relies.add(k)
                pile.append(k)
    return pas, libres, relies


def acces(nom, rect, libres_relies=None):
    """Une place (rectangle au sol ((x0, y0), (x1, y1))) est atteignable si une position libre reliée à
    `apparition` est à `rayon_personnage` + `pas_controle_acces` au plus de la place (le personnage la touche).
    Renvoie (atteignable, position la plus proche ou None, distance)."""
    sm = maison.style_meubles()
    pas, libres, relies = libres_relies or positions_libres(nom)
    r3 = ((rect[0][0], rect[0][1], 0.0), (rect[1][0], rect[1][1], 0.0))
    meilleur = min(((_distance_point_rect(libres[k], r3), libres[k]) for k in relies), default=(math.inf, None))
    return meilleur[0] <= sm["rayon_personnage"] + pas + EPS, meilleur[1], meilleur[0]


# ====================================================================== construction (Blender)

def _pave_maillage(nom, p, col, materiau):
    """Pavé d'un meuble en maillage Blender, dans le repère local du meuble : Bevel de `segments` segments sur
    toutes les arêtes (limite `lissage.limite_biseau_deg`), lissage jusqu'à `lisse` degrés (coussins : les segments du Bevel sont lissés)."""
    import bmesh
    import bpy
    import outils
    (x0, y0, z0), (x1, y1, z1) = p["boite"]
    me = bpy.data.meshes.new(nom)
    bm = bmesh.new()
    if p.get("cotes"):                           # A12 : cylindre vertical inscrit dans la boîte
        n, cx, cy, rx, ry = p["cotes"], (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
        tour = [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]
        bas, haut = ([bm.verts.new((x, y, z)) for x, y in tour] for z in (z0, z1))
        bm.faces.new(bas[::-1])
        bm.faces.new(haut)
        for i in range(n):
            bm.faces.new((bas[i], bas[(i + 1) % n], haut[(i + 1) % n], haut[i]))
    else:
        v = [bm.verts.new(c) for c in p.get("coins") or ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                                         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
        for idx in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5)):
            bm.faces.new([v[i] for i in idx])
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(nom, me)
    col.objects.link(o)
    me.materials.append(materiau)
    if p["chanfrein"] > 0:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = p["chanfrein"]
        mod.segments = p["segments"]
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(_lissage()["limite_biseau_deg"])
        mod.harden_normals = False
        mod.use_clamp_overlap = True
        outils.lisser(o, p["lisse"])
        outils.appliquer_modificateurs([o])
    elif p.get("cotes"):
        outils.lisser(o, p["lisse"])
    return o


def construire(nom, col, mats):
    """Un objet par meuble, `<pièce>__<meuble>` (pavés fusionnés), posé par sa transformation (position au sol,
    rotation autour de Z) ; extras `meuble` = true, `type`, `dimensions` (l, p, h en m). `mats` : clé de matériau
    des pavés ("bois", "tissu", "tapis", "livre_<i>") -> matériau Blender. Renvoie {nom du meuble: objet}."""
    import bpy
    import outils
    res = {}
    for nm, (m, ps) in parties_monde(nom).items():
        morceaux = [_pave_maillage(f"{nom}__{nm}_{p['cle']}", p, col, mats[p["mat"]]) for p in ps]
        o = outils.fusionner(morceaux, f"{nom}__{nm}")
        o.location = (m["position"][0], m["position"][1], maison.piece(nom)["sol_z"])
        o.rotation_euler = (0.0, 0.0, math.radians(m["rotation_deg"]))
        o["meuble"] = True
        o["type"] = m["type"]
        o["dimensions"] = [float(x) for x in m["dimensions"]]
        if est_tapis(m):
            uv_tapis(o, m)
        res[nm] = o
    bpy.context.view_layer.update()
    return res


def uv_tapis(o, m):
    """Couche REPETE d'un tapis : son dessus couvre une fois toute l'image (u selon la largeur, v selon la
    profondeur, repère local) ; les chants reprennent le bord de l'image."""
    import materiaux
    L, P, _ = m["dimensions"]
    me = o.data
    couche = me.uv_layers.new(name=materiaux.UV_REPETE)
    for lp in me.loops:
        c = me.vertices[lp.vertex_index].co
        couche.data[lp.index].uv = ((c.x + L / 2) / L, (c.y + P / 2) / P)
    return couche


def zones_clic(nom, col):
    """Volumes de clic (contrat v2, CONVENTIONS §5) des meubles qui déclarent `zone_clic` : boîte englobante du
    meuble agrandie de `marge_zone_clic`, sans matériau, extras `cliquable` = true, `cible` = la valeur déclarée,
    `meuble` = le nom du meuble. Renvoie [objets]."""
    import outils
    marge = maison.style_meubles()["marge_zone_clic"]
    res = []
    for m in maison.meubles(nom):
        if not m.get("zone_clic"):
            continue
        (a, b) = m["emprise"]
        z = outils.boite(f"{nom}__zone_clic_{m['zone_clic']}", (a[0] - marge, a[1] - marge, a[2]),
                         (b[0] + marge, b[1] + marge, b[2] + marge), col, chanfrein=0)
        z["cliquable"] = True
        z["cible"] = m["zone_clic"]
        z["meuble"] = m["nom"]
        z.hide_render = True
        z.display_type = "WIRE"
        res.append(z)
    return res


# ====================================================================== A03 (ajout) : volumes intérieurs des cases

def cases(m):
    """Volume intérieur de chaque case d'un meuble à cases (A03, repère local du meuble), mêmes calculs que
    `_bibliotheque` et `_cases` : bibliothèque {compartiment k (0 = en bas): boîte}, meuble à cases
    {(colonne, rangée): boîte} ; boîte = ((x0, y0, z0), (x1, y1, z1)), de la façade (y0) au fond, du dessus de
    l'étagère (z0, où l'on pose) au dessous de la suivante. {} pour un autre type."""
    md = maison.style_meubles()["modeles"][m["type"]]
    L, P, H = m["dimensions"]
    x0, x1, y0, y1 = -L / 2, L / 2, -P / 2, P / 2
    if m["type"] == "bibliotheque":
        e, f, s, n = md["panneau"], md["fond"], md["socle_h"], md["compartiments"]
        hc = (H - e - (s + e) - (n - 1) * e) / n
        return {k: ((x0 + e, y0, s + e + k * (hc + e)), (x1 - e, y1 - f, s + e + k * (hc + e) + hc)) for k in range(n)}
    if m["type"] == "meuble_vinyle":
        e, f, c, r = md["panneau"], md["fond"], md["colonnes"], md["rangees"]
        w = (L - 2 * e - (c - 1) * e) / c
        h = (H - 2 * e - (r - 1) * e) / r
        return {(j, k): ((x0 + e + j * (w + e), y0, e + k * (h + e)), (x0 + e + j * (w + e) + w, y1 - f, e + k * (h + e) + h))
                for j in range(c) for k in range(r)}
    if m["type"] == "meuble_tele":     # A04 : niche ouverte à gauche (mêmes calculs que `_bas`)
        e, f, hp = md["panneau"], md["fond"], md["pieds_h"]
        return {"niche": ((x0 + e, y0, hp + e), (x0 + e + md["niche_l"], y1 - f, H - e))}
    return {}
