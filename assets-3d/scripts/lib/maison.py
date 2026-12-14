"""Lecture du plan de la maison (assets-3d/maison.json) — A00.

Toutes les dimensions de la maison viennent d'ici : aucun script n'en écrit en dur (CONVENTIONS §4).
Coordonnées de Blender (X est, Y nord, Z haut), en mètres, origine au centre de l'emprise, sol fini du RDC.

Fonctions principales :
  donnees()                → le JSON complet (lu une fois) ;
  version()                → numéro de version du plan (extra `maison_version` des racines) ;
  niveau(i)                → altitude du sol, hauteur sous plafond, dalle ;
  pieces(niveau=None)      → les zones ; piece(nom) → une zone enrichie (voir `piece`) ;
  murs(nom)                → les tronçons de murs extérieurs qui bordent une zone (0 à 4), boîte et ouvertures ;
  escalier()               → marches calculées et contrôles de confort (Blondel, échappée) ;
  garde_corps()            → boîtes du garde-corps autour de la trémie ;
  controle_plan()          → raccords des zones (sols, plafonds, murs) vérifiés par calcul.

Plateaux ouverts (décision de Kévin, 2026-12-14) : aucun mur intérieur. Une « pièce » de maison.json est une ZONE ; les
seuls murs sont les murs extérieurs, et chaque tronçon appartient à la seule zone qu'il borde.
"""

import json
import math
import os

ICI = os.path.dirname(os.path.abspath(__file__))
CHEMIN = os.path.normpath(os.path.join(ICI, "..", "..", "maison.json"))
COTES = ("nord", "sud", "est", "ouest")
EPS = 1e-6

_cache = {}


def donnees():
    if "json" not in _cache:
        with open(CHEMIN, encoding="utf-8") as f:
            _cache["json"] = json.load(f)
    return _cache["json"]


def version():
    return donnees()["version"]


def emprise():
    e = donnees()["emprise"]
    return tuple(e["x"]), tuple(e["y"])


def niveau(i):
    for n in donnees()["niveaux"]:
        if n["id"] == i:
            return dict(n)
    raise KeyError(f"niveau {i} absent de maison.json")


def niveaux():
    return [dict(n) for n in donnees()["niveaux"]]


def haut_du_niveau(i):
    """Altitude du dessus des murs du niveau i : sol du niveau suivant, ou sol + hauteur sous plafond au dernier."""
    ids = sorted(n["id"] for n in donnees()["niveaux"])
    n = niveau(i)
    if i == ids[-1]:
        return n["sol_z"] + n["hauteur_sous_plafond"]
    return niveau(ids[ids.index(i) + 1])["sol_z"]


def pieces(niveau_id=None):
    return [piece(p["nom"]) for p in donnees()["pieces"] if niveau_id is None or p["niveau"] == niveau_id]


def _brute(nom):
    for p in donnees()["pieces"]:
        if p["nom"] == nom:
            return p
    raise KeyError(f"pièce {nom!r} absente de maison.json")


def exterieur(nom, cote):
    """Le côté `cote` de la pièce est-il sur le contour de la maison (mur extérieur) ?"""
    p = _brute(nom)
    (ex0, ex1), (ey0, ey1) = emprise()
    return {"ouest": abs(p["x"][0] - ex0) < EPS, "est": abs(p["x"][1] - ex1) < EPS,
            "sud": abs(p["y"][0] - ey0) < EPS, "nord": abs(p["y"][1] - ey1) < EPS}[cote]


def epaisseur(nom, cote):
    """Épaisseur de mur qui revient à la zone de ce côté : mur extérieur entier, sinon 0 (plateau ouvert : la zone
    voisine commence exactement à la limite)."""
    return donnees()["murs"]["exterieur_epaisseur"] if exterieur(nom, cote) else 0.0


def piece(nom):
    """Zone enrichie : emprise nominale (x, y), niveau, sol, plafond, haut des murs, intérieur (entre les faces
    des murs extérieurs, et jusqu'à la limite côté zone voisine), rôle des murs (fond / masquable) selon la caméra
    intérieure."""
    p = dict(_brute(nom))
    n = niveau(p["niveau"])
    t = {c: epaisseur(nom, c) for c in COTES}
    cam = donnees()["camera_interieure"]
    p.update({
        "sol_z": n["sol_z"],
        "plafond_z": n["sol_z"] + n["hauteur_sous_plafond"],
        "haut_murs_z": haut_du_niveau(p["niveau"]),
        "dalle": n["dalle_epaisseur"],
        "epaisseurs": t,
        "interieur": {"x": (p["x"][0] + t["ouest"], p["x"][1] - t["est"]),
                      "y": (p["y"][0] + t["sud"], p["y"][1] - t["nord"])},
        "murs_de_fond": list(cam["murs_de_fond"]),
        "murs_masquables": list(cam["murs_masquables"]),
    })
    return p


