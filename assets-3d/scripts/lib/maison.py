"""Lecture du plan de Kevin's Room (assets-3d/maison.json, version 2) — A00b.

Toutes les dimensions des pièces et de l'extérieur viennent d'ici : aucun script n'en écrit en dur (CONVENTIONS
§4). Coordonnées de Blender (X est, Y nord, Z haut), en mètres. Version 2 : trois pièces indépendantes en diorama
« mur coupé », chacune dans son propre repère (origine au centre de l'emprise utile, sol fini Z = 0), et une
scène extérieure à part. Ce module ne dépend pas de Blender (lisible par tout outil Python).

Fonctions principales :
  donnees()            → le JSON complet (lu une fois) ;
  version()            → numéro de version du plan (extra `maison_version` des racines) ;
  pieces()             → les noms des pièces ; piece(nom) → une pièce enrichie (voir `piece`) ;
  elements(nom)        → boîtes de la dalle, des deux murs de fond, du chapeau et des bandes LED d'une pièce ;
  ouvertures(nom)      → ouvertures d'une pièce avec leur boîte de découpe ;
  vers_camera(az, el)  → direction vers la caméra (Blender et glTF) pour un azimut et une élévation ;
  cadrage(points, …)   → point visé et ortho_hauteur pour un cadre 16:9 avec marge ;
  camera_piece(nom)    → caméra de la pièce (cible, azimut, élévation, ortho_hauteur) ;
  led_intensite(nom)   → facteur de la LED par ambiance (jour, crépuscule, nuit) ;
  exterieur()          → scène extérieure enrichie (murs, toit, ouvertures et vue de chaque entrée, enseigne,
                         sol provisoire, caméra) ;
  controler(nom)       → contrôles géométriques d'une pièce (angle fermé, aucun chevauchement…).
"""

import json
import math
import os

ICI = os.path.dirname(os.path.abspath(__file__))
CHEMIN = os.path.normpath(os.path.join(ICI, "..", "..", "maison.json"))
EPS = 1e-6

_cache = {}
_figees = {}      # A04b : {pièce: clé du bloc de valeurs figées} (voir figer)


def donnees():
    if "json" not in _cache:
        with open(CHEMIN, encoding="utf-8") as f:
            _cache["json"] = json.load(f)
    return _cache["json"]


def version():
    return donnees()["version"]


def style():
    return donnees()["style_coupe"]


def pieces():
    return [p["nom"] for p in donnees()["pieces"]]


def _brute(nom):
    for p in donnees()["pieces"]:
        if p["nom"] == nom:
            return p
    raise KeyError(f"pièce {nom!r} absente de maison.json")


def piece(nom):
    """Pièce enrichie : emprise utile (x, y), dimensions, centre, hauteurs utiles du style « mur coupé »."""
    p = dict(_brute(nom))
    s = style()
    (x0, x1), (y0, y1) = p["emprise"]["x"], p["emprise"]["y"]
    p.update({
        "x": (x0, x1), "y": (y0, y1),
        "largeur": x1 - x0, "profondeur": y1 - y0,
        "centre": ((x0 + x1) / 2, (y0 + y1) / 2),
        "sol_z": 0.0,
        "haut_mur_z": s["mur"]["hauteur"],                              # dessus du chapeau
        "dessous_chapeau_z": s["mur"]["hauteur"] - s["chapeau"]["epaisseur"],
        "murs_de_fond": list(donnees()["camera_interieure"]["murs_de_fond"]),
    })
    return p


def elements(nom):
    """Boîtes (mini, maxi) des éléments d'une pièce, dans son repère :
      dalle      : sous le sol fini, débordant de `debord_sous_murs` au nord et à l'ouest, coupée net au sud et à
                   l'est (bords de l'emprise) ;
      mur_nord   : de l'ouest du mur ouest jusqu'au bord est de l'emprise (il prend l'angle nord-ouest) ;
      mur_ouest  : du bord sud de l'emprise jusqu'au mur nord (angle fermé, sans recouvrement) ;
      chapeau_*  : dessus des murs, même emprise que les murs, dans les 2,8 m ;
      led_*      : bande sous le chapeau, en saillie sur la face intérieure ; la bande nord prend l'angle.
    Les murs vont du sol fini (Z = 0) au dessous du chapeau."""
    p = piece(nom)
    s = style()
    (x0, x1), (y0, y1) = p["x"], p["y"]
    t = s["mur"]["epaisseur"]
    d = s["dalle"]
    hb = p["dessous_chapeau_z"]
    h = p["haut_mur_z"]
    led = s["led"]
    zl = (hb - led["hauteur"], hb)
    e = led["saillie"]
    res = {
        "dalle": ((x0 - d["debord_sous_murs"], y0, -d["epaisseur"]), (x1, y1 + d["debord_sous_murs"], 0.0)),
        "mur_nord": ((x0 - t, y1, 0.0), (x1, y1 + t, hb)),
        "mur_ouest": ((x0 - t, y0, 0.0), (x0, y1, hb)),
        "chapeau_nord": ((x0 - t, y1, hb), (x1, y1 + t, h)),
        "chapeau_ouest": ((x0 - t, y0, hb), (x0, y1, h)),
        "led_nord": ((x0, y1 - e, zl[0]), (x1, y1, zl[1])),
        "led_ouest": ((x0, y0, zl[0]), (x0 + e, y1 - e, zl[1])),
    }
    bas = _bloc_fige(nom).get("led_basse", _brute(nom).get("led_basse"))
    if bas:                                  # A12 : seconde bande, posée sur les plinthes
        z0, z1, e = p["sol_z"] + bas["z"], p["sol_z"] + bas["z"] + bas["hauteur"], bas["saillie"]
        res["led_bas_nord"] = ((x0, y1 - e, z0), (x1, y1, z1))
        res["led_bas_ouest"] = ((x0, y0, z0), (x0 + e, y1 - e, z1))
    return res


def figer(nom, cle):
    """A04b : pour la suite du processus, ouvertures(nom) et points_de_passage(nom) lisent le bloc figé `cle` de la
    pièce (ex. `figees_avant_a04b`) au lieu des valeurs courantes. Réservé aux étapes archivées (a00b_test,
    a01_salon) dont les sorties doivent rester identiques ; à appeler dans leur main(), jamais à l'import (a04_salon
    importe a01_salon et lit les valeurs courantes)."""
    if cle not in _brute(nom):
        raise KeyError(f"{nom} : bloc figé {cle!r} absent de maison.json")
    _figees[nom] = cle


def _bloc_fige(nom):
    return _brute(nom)[_figees[nom]] if nom in _figees else {}


def ouvertures(nom):
    """Ouvertures d'une pièce (murs de fond seulement), avec la boîte à soustraire du mur (dépasse de 5 cm de
    chaque côté de l'épaisseur). A04b : valeurs du bloc figé si la pièce est figée (figer)."""
    p = piece(nom)
    el = elements(nom)
    res = []
    for o in _bloc_fige(nom).get("ouvertures", p.get("ouvertures", [])):
        o = dict(o)
        (ma, mb) = el[f"mur_{o['mur']}"]
        a, b = o["centre"] - o["largeur"] / 2, o["centre"] + o["largeur"] / 2
        z0, z1 = p["sol_z"] + o["allege"], p["sol_z"] + o["allege"] + o["hauteur"]
        if o["mur"] == "nord":
            o["decoupe"] = ((a, ma[1] - 0.05, z0), (b, mb[1] + 0.05, z1))
        else:
            o["decoupe"] = ((ma[0] - 0.05, a, z0), (mb[0] + 0.05, b, z1))
        res.append(o)
    return res


def vers_camera(azimut_deg, elevation_deg):
    """Direction unitaire vers la caméra. Convention THREE.Spherical (3D gestion) : azimut depuis +z glTF (sud)
    vers +x glTF (est), élévation au-dessus de l'horizontale. Renvoie (blender, gltf)."""
    a, e = math.radians(azimut_deg), math.radians(elevation_deg)
    gx, gy, gz = math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a)
    return (gx, -gz, gy), (gx, gy, gz)


def axes_camera(azimut_deg, elevation_deg):
    """Axes droite / haut de l'image (repère Blender) pour une caméra qui regarde vers -vers_camera."""
    (cx, cy, cz), _ = vers_camera(azimut_deg, elevation_deg)
    a = math.radians(azimut_deg)
    droite = (math.cos(a), math.sin(a), 0.0)            # horizontale, perpendiculaire à la direction de visée
    haut = (cy * droite[2] - cz * droite[1], cz * droite[0] - cx * droite[2], cx * droite[1] - cy * droite[0])
    return droite, haut


def coins(boites):
    return [(x, y, z) for (mi, ma) in boites for x in (mi[0], ma[0]) for y in (mi[1], ma[1]) for z in (mi[2], ma[2])]


def cadrage(points, azimut_deg, elevation_deg, centre_xy):
    """Point visé et ortho_hauteur pour que tous les `points` tiennent dans un cadre `format` (16:9) avec la marge
    de maison.json (fraction de chaque bord laissée libre).
    - Le point visé est au centre utile (x, y) de la pièce ; sa hauteur z est choisie pour centrer verticalement
      les points dans l'image (sinon la moitié du cadre serait vide sous le sol).
    - ortho_hauteur = max(hauteur occupée, largeur occupée × 9/16) / (1 − 2 × marge), les étendues étant prises
      symétriques autour du point visé (la caméra vise ce point)."""
    cam = donnees()["camera_interieure"]
    fw, fh = cam["format"]
    marge = cam["marge"]
    droite, haut = axes_camera(azimut_deg, elevation_deg)
    cx, cy = centre_xy

    def proj(p, axe, z0):
        return (p[0] - cx) * axe[0] + (p[1] - cy) * axe[1] + (p[2] - z0) * axe[2]
    vs = [proj(p, haut, 0.0) for p in points]
    z_cible = (min(vs) + max(vs)) / 2 / haut[2]          # décale le point visé le long de Z
    us = [proj(p, droite, z_cible) for p in points]
    vs = [proj(p, haut, z_cible) for p in points]
    occ_h = 2 * max(abs(v) for v in vs)
    occ_l = 2 * max(abs(u) for u in us)
    ortho = max(occ_h, occ_l * fh / fw) / (1 - 2 * marge)
    return {"cible": (cx, cy, z_cible), "ortho_hauteur": round(ortho, 3), "occupe_h": occ_h, "occupe_l": occ_l,
            "limite": "hauteur" if occ_h >= occ_l * fh / fw else "largeur"}