def ouvertures(niveau_id=None):
    return [dict(o) for o in donnees()["ouvertures"] if niveau_id is None or o["niveau"] == niveau_id]


def murs(nom):
    """Tronçons de murs extérieurs qui bordent la zone (aucun mur intérieur). Règle des angles (aucun recouvrement,
    aucun trou, façade continue) :
      - tronçons nord et sud : toute la longueur de la zone (ils prennent les coins) ;
      - tronçons est et ouest : entre les tronçons nord et sud de la zone s'il y en a, sinon jusqu'à la limite.
    Hauteur : du sol − dalle (RDC) ou du sol (étages) jusqu'au haut du niveau (couvre le chant de la dalle du
    dessus).
    Chaque mur : {cote, exterieur, epaisseur, mini, maxi (boîte), axe et valeur du plan, ouvertures (celles de
    maison.json dans ce plan et cette plage), role}."""
    p = piece(nom)
    (x0, x1), (y0, y1) = p["x"], p["y"]
    t = p["epaisseurs"]
    ext = {c: exterieur(nom, c) for c in COTES}
    z0 = p["sol_z"] - (p["dalle"] if p["niveau"] == 0 else 0.0)
    z1 = p["haut_murs_z"]
    res = []
    for cote in COTES:
        if not ext[cote]:
            continue
        e = t[cote]
        if cote in ("nord", "sud"):
            xa, xb = x0, x1
            ya, yb = (y1 - e, y1) if cote == "nord" else (y0, y0 + e)
            plan = ("y", y1 if cote == "nord" else y0)
            plage = (xa, xb)
        else:
            ya = y0 + t["sud"] if ext["sud"] else y0
            yb = y1 - t["nord"] if ext["nord"] else y1
            xa, xb = (x1 - e, x1) if cote == "est" else (x0, x0 + e)
            plan = ("x", x1 if cote == "est" else x0)
            plage = (ya, yb)
        ouv = [o for o in ouvertures(p["niveau"])
               if o["plan"]["axe"] == plan[0] and abs(o["plan"]["valeur"] - plan[1]) < EPS
               and plage[0] - EPS <= o["centre"] - o["largeur"] / 2 and o["centre"] + o["largeur"] / 2 <= plage[1] + EPS]
        res.append({
            "cote": cote, "exterieur": True, "epaisseur": e,
            "mini": (xa, ya, z0), "maxi": (xb, yb, z1), "plan": plan, "ouvertures": ouv,
            "role": "masquable" if cote in p["murs_masquables"] else "fond",
        })
    return res


def decoupe(mur, ouverture, marge=0.05):
    """Boîte à soustraire d'un mur pour une ouverture (dépasse de `marge` de chaque côté de l'épaisseur)."""
    (xa, ya, za), (xb, yb, zb) = mur["mini"], mur["maxi"]
    n = niveau(ouverture["niveau"])
    z_bas = n["sol_z"] + ouverture["allege"]
    z_haut = z_bas + ouverture["hauteur"]
    a, b = ouverture["centre"] - ouverture["largeur"] / 2, ouverture["centre"] + ouverture["largeur"] / 2
    if mur["plan"][0] == "y":
        return (a, ya - marge, z_bas), (b, yb + marge, z_haut)
    return (xa - marge, a, z_bas), (xb + marge, b, z_haut)


def tremie():
    return dict(donnees()["tremie"])


def toit():
    t = dict(donnees()["toit"])
    (ex0, ex1), (ey0, ey1) = emprise()
    ids = sorted(n["id"] for n in donnees()["niveaux"])
    t["appui_z"] = haut_du_niveau(ids[-1])
    t["demi_portee"] = (ey1 - ey0) / 2
    t["centre_y"] = (ey0 + ey1) / 2
    t["longueur"] = (ex1 - ex0) + 2 * t["debord_pignon"]
    t["faitage_z"] = t["appui_z"] + t["demi_portee"] * math.tan(math.radians(t["pente_deg"]))
    return t