def camera_piece(nom):
    """Caméra de la pièce : azimut et élévation de maison.json, cadrage de la pièce entière (dalle, murs, chapeau,
    LED) dans un écran 16:9 avec marge."""
    cam = donnees()["camera_interieure"]
    p = piece(nom)
    c = cadrage(coins(elements(nom).values()), cam["azimut_deg"], cam["elevation_deg"], p["centre"])
    c.update({"azimut_deg": cam["azimut_deg"], "elevation_deg": cam["elevation_deg"]})
    return c


def led_intensite(nom):
    """Facteur d'intensité de la LED d'une pièce par ambiance ({"jour": …, "crepuscule": …, "nuit": …}), appliqué
    par l'application à la force émissive de `__led` et à la puissance des `__lumiere_led_*`."""
    return dict(_brute(nom)["led_intensite"])


def exterieur():
    """Scène extérieure provisoire enrichie : boîte des murs, toit (appui, faîtage), ouvertures avec leur position
    3D sur la façade, entrées vers les pièces, caméra de vue d'ensemble."""
    e = dict(donnees()["exterieur"])
    (x0, x1), (y0, y1) = e["emprise"]["x"], e["emprise"]["y"]
    t = dict(e["toit"])
    t["appui_z"] = e["hauteur_murs"]
    t["demi_portee"] = (y1 - y0) / 2
    t["centre_y"] = (y0 + y1) / 2
    t["x"] = (x0 - t["debord_pignon"], x1 + t["debord_pignon"])
    t["faitage_z"] = t["appui_z"] + t["demi_portee"] * math.tan(math.radians(t["pente_deg"]))
    t["egout_z"] = t["appui_z"] - t["debord_egout"] * math.tan(math.radians(t["pente_deg"]))
    e["toit"] = t
    e["murs"] = ((x0, y0, 0.0), (x1, y1, e["hauteur_murs"]))
    ouv = []
    for o in e["ouvertures"]:
        o = dict(o)
        z0, z1 = o["allege"], o["allege"] + o["hauteur"]
        a, b = o["centre"] - o["largeur"] / 2, o["centre"] + o["largeur"] / 2
        s = e["vitre"]["saillie"]
        if o["facade"] == "sud":
            o["boite"] = ((a, y0 - s, z0), (b, y0, z1))
            o["milieu"] = (o["centre"], y0 - s, (z0 + z1) / 2)
        elif o["facade"] == "est":
            o["boite"] = ((x1, a, z0), (x1 + s, b, z1))
            o["milieu"] = (x1 + s, o["centre"], (z0 + z1) / 2)
        else:
            raise ValueError(f"façade {o['facade']} non prévue (sud ou est, vues par la caméra)")
        ouv.append(o)
    e["ouvertures"] = ouv
    en = e["enseigne"]
    porte = next(o for o in ouv if o["nom"] == en["au_dessus_de"])
    e["enseigne_position"] = (porte["centre"], y0 - e["vitre"]["saillie"], en["hauteur"])
    # Vue rapprochée de chaque entrée : la fenêtre agrandie de `marge_autour_m` de chaque côté (dans le plan de la
    # façade), cadrée en 16:9 avec la marge de camera_interieure ; point visé = milieu de la fenêtre.
    vue = e["entree_vue"]
    m = vue["marge_autour_m"]
    for o in ouv:
        (a0, a1) = o["boite"][0], o["boite"][1]
        if o["facade"] == "sud":
            cadre = ((a0[0] - m, a0[1], a0[2] - m), (a1[0] + m, a1[1], a1[2] + m))
        else:
            cadre = ((a0[0], a0[1] - m, a0[2] - m), (a1[0], a1[1] + m, a1[2] + m))
        c = cadrage(coins([cadre]), vue["azimut_deg"], vue["elevation_deg"], o["milieu"][:2])
        # le cadrage centre verticalement autour du milieu de la fenêtre : la cible reste le milieu de la fenêtre
        o["vue"] = {"azimut_deg": vue["azimut_deg"], "elevation_deg": vue["elevation_deg"],
                    "ortho_hauteur": c["ortho_hauteur"], "limite": c["limite"]}
    sp = e["sol_provisoire"]
    e["sol"] = ((x0 - sp["marge"]["x"], y0 - sp["marge"]["y"], -sp["epaisseur"]),
                (x1 + sp["marge"]["x"], y1 + sp["marge"]["y"], 0.0))
    cam = donnees()["camera_interieure"]
    toit_pts = [(x, y, z) for x in t["x"] for y, z in ((t["centre_y"] - t["demi_portee"] - t["debord_egout"], t["egout_z"]),
                                                       (t["centre_y"] + t["demi_portee"] + t["debord_egout"], t["egout_z"]),
                                                       (t["centre_y"], t["faitage_z"] + t["epaisseur"]))]
    c = cadrage(coins([e["murs"]]) + toit_pts, cam["azimut_deg"], cam["elevation_deg"],
                ((x0 + x1) / 2, (y0 + y1) / 2))
    c.update({"azimut_deg": cam["azimut_deg"], "elevation_deg": cam["elevation_deg"]})
    e["camera"] = c
    return e