def escalier():
    """Marches de la volée droite, calculées depuis maison.json, et contrôles :
      hauteur h = (sol de l'étage − sol du RDC) / contremarches ; giron g donné ;
      Blondel 2h + g dans [blondel_min ; blondel_max] ;
      la volée tient dans l'intérieur de la pièce ;
      échappée (verticale entre la ligne des nez de marche et le dessous de la dalle, hors trémie) ≥ echappee_min ;
      la trémie s'arrête au nez de la dernière contremarche (sol de l'étage)."""
    e = dict(donnees()["escalier"])
    p = piece(e["piece"])
    n0, n1 = niveau(p["niveau"]), niveau(p["niveau"] + 1)
    hauteur_totale = n1["sol_z"] - n0["sol_z"]
    n = e["contremarches"]
    h = hauteur_totale / n
    g = e["giron"]
    girons = n - 1                       # la dernière contremarche monte au sol de l'étage
    x0 = e["depart_x"]
    longueur = girons * g
    x_arrivee = x0 + longueur
    marches = [{"i": i, "x": (x0 + (i - 1) * g, x0 + i * g), "z": n0["sol_z"] + i * h} for i in range(1, girons + 1)]
    blondel = 2 * h + g
    ix0, ix1 = p["interieur"]["x"]
    iy0, iy1 = p["interieur"]["y"]
    tr = tremie()
    dessous_dalle = n1["sol_z"] - n1["dalle_epaisseur"]
    # ligne des nez de marche : z(x) = sol + h·(1 + (x − x0)/g) ; échappée au bord ouest de la trémie
    z_nez_bord = n0["sol_z"] + h * (1 + (tr["x"][0] - x0) / g)
    echappee = dessous_dalle - z_nez_bord
    bord_max = x0 + g * ((dessous_dalle - e["echappee_min"] - n0["sol_z"]) / h - 1)
    e.update({
        "hauteur_marche": h, "girons": girons, "longueur_volee": longueur, "x_arrivee": x_arrivee,
        "marches": marches, "blondel": blondel, "hauteur_totale": hauteur_totale,
        "reste_arrivee": ix1 - x_arrivee, "echappee_bord_tremie": echappee, "bord_tremie_max": bord_max,
        "controles": {
            "blondel": e["blondel_min"] - EPS <= blondel <= e["blondel_max"] + EPS,
            "tient_en_x": ix0 - EPS <= x0 and x_arrivee <= ix1 + EPS,
            "tient_en_y": iy0 - EPS <= e["y"][0] and e["y"][1] <= iy1 + EPS
                          and abs(e["y"][1] - e["y"][0] - e["largeur"]) < EPS,
            "echappee": echappee >= e["echappee_min"] - EPS,
            "tremie_arrivee": abs(tr["x"][1] - x_arrivee) < 1e-3,
            "tremie_couvre_volee": tr["y"][0] <= e["y"][0] + EPS and tr["y"][1] >= e["y"][1] - EPS,
        },
    })
    return e


def garde_corps():
    """Garde-corps autour de la trémie (maison.json › tremie.garde_corps) : une boîte par côté listé, posée sur la
    dalle, à l'extérieur du trou. Le côté sud prend les coins (même règle que les murs)."""
    tr = tremie()
    g = tr["garde_corps"]
    z0 = niveau(tr["niveau"])["sol_z"]
    z1 = z0 + g["hauteur"]
    e = g["epaisseur"]
    (x0, x1), (y0, y1) = tr["x"], tr["y"]
    boites = {
        "sud": ((x0 - (e if "ouest" in g["cotes"] else 0), y0 - e, z0),
                (x1 + (e if "est" in g["cotes"] else 0), y0, z1)),
        "nord": ((x0 - (e if "ouest" in g["cotes"] else 0), y1, z0),
                 (x1 + (e if "est" in g["cotes"] else 0), y1 + e, z1)),
        "ouest": ((x0 - e, y0, z0), (x0, y1, z1)),
        "est": ((x1, y0, z0), (x1 + e, y1, z1)),
    }
    return {"piece": g["piece"], "hauteur": g["hauteur"],
            "boites": {c: boites[c] for c in g["cotes"]}}


def _aire(r):
    return max(0.0, r[0][1] - r[0][0]) * max(0.0, r[1][1] - r[1][0])


def _inter(a, b):
    return ((max(a[0][0], b[0][0]), min(a[0][1], b[0][1])), (max(a[1][0], b[1][0]), min(a[1][1], b[1][1])))