def _aire(a, b):
    return max(0.0, min(a[1], b[1]) - max(a[0], b[0]))


def volume_commun(b1, b2):
    return math.prod(_aire((b1[0][i], b1[1][i]), (b2[0][i], b2[1][i])) for i in range(3))


def controler(nom):
    """Contrôles géométriques d'une pièce (renvoie (lignes, tout_ok)) :
      - angle nord-ouest fermé : le mur ouest s'arrête exactement contre le mur nord, sur toute son épaisseur ;
      - aucun chevauchement entre les éléments (dalle, murs, chapeaux, LED) ;
      - la dalle porte les deux murs en entier et s'arrête aux bords sud et est de l'emprise ;
      - chapeaux posés sur les murs (même emprise), LED sous le chapeau, sur la face intérieure ;
      - ouvertures dans leur mur (longueur et hauteur)."""
    el = elements(nom)
    p = piece(nom)
    lignes, ok = [], True
    mn, mo = el["mur_nord"], el["mur_ouest"]
    # le mur ouest finit contre la face sud du mur nord, et ses deux faces prolongent celles du bout ouest du mur nord
    angle = (abs(mo[1][1] - mn[0][1]) < EPS and abs(mo[0][0] - mn[0][0]) < EPS
             and abs((mo[1][0] - mo[0][0]) - (mn[1][1] - mn[0][1])) < EPS and abs(mo[1][2] - mn[1][2]) < EPS)
    chev = 0.0
    noms = list(el)
    for i, a in enumerate(noms):
        for b in noms[i + 1:]:
            chev += volume_commun(el[a], el[b])
    da = el["dalle"]
    porte = all(da[0][0] - EPS <= m[0][0] and m[1][0] <= da[1][0] + EPS and da[0][1] - EPS <= m[0][1]
                and m[1][1] <= da[1][1] + EPS and abs(m[0][2] - da[1][2]) < EPS for m in (mn, mo))
    coupe = abs(da[1][0] - p["x"][1]) < EPS and abs(da[0][1] - p["y"][0]) < EPS
    chapeaux = all(abs(el[f"chapeau_{c}"][0][2] - el[f"mur_{c}"][1][2]) < EPS
                   and el[f"chapeau_{c}"][0][:2] == el[f"mur_{c}"][0][:2]
                   and el[f"chapeau_{c}"][1][:2] == el[f"mur_{c}"][1][:2] for c in ("nord", "ouest"))
    leds = abs(el["led_nord"][1][2] - p["dessous_chapeau_z"]) < EPS and abs(el["led_nord"][1][1] - p["y"][1]) < EPS \
        and abs(el["led_ouest"][0][0] - p["x"][0]) < EPS
    ouv_ok = True
    for o in ouvertures(nom):
        m = el[f"mur_{o['mur']}"]
        axe = 0 if o["mur"] == "nord" else 1
        dedans = m[0][axe] + EPS < o["decoupe"][0][axe] and o["decoupe"][1][axe] < m[1][axe] - EPS \
            and o["decoupe"][1][2] < m[1][2] - EPS and o["decoupe"][0][2] >= -EPS
        if o["mur"] == "ouest":       # pas dans l'épaisseur du mur nord
            dedans = dedans and o["decoupe"][1][1] < mn[0][1] - EPS
        ouv_ok &= dedans
    for nom_c, val in (("angle nord-ouest fermé", angle), ("aucun chevauchement", chev < 1e-9),
                       ("dalle sous les murs, coupée au sud et à l'est", porte and coupe),
                       ("chapeaux sur les murs", chapeaux), ("LED sous le chapeau, face intérieure", leds),
                       ("ouvertures dans leur mur", ouv_ok)):
        ok &= bool(val)
        lignes.append(f"{nom_c} : {'OK' if val else 'ERREUR'}")
    lignes[1] += f" (volume commun {chev:.9f} m³)"
    return lignes, ok


# ====================================================================== A01 (ajouts) : pièces construites
# Rien de ce qui précède n'a changé (a00b_test lit les mêmes valeurs ; ses GLB restent identiques).

def etat(nom):
    """« construite » (A01 et suivantes : sol en lames, plinthes, menuiseries) ou « maquette » (A00b)."""
    return _brute(nom).get("etat", "maquette")


def tailles_ao():
    """Taille (px) de l'AO cuite de chaque rôle d'une pièce construite (statique, chapeau, fenetre)."""
    return {k: v for k, v in style()["ao_px"].items() if k != "description"}


def _position_wp(nom, w):
    """Position d'un point de passage : `position`, ou (A09) `devant_m` : sur l'axe de la façade du siège `assise`, à
    cette distance de son bord avant (le point suit le siège)."""
    if "devant_m" not in w:
        return w["position"]
    if "position" in w:
        raise ValueError(f"{nom} : point de passage {w['nom']} avec `position` et `devant_m` (un seul attendu)")
    m = next(x for x in meubles(nom) if x["nom"] == w["assise"])
    d = m["dimensions"][1] / 2 + w["devant_m"]
    return tuple(round(m["position"][i] + m["facade"][i] * d, 6) for i in range(2))


def points_de_passage(nom):
    """Points de passage d'une pièce : [{nom, position (x, y, sol), voisins, assise (nom du siège ou None, A02b),
    rotation_deg (A07b : rotation Blender autour de z du personnage à ce point, 0 = face à -y ; None = libre)}],
    positions dans le repère de la pièce ; contrôle : `apparition` présent, voisins existants et réciproques, points dans l'emprise utile."""
    p = piece(nom)
    res = []
    figes = _bloc_fige(nom).get("points_de_passage", {})          # A04b : positions figées (figer)
    absents = {k for k, v in figes.items() if v is None}          # A07b : points ajoutés après l'étape archivée
    for w in _brute(nom).get("points_de_passage", []):
        if w["nom"] in absents:
            continue
        x, y = figes[w["nom"]] if w["nom"] in figes else _position_wp(nom, w)
        res.append({"nom": w["nom"], "position": (x, y, p["sol_z"]),
                    "voisins": [v for v in w["voisins"] if v not in absents], "assise": w.get("assise"),
                    "rotation_deg": w.get("rotation_deg")})
    noms = {w["nom"] for w in res}
    if res and "apparition" not in noms:
        raise ValueError(f"{nom} : point de passage « apparition » absent")
    for w in res:
        x, y, _ = w["position"]
        if not (p["x"][0] < x < p["x"][1] and p["y"][0] < y < p["y"][1]):
            raise ValueError(f"{nom} : point de passage {w['nom']} hors de l'emprise utile")
        for v in w["voisins"]:
            if v not in noms or w["nom"] not in next(z for z in res if z["nom"] == v)["voisins"]:
                raise ValueError(f"{nom} : voisin {v} de {w['nom']} inconnu ou non réciproque")
    return res


def extras_regard(wp):
    """A07b : extras `regard` (direction glTF unitaire) et `rotation_y_deg` (autour de +y glTF, amène +z local sur
    `regard`, dans [0, 360[) d'un point de passage qui a une `rotation_deg` ; {} sinon. Même convention que `assise`."""
    if wp.get("rotation_deg") is None:
        return {}
    a = math.radians(wp["rotation_deg"])
    g = vers_gltf(math.sin(a), -math.cos(a), 0.0)                 # personnage au repos : regard vers -y Blender
    return {"regard": [round(float(v), 6) + 0.0 for v in g],
            "rotation_y_deg": round(math.degrees(math.atan2(g[0], g[2])) % 360.0, 6)}


def plinthes(nom):
    """Plinthes au pied des deux murs de fond, contre leur face intérieure. Mur nord : de l'ouest à l'est de
    l'emprise ; mur ouest : du sud jusqu'à la plinthe nord (pas de recouvrement dans l'angle). Chaque plinthe :
    axe d'extrusion, bornes, profil à cinq côtés (seule l'arête haute côté pièce est chanfreinée) et boîte."""
    p = piece(nom)
    pl = style()["plinthe"]
    (x0, x1), (y0, y1) = p["x"], p["y"]
    e, h, c, z = pl["epaisseur"], pl["hauteur"], pl["chanfrein"], p["sol_z"]
    if not 0 <= c < min(e, h):
        raise ValueError("chanfrein de plinthe plus grand que la plinthe")
    for o in ouvertures(nom):
        if o["allege"] < h:
            raise ValueError(f"{o['nom']} descend sous la plinthe (allège {o['allege']} < {h}) : non prévu")
    return [
        {"mur": "nord", "axe": "x", "de": x0, "a": x1,
         "profil": [(y1, z), (y1, z + h), (y1 - e + c, z + h), (y1 - e, z + h - c), (y1 - e, z)],
         "boite": ((x0, y1 - e, z), (x1, y1, z + h))},
        {"mur": "ouest", "axe": "y", "de": y0, "a": y1 - e,
         "profil": [(x0, z), (x0 + e, z), (x0 + e, z + h - c), (x0 + e - c, z + h), (x0, z + h)],
         "boite": ((x0, y0, z), (x0 + e, y1 - e, z + h))},
    ]


def _repere_mur(nom, mur):
    """Passage du repère d'un mur de fond (t le long du mur, d profondeur depuis la face intérieure vers
    l'extérieur, z) au repère de la pièce ; renvoie une fonction (t, d, z) -> (x, y, z)."""
    p = piece(nom)
    if mur == "ouest":
        x0 = p["x"][0]
        return lambda t, d, z: (x0 - d, t, z)
    if mur == "nord":
        y1 = p["y"][1]
        return lambda t, d, z: (t, y1 + d, z)
    raise ValueError(f"mur {mur} : seulement nord ou ouest (murs de fond)")


def _boite_mur(vers, t, d, z):
    a = vers(t[0], d[0], z[0])
    b = vers(t[1], d[1], z[1])
    return (tuple(min(a[i], b[i]) for i in range(3)), tuple(max(a[i], b[i]) for i in range(3)))