def controle_plan():
    """Raccords des zones, par calcul (plateaux ouverts) :
      - par niveau, les emprises des zones pavent exactement l'emprise (aucun chevauchement, aucun jour) ;
      - les intérieurs (sols et plafonds) pavent exactement l'emprise moins les murs extérieurs ;
      - sur chaque façade, les tronçons de murs couvrent toute la longueur, une seule fois ;
      - le garde-corps est dans sa zone, hors de la trémie, et ne longe pas un mur extérieur.
    Renvoie (lignes de compte rendu, tout_ok)."""
    (ex0, ex1), (ey0, ey1) = emprise()
    ep = donnees()["murs"]["exterieur_epaisseur"]
    lignes, ok = [], True
    for n in niveaux():
        zs = pieces(n["id"])
        emp = [((p["x"][0], p["x"][1]), (p["y"][0], p["y"][1])) for p in zs]
        inte = [(tuple(p["interieur"]["x"]), tuple(p["interieur"]["y"])) for p in zs]
        chev_e = sum(_aire(_inter(a, b)) for i, a in enumerate(emp) for b in emp[i + 1:])
        chev_i = sum(_aire(_inter(a, b)) for i, a in enumerate(inte) for b in inte[i + 1:])
        aire_e, att_e = sum(map(_aire, emp)), (ex1 - ex0) * (ey1 - ey0)
        aire_i, att_i = sum(map(_aire, inte)), (ex1 - ex0 - 2 * ep) * (ey1 - ey0 - 2 * ep)
        # murs : longueur couverte par façade, recouvrements entre tronçons
        facades = {}
        tron = [m for p in zs for m in murs(p["nom"])]
        for m in tron:
            a = 0 if m["plan"][0] == "y" else 1
            facades.setdefault(m["cote"], []).append((m["mini"][a], m["maxi"][a]))
        long_ok = True
        for cote, segs in facades.items():
            segs.sort()
            attendu = (ex0, ex1) if cote in ("nord", "sud") else (ey0 + ep, ey1 - ep)
            continu = abs(segs[0][0] - attendu[0]) < EPS and abs(segs[-1][1] - attendu[1]) < EPS and all(
                abs(segs[k][1] - segs[k + 1][0]) < EPS for k in range(len(segs) - 1))
            long_ok &= continu and len(facades) == 4
        boites = [((m["mini"][0], m["maxi"][0]), (m["mini"][1], m["maxi"][1])) for m in tron]
        chev_m = sum(_aire(_inter(a, b)) for i, a in enumerate(boites) for b in boites[i + 1:])
        bon = (chev_e < EPS and chev_i < EPS and abs(aire_e - att_e) < EPS and abs(aire_i - att_i) < EPS
               and long_ok and chev_m < EPS)
        ok &= bon
        lignes.append(f"niveau {n['id']} : {len(zs)} zones · emprises {aire_e:.3f} / {att_e:.3f} m² · sols et "
                      f"plafonds {aire_i:.3f} / {att_i:.3f} m² · chevauchements {chev_e + chev_i:.6f} m² · "
                      f"{len(tron)} tronçons de murs, façades {'continues' if long_ok else 'TROUÉES'}, "
                      f"recouvrement {chev_m:.6f} m² -> {'OK' if bon else 'ERREUR'}")
    g = garde_corps()
    tr = tremie()
    zone = piece(g["piece"])
    dans = all(zone["interieur"]["x"][0] - EPS <= b[0][0] and b[1][0] <= zone["interieur"]["x"][1] + EPS
               and zone["interieur"]["y"][0] - EPS <= b[0][1] and b[1][1] <= zone["interieur"]["y"][1] + EPS
               for b in g["boites"].values())
    trou = ((tr["x"][0], tr["x"][1]), (tr["y"][0], tr["y"][1]))
    hors = all(_aire(_inter(((b[0][0], b[1][0]), (b[0][1], b[1][1])), trou)) < EPS for b in g["boites"].values())
    bon = dans and hors and zone["niveau"] == tr["niveau"]
    ok &= bon
    lignes.append(f"garde-corps : zone {g['piece']}, côtés {', '.join(g['boites'])}, hauteur {g['hauteur']:g} m, "
                  f"dans la zone {dans}, hors de la trémie {hors} -> {'OK' if bon else 'ERREUR'}")
    return lignes, ok