def menuiseries(nom):
    """Menuiserie de chaque fenêtre d'une pièce (style_coupe.fenetre), dans le trou du mur de fond :
      appui    : sous le dormant, de la face extérieure du dormant jusqu'à `debord` dans la pièce ;
      dormant  : cadre de profils `profil` × `profondeur_dormant`, affleurant la face intérieure du mur ;
      battants : `battants` cadres égaux dans le jour du dormant, profondeur `profondeur_battant`, en retrait de
                 `retrait_battant` ;
      traverses: A04b, `traverses` de l'ouverture (0 par défaut) : traverses horizontales de `profil_traverse` dans
                 chaque battant (même profondeur), qui le coupent en traverses + 1 carreaux égaux ;
      vitres   : un quadrilatère par carreau (jour du battant sans traverse : un par battant), au milieu de
                 l'épaisseur du battant, tourné vers la pièce.
    Renvoie [{nom, mur, boites: [(clé, boîte)], vitres: [4 sommets], cadre: boîte englobante, trou: boîte}]."""
    p = piece(nom)
    f = style()["fenetre"]
    pr, dd, db, rb = f["profil"], f["profondeur_dormant"], f["profondeur_battant"], f["retrait_battant"]
    ep = style()["mur"]["epaisseur"]
    res = []
    for o in ouvertures(nom):
        if o["type"] != "fenetre":
            continue
        vers = _repere_mur(nom, o["mur"])
        ta, tb = o["centre"] - o["largeur"] / 2, o["centre"] + o["largeur"] / 2
        za, zh = p["sol_z"] + o["allege"], p["sol_z"] + o["allege"] + o["hauteur"]
        zb = za + f["appui"]["epaisseur"]
        boites = [("appui", _boite_mur(vers, (ta, tb), (-f["appui"]["debord"], dd), (za, zb)))]

        def cadre(cle, t0, t1, z0, z1, d0, d1):
            return [(f"{cle}_bas", _boite_mur(vers, (t0, t1), (d0, d1), (z0, z0 + pr))),
                    (f"{cle}_haut", _boite_mur(vers, (t0, t1), (d0, d1), (z1 - pr, z1))),
                    (f"{cle}_gauche", _boite_mur(vers, (t0, t0 + pr), (d0, d1), (z0 + pr, z1 - pr))),
                    (f"{cle}_droit", _boite_mur(vers, (t1 - pr, t1), (d0, d1), (z0 + pr, z1 - pr)))]
        boites += cadre("dormant", ta, tb, zb, zh, 0.0, dd)
        j0, j1, k0, k1 = ta + pr, tb - pr, zb + pr, zh - pr          # jour du dormant
        n = f["battants"]
        vitres = []
        dv = rb + db / 2
        nt = o.get("traverses", 0)
        pt = f.get("profil_traverse", pr)
        hc = ((k1 - pr) - (k0 + pr) - nt * pt) / (nt + 1)            # hauteur d'un carreau
        for i in range(n):
            s0, s1 = j0 + (j1 - j0) * i / n, j0 + (j1 - j0) * (i + 1) / n
            boites += cadre(f"battant{i + 1}", s0, s1, k0, k1, rb, rb + db)
            for k in range(nt):
                zt = k0 + pr + (k + 1) * hc + k * pt
                boites.append((f"battant{i + 1}_traverse{k + 1}",
                               _boite_mur(vers, (s0 + pr, s1 - pr), (rb, rb + db), (zt, zt + pt))))
            if nt == 0:                     # comme d'A01 à A04, au bit près (sorties archivées identiques)
                vitres.append([vers(s0 + pr, dv, k0 + pr), vers(s1 - pr, dv, k0 + pr), vers(s1 - pr, dv, k1 - pr),
                               vers(s0 + pr, dv, k1 - pr)])
            for k in range(nt + 1 if nt else 0):
                za_c = k0 + pr + k * (hc + pt)
                vitres.append([vers(s0 + pr, dv, za_c), vers(s1 - pr, dv, za_c), vers(s1 - pr, dv, za_c + hc),
                               vers(s0 + pr, dv, za_c + hc)])
        tout = [b for _, b in boites]
        cadre_total = (tuple(min(b[0][i] for b in tout) for i in range(3)),
                       tuple(max(b[1][i] for b in tout) for i in range(3)))
        res.append({"nom": o["nom"], "mur": o["mur"], "boites": boites, "vitres": vitres, "cadre": cadre_total,
                    "trou": _boite_mur(vers, (ta, tb), (0.0, ep), (za, zh)),
                    "jour_battant": (j1 - j0) / n - 2 * pr, "profondeur_vitre": dv,
                    "traverses": nt, "carreau": ((j1 - j0) / n - 2 * pr, hc)})
    return res


def controler_finitions(nom):
    """Contrôles des finitions d'une pièce construite (renvoie (lignes, tout_ok)) :
      - plinthes posées au sol contre la face intérieure de leur mur, sans chevauchement entre elles ni avec la
        dalle, les murs, les chapeaux et les LED ;
      - menuiserie dans le trou du mur (seul l'appui déborde dans la pièce), sans chevauchement entre ses pièces ;
      - vitres dans le jour de leur battant, tournées vers la pièce ;
      - nombre entier de rangs de lames du sol par répétition (contrôlé aussi dans materiaux)."""
    el = elements(nom)
    p = piece(nom)
    lignes, ok = [], True
    pls = plinthes(nom)
    chev = 0.0
    boites_pl = [pl["boite"] for pl in pls]
    for i, a in enumerate(boites_pl):
        for b in boites_pl[i + 1:]:
            chev += volume_commun(a, b)
        for b in el.values():
            chev += volume_commun(a, b)
    contre = all(abs(pl["boite"][0][2] - p["sol_z"]) < EPS for pl in pls) \
        and abs(pls[0]["boite"][1][1] - el["mur_nord"][0][1]) < EPS \
        and abs(pls[1]["boite"][0][0] - el["mur_ouest"][1][0]) < EPS
    lignes.append(f"plinthes au sol contre les murs, sans chevauchement : {'OK' if contre and chev < 1e-12 else 'ERREUR'}"
                  f" (volume commun {chev:.9f} m³)")
    ok &= contre and chev < 1e-12
    for f in menuiseries(nom):
        (ta, tb) = f["trou"]
        dans = True
        for cle, (a, b) in f["boites"]:
            for i in range(3):
                if cle == "appui" and ((f["mur"] == "ouest" and i == 0) or (f["mur"] == "nord" and i == 1)):
                    continue        # l'appui déborde dans la pièce, perpendiculairement au mur
                dans &= ta[i] - EPS <= a[i] and b[i] <= tb[i] + EPS
        chev_m = 0.0
        bs = [b for _, b in f["boites"]]
        for i, a in enumerate(bs):
            for b in bs[i + 1:]:
                chev_m += volume_commun(a, b)
        jour = f["jour_battant"] > 0
        lignes.append(f"menuiserie {f['nom']} dans son trou, sans chevauchement : "
                      f"{'OK' if dans and chev_m < 1e-12 and jour else 'ERREUR'} ({len(f['boites'])} pièces, "
                      f"jour d'un battant {f['jour_battant']:.3f} m, volume commun {chev_m:.9f} m³"
                      + (f", {f['traverses']} traverses par battant, carreaux de {f['carreau'][0]:.3f} × "
                         f"{f['carreau'][1]:.3f} m" if f["traverses"] else "") + ")")
        ok &= dans and chev_m < 1e-12 and jour
    return lignes, ok


# ====================================================================== A02 (ajouts) : gros meubles d'une pièce

def style_meubles():
    """Section `style_meubles` de maison.json (A02) : règles d'implantation, matériaux et modèles des meubles."""
    return donnees()["style_meubles"]


def _tourner(x, y, rotation_deg):
    """Rotation autour de Z d'un multiple de 90° (exacte, sans flottant résiduel)."""
    q = int(round(rotation_deg / 90.0)) % 4
    return [(x, y), (-y, x), (-x, -y), (y, -x)][q]


def boite_monde(boite_locale, position, rotation_deg):
    """Boîte (mini, maxi) du repère local d'un meuble vers le repère de la pièce (rotation multiple de 90° autour
    de Z puis translation au sol) : reste alignée sur les axes."""
    (a, b) = boite_locale
    coins = [_tourner(x, y, rotation_deg) for x in (a[0], b[0]) for y in (a[1], b[1])]
    xs, ys = [c[0] + position[0] for c in coins], [c[1] + position[1] for c in coins]
    return ((min(xs), min(ys), a[2]), (max(xs), max(ys), b[2]))


def meubles(nom):
    """Gros meubles d'une pièce (A02) : [{nom, type, dimensions (l, p, h), position (x, y), rotation_deg, ao_px,
    assise, contre, zone_clic, emprise ((x0, y0, 0), (x1, y1, h)) dans le repère de la pièce, facade (direction
    de la façade, x, y)}]. Contrôle : rotation multiple de 90°, noms uniques."""
    res = []
    for m in _brute(nom).get("meubles", []):
        rot = float(m.get("rotation_deg", 0.0))
        if abs(rot / 90.0 - round(rot / 90.0)) > 1e-9:
            raise ValueError(f"{nom} : meuble {m['nom']} tourné de {rot}° (multiple de 90° attendu)")
        l, pr, h = m["dimensions"]
        d = dict(m)
        d.update({"rotation_deg": rot, "position": tuple(m["position"]), "dimensions": (l, pr, h),
                  "emprise": boite_monde(((-l / 2, -pr / 2, 0.0), (l / 2, pr / 2, h)), m["position"], rot),
                  "facade": _tourner(0.0, -1.0, rot)})
        res.append(d)
    noms = [m["nom"] for m in res]
    if len(set(noms)) != len(noms):
        raise ValueError(f"{nom} : noms de meubles en double {noms}")
    return res


def place_guitare(nom):
    """Emprise réservée (A02) pour la guitare d'A03 : ((x0, y0), (x1, y1)) ou None."""
    g = _brute(nom).get("place_guitare")
    if g is None:
        return None
    (x, y), (l, pr) = g["position"], g["dimensions"]
    return ((x - l / 2, y - pr / 2), (x + l / 2, y + pr / 2))


# ====================================================================== A02b (ajouts) : exceptions de passage, pose assise

def exceptions_passage(nom):
    """Paires de meubles dispensées du passage minimal (A02b, `pieces[].exceptions_passage`) : {frozenset((a, b)):
    entrée de maison.json}. Contrôle : deux meubles existants et distincts, pas de doublon."""
    noms = {m["nom"] for m in meubles(nom)}
    res = {}
    for e in _brute(nom).get("exceptions_passage", []):
        paire = frozenset(e["entre"])
        if len(e["entre"]) != 2 or len(paire) != 2 or not paire <= noms:
            raise ValueError(f"{nom} : exception de passage {e['entre']} (deux meubles distincts de la pièce attendus)")
        if paire in res:
            raise ValueError(f"{nom} : exception de passage {e['entre']} en double")
        res[paire] = e
    return res


def exceptions_fenetre(nom):
    """Meubles autorisés à dépasser l'allège devant une fenêtre (A09, `pieces[].exceptions_fenetre`) : {(meuble, fenêtre):
    entrée de maison.json}. Contrôle : meuble et fenêtre existants, pas de doublon."""
    noms, fenetres = {m["nom"] for m in meubles(nom)}, {o["nom"] for o in ouvertures(nom) if o["type"] == "fenetre"}
    res = {}
    for e in _brute(nom).get("exceptions_fenetre", []):
        cle = (e["meuble"], e["fenetre"])
        if cle[0] not in noms or cle[1] not in fenetres or cle in res:
            raise ValueError(f"{nom} : exception de fenêtre {cle} (meuble et fenêtre de la pièce, une seule fois)")
        res[cle] = e
    return res


def vers_gltf(x, y, z):
    """Point ou direction du repère Blender de la pièce vers glTF (+Y en haut) : (x, z, −y)."""
    return (x, z, -y)


def pose_assise(nom, meuble):
    """Pose assise sur un siège (A02b) : tout est tiré du meuble de maison.json (dimensions, assise, position,
    rotation) et de son modèle (`dossier_ep`, `coussin_dossier_ep`).
      - `hauteur_m` : dessus des coussins d'assise (`assise` du meuble) ;
      - `point` : milieu de l'assise libre (largeur : centre du siège ; profondeur : entre l'avant du siège et les
        coussins de dossier), à la hauteur d'assise : repère de la pièce (Blender) et glTF ;
      - `regard` : direction de la façade du siège (horizontale, unitaire) ; `rotation_y_deg` : rotation autour de
        +y glTF qui amène +z local glTF (regard du personnage, CONVENTIONS §5) sur `regard`."""
    m = next((x for x in meubles(nom) if x["nom"] == meuble), None)
    if m is None or "assise" not in m:
        raise ValueError(f"{nom} : {meuble} n'est pas un siège de la pièce (meuble avec `assise` attendu)")
    md = style_meubles()["modeles"][m["type"]]
    _, pr, _ = m["dimensions"]
    y_local = (-pr / 2 + (pr / 2 - md["dossier_ep"] - md["coussin_dossier_ep"])) / 2
    dx, dy = _tourner(0.0, y_local, m["rotation_deg"])
    point = (m["position"][0] + dx, m["position"][1] + dy, piece(nom)["sol_z"] + m["assise"])
    fx, fy = m["facade"]
    g = vers_gltf(fx, fy, 0.0)
    return {"meuble": meuble, "hauteur_m": float(m["assise"]), "point_blender": point,
            "point": vers_gltf(*point), "regard": g,
            "rotation_y_deg": math.degrees(math.atan2(g[0], g[2])) % 360.0,
            "profondeur_libre_m": pr / 2 - md["dossier_ep"] - md["coussin_dossier_ep"] + pr / 2}


def extras_assise(nom, meuble):
    """Extra `assise` d'un point de passage (contrat v2, CONVENTIONS §5), arrondi au µm."""
    p = pose_assise(nom, meuble)

    def r(v):
        return [round(float(x), 6) + 0.0 for x in v]
    return {"meuble": meuble, "hauteur_m": round(p["hauteur_m"], 6), "point": r(p["point"]), "regard": r(p["regard"]),
            "rotation_y_deg": round(p["rotation_y_deg"], 6)}


# ====================================================================== A03 (ajouts) : petits objets
# Rien de ce qui précède n'a changé.

def style_petits_objets():
    """Section `style_petits_objets` de maison.json (A03) : budget, tolérance de pose, matériaux, atlas, modèles."""
    return donnees()["style_petits_objets"]


def petits_objets(nom):
    """Petits objets d'une pièce (A03, `pieces[].petits_objets`) : entrées de maison.json (copies). Contrôle : noms
    uniques, distincts de ceux des meubles."""
    res = [dict(o) for o in _brute(nom).get("petits_objets", [])]
    noms = [o["nom"] for o in res] + [n for o in res for n in o.get("noeuds", {}).values()]
    if len(set(noms)) != len(noms):
        raise ValueError(f"{nom} : noms de petits objets en double {noms}")
    pris = set(noms) & {m["nom"] for m in meubles(nom)}
    if pris:
        raise ValueError(f"{nom} : petits objets qui portent le nom d'un meuble {sorted(pris)}")
    return res
