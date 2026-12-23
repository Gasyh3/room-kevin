"""A04 — fin du salon, ce qui ne se clique pas : rideaux de lin et tringle de la fenêtre ouest (ouverts le jour,
fermés la nuit : deux états dans le GLB, morph target `ferme`), deux affiches encadrées (compositions abstraites
provisoires), une plante basse au sud-est, trois pochettes de vinyle de face sur le meuble vinyle (zone musique),
cinq boîtiers de jeux dans la niche gauche du meuble télé (zone jeux_video). Aucune animation, aucun personnage,
aucun diplôme.

Le salon d'A03 est reconstruit tel quel (a01_salon.construire, meubles.construire, petits_objets.construire : même
code, mêmes gros meubles, mêmes objets d'A03), les objets d'A04 sont posés par le même lib/petits_objets.py
d'après maison.json (style_petits_objets, pieces[salon].petits_objets). Cuisson : structure et meubles comme en A03
(tous les petits objets masqués : leurs AO sont celles d'A03), puis UNE AO commune de 512 px pour les petits objets
qui en ont une (CONVENTIONS §7) : pas la dalle de l'écran, le couvercle, les images des affiches ni les rideaux
(modèle « ao » false : forme qui change, AO commune trop diluée). Export dans salon.glb.

a03_salon.py sort de la chaîne (son main() s'arrête en erreur) ; apercus/a03 devient une archive figée.

A04b (correctif, même script) : fenêtre ouest agrandie (2,6 × 1,9 m, allège 0,6, deux traverses par battant :
6 carreaux), bibliothèque décalée de +0,60 m vers le nord ; tringle, rideaux, mangas, zone `manga` et wp `fenetre`
suivent (tout vient de maison.json). Aperçus dans apercus/a04b/ ; apercus/a04 devient une archive figée (coin_tele.png
et objets.png d'A04 n'ont pas d'équivalent en A04b : ni le coin télé ni les objets seuls ne changent).

A09 (même script) : fauteuil glissé de 0,75 m vers le nord (maison.json) ; son point de passage et sa pose assise suivent.
Aperçus dans apercus/a09/ ; apercus/a04b devient une archive figée (coin_bibliotheque.png n'a pas d'équivalent : rien n'y change).

A10 (même script) : deux cases de vinyles de plus (colonne nord du meuble vinyle, maison.json), tranches relues dans l'atlas
existant. Aperçus dans apercus/a10/ ; apercus/a09 devient une archive figée (comparaison.png et comparaison_coin.png en reprennent
salon.png et coin_salon.png).

A11 (même script) : les trois pochettes de face sont côte à côte, une face par nœud (salon__pochette_1_image à _3_image : UV 0-1,
matériau neutre propre à chacune, sans texture ni AO). Aperçus dans apercus/a11/ ; apercus/a10 devient une archive figée
(comparaison.png et comparaison_meuble.png en reprennent salon.png et meuble_vinyle.png). Deux aperçus d'essai avec des damiers
numérotés posés sur les faces le temps du rendu, après l'export : jamais dans le GLB.

Produit (chemins relatifs à assets-3d/) :
  blend/a04_salon.blend                   scène de travail (non versionnée)
  blend/ao_a04/*.png                      AO cuites, atlas, images des affiches (non versionnés, embarqués dans le GLB)
  export/brut/salon.glb                   export brut ; optimisé par reconstruire.sh -> export/salon.glb
  apercus/a11/salon.png, salon_nuit.png, plan_salon.png, fenetre.png, coin_salon.png, meuble_vinyle.png, comparaison.png,
  comparaison_meuble.png, damiers.png, damiers_ensemble.png

Lancement (voir reconstruire.sh et CONVENTIONS §1), depuis la racine du dépôt, APRÈS a01_salon (comparaison.png
reprend apercus/a10/salon.png, archive figée d'A10 depuis A11) :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/a04_salon.py

Nœuds ajoutés (contrat v2, CONVENTIONS §5) : salon__tringle, __rideaux (morph target `ferme`, poids 0 ; extras
rideau, etat_defaut, morph, jour, nuit), __affiche_ouest et __affiche_nord (cadres), __affiche_ouest_image et
__affiche_nord_image (UV 0-1, sans AO ; extras affiche, ratio, largeur_m, hauteur_m), __plante, __pochettes
et (A11) __pochette_<rang>_image (zone musique ; extras pochette, rang), __jeux (zone jeux_video). Aucune nouvelle zone de clic, aucun nouveau point de passage.

Idempotent : repart d'une scène vide ; le salon est construit deux fois de suite et comparé (ligne IDEMPOTENCE).
Les seules valeurs du script sont celles des aperçus (cadrages, cotes, étiquettes, couleurs d'annotation).
"""

import math
import os
import sys

import bpy

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "lib"))

import a01_salon  # noqa: E402
import a02_salon  # noqa: E402
import a03_salon  # noqa: E402
import apercu  # noqa: E402
import coupe  # noqa: E402
import cuisson  # noqa: E402
import maison  # noqa: E402
import materiaux  # noqa: E402
import meubles  # noqa: E402
import outils  # noqa: E402
import pbr  # noqa: E402
import petits_objets  # noqa: E402

NOM = "salon"
ASSETS = os.path.dirname(ICI)
BLEND = os.path.join(ASSETS, "blend", "a04_salon.blend")
AO_DOSSIER = os.path.join(ASSETS, "blend", "ao_a04")
BRUT = os.path.join(ASSETS, "export", "brut", f"{NOM}.glb")
APERCUS = os.path.join(ASSETS, "apercus", "a11")
AVANT = os.path.join(ASSETS, "apercus", "a10")       # aperçus d'A10 (archive) : mêmes caméras, jour

BUDGET_STRUCTURE = a01_salon.BUDGET_STRUCTURE
TAILLE_APERCU = a01_salon.TAILLE_APERCU
TAILLE_GROS_PLAN = a01_salon.TAILLE_GROS_PLAN
MARGE_COIN_M = a03_salon.MARGE_COIN_M
COTE_MAX_M = a02_salon.COTE_MAX_M
Z_PLAN = a02_salon.Z_PLAN
COULEUR_EXCEPTION = a02_salon.COULEUR_EXCEPTION
DECALAGE_EXCEPTION = (0.6, -0.42)                    # plan : étiquette de l'exception, au sud du fauteuil (A09)
DECALAGE_COTE = {("canape", "fauteuil"): (-0.69, -0.11)}   # plan : étiquette à part, loin du point `apparition` (A09)
COULEURS_ZONES = a03_salon.COULEURS_ZONES
COULEUR_WP_A03 = a03_salon.COULEUR_WP_A03
COULEUR_FERME = "#B8860B"                            # plan : contour au sol des rideaux fermés
COULEUR_SOL_A04 = "#1E6B3C"                          # plan : emprise des objets posés au sol
TAILLE_ECRAN = (1920, 1080)                          # damiers_ensemble.png : la vue d'ensemble d'un écran 1080p…
CADRE_ECRAN = (300, 330, 640, 360)                   # … dont on ne rend que ce rectangle (x, y, l, h), à la même échelle
POCHETTES_A10 = ((-2.9995, -2.0775, 0.7), (-2.9437, -1.6425, 1.0125))      # boîte des pochettes d'A10 : même cadrage que son meuble_vinyle.png
DAMIER = {"cases": 6, "px": 384, "clair": 0.92, "chiffre": 0.08, "fond_chiffre": 0.98,
          "couleurs": ((0.75, 0.15, 0.12), (0.10, 0.32, 0.68), (0.95, 0.68, 0.08))}      # une couleur par rang, sRGB
CHIFFRES = {1: ("010", "110", "010", "010", "111"), 2: ("111", "001", "111", "100", "111"),
            3: ("111", "001", "111", "001", "111")}
COL = a01_salon.COL
COL_APERCU = "APERCU_A04"
MORPH = maison.style_petits_objets()["modeles"]["rideaux"]["morph"]
erreur = outils.erreur


# ====================================================================== matériaux

def creer_materiaux_petits():
    """Comme A03 (aplats, atlas commun, dalle, couvercle fumé), atlas et images dans blend/ao_a04 ; A04 : une
    image par affiche (composition générée, `<pièce>_<affiche>`, image_px), matériau sous la clé `image_<affiche>`."""
    sp = maison.style_petits_objets()
    chemin = os.path.join(AO_DOSSIER, f"{NOM}_petits_objets_atlas.png")
    coupe.ecrire_png(chemin, petits_objets.pixels_atlas(NOM))
    img = bpy.data.images.load(chemin, check_existing=False)
    img.name = f"{NOM}_petits_objets_atlas"
    img.colorspace_settings.name = "sRGB"
    mats = {}
    for k, v in sp["materiaux"].items():
        if k == "atlas":
            mats[k] = materiaux.pbr_materiau("MAT_petits_objets_atlas", textures={"couleur": img}, rugosite=v["rugosite"])
        elif k == "couvercle":
            mats[k] = materiaux.materiau_vitre("MAT_couvercle", v["couleur"], v["alpha"], v["rugosite"])
        else:
            mats[k] = materiaux.pbr_materiau(f"MAT_{k}", couleur=v["couleur"], rugosite=v["rugosite"])
    for o in maison.petits_objets(NOM):          # A11 : un matériau neutre par face de pochette, sans texture
        if o["type"] == "pochettes":
            for k, c in enumerate(o["couleurs_faces"], 1):
                mats[f"face_{k}"] = materiaux.pbr_materiau(f"MAT_{NOM}_{o['noeuds'][f'image_{k}']}", couleur=c,
                                                          rugosite=sp["modeles"]["pochettes"]["rugosite_face"])
    ma = sp["modeles"]["affiche"]
    for o in maison.petits_objets(NOM):
        if o["type"] != "affiche":
            continue
        w, h = ma["image_px"]
        chemin = os.path.join(AO_DOSSIER, f"{NOM}_{o['nom']}.png")
        coupe.ecrire_png(chemin, petits_objets.composition(w, h, o["composition"]))
        im = bpy.data.images.load(chemin, check_existing=False)
        im.name = f"{NOM}_{o['nom']}"
        im.colorspace_settings.name = "sRGB"
        mats[f"image_{o['nom']}"] = materiaux.pbr_materiau(f"MAT_{NOM}_{o['nom']}_image", textures={"couleur": im},
                                                          rugosite=ma["rugosite_image"])
    return mats


# ====================================================================== construction

def construire(mats, mats_meubles, mats_petits):
    """Salon d'A03 (même code) + objets d'A04 (même lib) + zones de clic. Renvoie (parties, petits, zones)."""
    parties = a01_salon.construire(mats)
    col = bpy.data.collections[COL]
    parties.update(meubles.construire(NOM, col, mats_meubles))
    petits = petits_objets.construire(NOM, col, mats_petits)
    zones = petits_objets.zones_clic(NOM, col)
    return parties, petits, zones


def sans_ao_noeuds(ns):
    """Nœuds sans AO : dalle de l'écran, couvercle fumé, images des affiches et des pochettes (posées par l'application) et
    modèles à « ao » false (rideaux)."""
    sp = maison.style_petits_objets()["modeles"]
    return {nn for nn, n in ns.items()
            if n["cle"] in ("dalle", "couvercle") or petits_objets.est_image(n) or not sp[n["objet"]["type"]].get("ao", True)}


def finaliser(parties, petits, zones):
    col = bpy.data.collections[COL]
    p = maison.piece(NOM)
    c = maison.camera_piece(NOM)
    print(f"CAMERA {NOM} : cible {tuple(round(v, 3) for v in c['cible'])} · azimut {c['azimut_deg']:g}° · élévation "
          f"{c['elevation_deg']:g}° · ortho_hauteur {c['ortho_hauteur']} m (inchangée : cadrage de la structure)")
    racine = outils.empty(f"{NOM}__racine", col, proprietes={
        "piece": NOM, "scene": NOM, "maison_version": maison.version(),
        "emprise": {"x": list(p["x"]), "y": list(p["y"])}}, affichage="ARROWS", taille=0.5)
    coupe.extras_led(parties["led"], NOM)
    parties["vitre"]["vitre"] = True
    vides = [outils.empty(f"{NOM}__camera_cible", col, c["cible"], proprietes=coupe.extras_camera(c))]
    for wp in maison.points_de_passage(NOM):
        print(f"WP {NOM} : {wp['nom']} · position (Blender) {wp['position']} · voisins {wp['voisins']}")
        extras = {"wp": wp["nom"], "voisins": list(wp["voisins"])}
        if wp.get("assise"):
            extras["assise"] = maison.extras_assise(NOM, wp["assise"])
            print(f"ASSISE {NOM} : wp {wp['nom']} · {extras['assise']}")
        regard = maison.extras_regard(wp)                        # A07b : point qui impose un regard
        if regard:
            extras.update(regard)
            print(f"WP {NOM} : {wp['nom']} · position (glTF) {tuple(round(v, 6) + 0.0 for v in maison.vers_gltf(*wp['position']))} · {regard}")
        vides.append(outils.empty(f"{NOM}__wp_{wp['nom']}", col, wp["position"], proprietes=extras,
                                  affichage="SINGLE_ARROW"))
    vides += coupe.lumieres_led(NOM, col)
    vides += zones
    for z in zones:
        print(f"ZONE {z.name} : cible {z['cible']} · meuble {z.get('meuble')} · objets {list(z['objets'])} · boîte "
              f"{tuple(round(v, 3) for v in z.bound_box[0])} -> {tuple(round(v, 3) for v in z.bound_box[6])}")
    tailles = dict(maison.tailles_ao())
    ms = maison.meubles(NOM)
    tailles.update({m["nom"]: m["ao_px"] for m in ms})
    sm = maison.style_meubles()
    sp = maison.style_petits_objets()
    a_cuire = {"statique": parties["statique"], "chapeau": parties["chapeau"], "fenetre": parties["fenetre"]}
    a_cuire.update({m["nom"]: parties[m["nom"]] for m in ms})
    repetitions = {m["nom"]: sm["repetition_m"] for m in ms if m["type"] != "tapis"}
    uv_existantes = tuple(m["nom"] for m in ms if m["type"] == "tapis")
    objets_meubles = [parties[m["nom"]] for m in ms]
    for m in ms:
        print(f"TRIANGLES {NOM} meuble {m['nom']} : {outils.triangles([parties[m['nom']]])} · AO {m['ao_px']} px")
    outils.compter_triangles(objets_meubles, sm["budget_triangles"], f"meubles {NOM} ({len(ms)})")
    for nn, o in petits.items():
        print(f"TRIANGLES {NOM} petit objet {nn} : {outils.triangles([o])}")
    outils.compter_triangles(list(petits.values()), sp["budget_triangles"], f"petits objets {NOM} ({len(petits)})")
    ns = petits_objets.noeuds(NOM)
    sans = sans_ao_noeuds(ns)
    sans_ao = [o for nn, o in petits.items() if nn in sans]
    avec_ao = [o for nn, o in petits.items() if nn not in sans]
    print(f"[uv] {NOM} petits objets sans AO : {', '.join(sorted(sans))}")
    ao_info = {}

    def ao_commune():
        ao = maison.style_meubles()["ao_petits_objets"]
        img, dens = petits_objets.cuire_ao_commune(NOM, avec_ao, col, [parties["vitre"]] + zones + sans_ao, AO_DOSSIER,
                                                   ao["taille_px"], cuisson.AO_DEFAUT)
        ao_info.update(dens)
        for o, d in sorted(dens.items()):
            print(f"[uv] {o} AO commune : densité médiane {d:.0f} px/m")

    coupe.cuire_et_exporter(NOM, dict(parties, **petits), racine, vides, col, a_cuire, tailles, AO_DOSSIER, BRUT,
                            BUDGET_STRUCTURE, roles_structure=a01_salon.ROLES_STRUCTURE,
                            masques=[parties["vitre"]] + zones + list(petits.values()),
                            repetitions=repetitions, uv_existantes=uv_existantes, avant_export=ao_commune)
    for o in objets_meubles + list(petits.values()):
        utilises = sorted({o.data.materials[f.material_index].name for f in o.data.polygons})
        print(f"MATERIAUX {o.name} : {', '.join(utilises)}")
    for nn, o in petits.items():
        if o.data.shape_keys:
            kb = o.data.shape_keys.key_blocks
            print(f"NOEUDS {o.name} : shape keys {[k.name for k in kb]} · poids {[round(k.value, 3) for k in kb[1:]]}"
                  f" · extras rideau {o.get('rideau')} etat_defaut {o.get('etat_defaut')} morph {o.get('morph')}"
                  f" jour {o.get('jour')} nuit {o.get('nuit')}")
    return {"racine": racine, "vides": vides, "camera": c, "a_cuire": a_cuire, "petits": petits, "ao_info": ao_info}


class Rideaux:
    """Le temps d'un rendu : rideaux dans l'état `etat` (poids du morph target à 1 si fermés), puis poids 0."""

    def __init__(self, petits, ferme):
        self.kb = [o.data.shape_keys.key_blocks[MORPH] for o in petits.values()
                   if o.data.shape_keys and MORPH in o.data.shape_keys.key_blocks]
        self.ferme = ferme

    def __enter__(self):
        for k in self.kb:
            k.value = 1.0 if self.ferme else 0.0
        bpy.context.view_layer.update()

    def __exit__(self, *a):
        for k in self.kb:
            k.value = 0.0
        bpy.context.view_layer.update()


class Damiers:
    """A11 : le temps d'un rendu, un damier numéroté (rang, coins repérables) sur chaque face de pochette, pour juger la
    lisibilité et le sens des UV. Après l'export : rien n'en reste dans le GLB."""

    def __init__(self, petits):
        self.faces = {o["rang"]: o for o in petits.values() if o.get("pochette")}

    @staticmethod
    def pixels(rang):
        import numpy as np
        n, px = DAMIER["cases"], DAMIER["px"]
        yy, xx = np.mgrid[0:px, 0:px]
        img = np.where((((xx * n // px) + (yy * n // px)) % 2 == 0)[..., None], np.array(DAMIER["couleurs"][rang - 1]),
                       DAMIER["clair"])
        c = px // 9                                              # chiffre de 3 × 5 carrés sur une plaque claire
        x0, y0 = (px - 3 * c) // 2, (px - 5 * c) // 2
        img[y0 - c // 2:y0 + 5 * c + c // 2, x0 - c // 2:x0 + 3 * c + c // 2] = DAMIER["fond_chiffre"]
        for j, ligne in enumerate(CHIFFRES[rang]):
            for i, plein in enumerate(ligne):
                if plein == "1":
                    img[y0 + j * c:y0 + (j + 1) * c, x0 + i * c:x0 + (i + 1) * c] = DAMIER["chiffre"]
        return img

    def __enter__(self):
        self.avant, self.mats, self.images = {}, [], []
        for rang, o in self.faces.items():
            chemin = os.path.join(AO_DOSSIER, f"damier_{rang}.png")
            coupe.ecrire_png(chemin, self.pixels(rang))
            img = bpy.data.images.load(chemin, check_existing=False)
            img.colorspace_settings.name = "sRGB"
            img.pack()
            os.remove(chemin)
            mat = materiaux.pbr_materiau(f"APERCU_damier_{rang}", textures={"couleur": img}, rugosite=0.7)
            self.avant[rang] = o.data.materials[0]
            o.data.materials[0] = mat
            self.mats.append(mat)
            self.images.append(img)

    def __exit__(self, *a):
        for rang, o in self.faces.items():
            o.data.materials[0] = self.avant[rang]
        for m in self.mats:
            bpy.data.materials.remove(m)
        for i in self.images:
            bpy.data.images.remove(i)


# ====================================================================== aperçus

def elements_plan(col):
    """Plan coté : passages entre meubles (≤ COTE_MAX_M, exception en orange), points de passage et graphe des
    trajets (ajouts d'A03 en magenta, aucun en A04), zones de clic (contour et nom de la cible), emprises des objets
    posés au sol (guitare, plante), contour au sol des rideaux fermés (les ouverts sont le maillage)."""
    barre, disque, etiquette = a02_salon.barre, a02_salon.disque, a02_salon.etiquette
    res = []
    exceptions = maison.exceptions_passage(NOM)
    obs = meubles.obstacles(NOM)
    for a, b, d in meubles.passages(NOM):
        if d > COTE_MAX_M:
            continue
        exc = frozenset((a, b)) in exceptions
        couleur = COULEUR_EXCEPTION if exc else "#B0102A"
        pa, pb = meubles.points_proches(obs[a], obs[b], fraction=0.75)
        res.append(barre(f"APERCU_cote_{a}_{b}", col, pa, pb, Z_PLAN, couleur, largeur=0.03))
        mx, my = (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2
        lg = max(math.hypot(pb[0] - pa[0], pb[1] - pa[1]), 1e-9)
        nx, ny = -(pb[1] - pa[1]) / lg, (pb[0] - pa[0]) / lg
        if nx < 0 or (abs(nx) < 1e-9 and ny < 0):
            nx, ny = -nx, -ny
        if exc:
            res += etiquette(f"APERCU_txt_cote_{a}_{b}", f"{d:.2f} m (exception)", col,
                             (mx + DECALAGE_EXCEPTION[0], my + DECALAGE_EXCEPTION[1], Z_PLAN + 0.02), 0.17, couleur)
        else:
            dx, dy = DECALAGE_COTE.get((a, b), (0.42 * nx, 0.2 * ny))
            res += etiquette(f"APERCU_txt_cote_{a}_{b}", f"{d:.2f} m", col,
                             (mx + dx, my + dy, Z_PLAN + 0.02), 0.2, couleur)
    for c, z in sorted(petits_objets.zones(NOM).items()):
        (x0, y0, _), (x1, y1, _) = z["boite"]
        coul = COULEURS_ZONES.get(c, "#444444")
        for i, (a, b) in enumerate((((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)))):
            res.append(barre(f"APERCU_zone_{c}_{i}", col, a, b, Z_PLAN + 0.005, coul, largeur=0.025))
        pos = {"manga": (x1 + 0.55, (y0 + y1) / 2), "musique": (x1 + 0.6, y0 + 0.2),
               "guitare": ((x0 + x1) / 2 + 0.25, y0 - 0.5), "jeux_video": ((x0 + x1) / 2, y0 - 0.2)}[c]
        res += etiquette(f"APERCU_txt_zone_{c}", f"clic : {c}", col, (pos[0], pos[1], Z_PLAN + 0.03), 0.16, coul)
    for k, (a, b) in petits_objets.emprises_sol(NOM).items():
        for i, (p, q) in enumerate((((a[0], a[1]), (b[0], a[1])), ((b[0], a[1]), (b[0], b[1])), ((b[0], b[1]), (a[0], b[1])),
                                    ((a[0], b[1]), (a[0], a[1])))):
            res.append(barre(f"APERCU_sol_{k}_{i}", col, p, q, Z_PLAN, COULEUR_SOL_A04, largeur=0.012))
    pl = petits_objets.boite(petits_objets.noeuds(NOM)["plante"]["monde"])
    res += etiquette("APERCU_txt_plante", "plante", col, ((pl[0][0] + pl[1][0]) / 2, pl[0][1] - 0.22, Z_PLAN + 0.02),
                     0.16, COULEUR_SOL_A04)
    # rideaux fermés : profil du bas de chaque pan (nappe : premiers sommets = rangée du bas)
    for q in petits_objets.noeuds(NOM, MORPH)["rideaux"]["monde"]:
        n = len(q["sommets"]) // 2
        bas = [v[:2] for v in q["sommets"][:n]]
        for i in range(n - 1):
            res.append(barre(f"APERCU_ferme_{q['cle']}_{i}", col, bas[i], bas[i + 1], Z_PLAN + 0.01, COULEUR_FERME,
                             largeur=0.02))
    f = next(o for o in maison.ouvertures(NOM) if o["nom"] == "fenetre_salon")
    res += etiquette("APERCU_txt_rideaux", "rideaux fermés (nuit)", col,
                     (maison.piece(NOM)["x"][0] + 0.75, f["centre"] + 0.55, Z_PLAN + 0.03), 0.14, COULEUR_FERME)
    a03 = {"sud_fauteuil", "guitare", "tele"}
    wps = {w["nom"]: w for w in maison.points_de_passage(NOM)}
    vus = set()
    decal = {"guitare": (0.55, 0.0), "sud_fauteuil": (0.0, -0.26), "tele": (0.42, 0.0)}
    for w in wps.values():
        coul = COULEUR_WP_A03 if w["nom"] in a03 else "#1F4E8C"
        res.append(disque(f"APERCU_wp_{w['nom']}", col, w["position"], Z_PLAN, 0.09, coul))
        dx, dy = decal.get(w["nom"], (0.0, -0.26))
        res += etiquette(f"APERCU_txt_wp_{w['nom']}", w["nom"], col,
                         (w["position"][0] + dx, w["position"][1] + dy, Z_PLAN + 0.02), 0.17,
                         "#8A1078" if w["nom"] in a03 else "#123A6B")
        for v in w["voisins"]:
            if (v, w["nom"]) in vus:
                continue
            vus.add((w["nom"], v))
            nouveau = w["nom"] in a03 or v in a03
            res.append(barre(f"APERCU_trajet_{w['nom']}_{v}", col, w["position"], wps[v]["position"], Z_PLAN - 0.01,
                             "#D46BC2" if nouveau else "#6F8FB8", largeur=0.02 if nouveau else 0.015))
    return res


def mesurer(fichier, ambiance, cam_c, nn, cles=None, etat=None):
    """Clarté et chroma OKLab d'un nœud (pièces `cles`) dans un aperçu de la caméra de la pièce : moyenne linéaire
    des pixels intérieurs aux points visibles (projection orthographique) ; `etat` : forme des rideaux."""
    import numpy as np
    px = coupe.lire_png_srgb(os.path.join(APERCUS, fichier))
    h, w = px.shape[:2]
    droite, haut = maison.axes_camera(cam_c["azimut_deg"], cam_c["elevation_deg"])
    H = cam_c["ortho_hauteur"]
    L = H * w / h
    pts = petits_objets.points_visibles(NOM, nn, cles, petits_objets.noeuds(NOM, etat),
                                        maison.style_petits_objets()["controle"]["pas_mesure"])
    touches = set()
    for p in pts:
        d = [p[i] - cam_c["cible"][i] for i in range(3)]
        u = sum(d[i] * droite[i] for i in range(3)) / L + 0.5
        v = 0.5 - sum(d[i] * haut[i] for i in range(3)) / H
        x, y = int(u * w), int(v * h)
        if 0 <= x < w and 0 <= y < h:
            touches.add((x, y))
    interieurs = sorted(q for q in touches
                        if all((q[0] + a, q[1] + b) in touches for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))))
    if not interieurs:
        print(f"MESURE {ambiance} {nn} ({fichier}) : aucun pixel visible depuis la caméra")
        return
    lin = pbr.srgb_vers_lineaire(np.array([px[y, x] for x, y in interieurs]))
    lab = pbr.lineaire_vers_oklab(lin.mean(axis=0))
    print(f"MESURE {ambiance} {nn}{' (' + etat + ')' if etat else ''} ({fichier}) : {len(interieurs)} pixels · OKLab "
          f"L {lab[0]:.3f} a {lab[1]:+.3f} b {lab[2]:+.3f} · chroma {math.hypot(lab[1], lab[2]):.3f}")


def apercus(parties, fin, mats):
    scene = bpy.context.scene
    outils.vider_collection(COL_APERCU)
    col = outils.collection(COL_APERCU)
    apercu.regler_rendu(scene, taille=TAILLE_APERCU)
    apercu.monde(scene)
    soleil_iso = apercu.soleil("APERCU_soleil_iso", col)
    soleil_haut = apercu.soleil("APERCU_soleil_haut", col, energie=3.5, rotation_deg=(30.0, 0.0, 35.0))
    cam_iso = apercu.camera("APERCU_camera_iso", col)
    cam_dessus = apercu.camera("APERCU_camera_dessus", col, apercu.ROTATION_DESSUS)
    coupe.ao_dans_couleur(list(fin["a_cuire"].values()) + list(fin["petits"].values()))
    p = maison.piece(NOM)
    (x0, x1), (y0, y1) = p["x"], p["y"]
    cx, cy = p["centre"]
    objets = list(parties.values()) + list(fin["petits"].values())
    humain = coupe.silhouette(f"APERCU_silhouette_{NOM}", col, (cx + 0.6, cy - 0.6, p["sol_z"]))
    lampes = coupe.lampes_led(fin, col)
    facteurs = maison.led_intensite(NOM)
    cam = maison.donnees()["camera_interieure"]
    ms = {m["nom"]: m for m in maison.meubles(NOM)}
    ns = petits_objets.noeuds(NOM)
    ns_ferme = petits_objets.noeuds(NOM, MORPH)

    def cadrage(fichier, noms, petits=(), autres=()):
        m = MARGE_COIN_M
        boites = [ms[n]["emprise"] for n in noms] + [petits_objets.boite(ns[k]["monde"]) for k in petits] + list(autres)
        boites += [petits_objets.boite(ns_ferme[k]["monde"]) for k in petits if k in ns_ferme]
        boites = [((a[0] - m, a[1] - m, a[2]), (b[0] + m, b[1] + m, b[2] + m)) for (a, b) in boites]
        xs = [c[0] for bx in boites for c in bx]
        ys = [c[1] for bx in boites for c in bx]
        centre = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        cg = maison.cadrage(maison.coins(boites), cam["azimut_deg"], cam["elevation_deg"], centre)
        cg.update({"azimut_deg": cam["azimut_deg"], "elevation_deg": cam["elevation_deg"]})
        print(f"APERCU {fichier} : {', '.join(list(noms) + list(petits))} · cible {tuple(round(v, 3) for v in cg['cible'])} "
              f"· ortho_hauteur {cg['ortho_hauteur']} m")
        coupe.camera_de(cam_iso, cg, TAILLE_GROS_PLAN)

    def gros_plan(fichier, noms, petits=(), chemin=None, autres=()):
        cadrage(fichier, noms, petits, autres)
        apercu.rendre(scene, cam_iso, chemin or os.path.join(APERCUS, fichier), objets + [soleil_iso] + lampes)

    # Vue de la pièce par sa caméra (cadre 16:9 de l'application), jour, rideaux ouverts.
    coupe.camera_de(cam_iso, fin["camera"], TAILLE_APERCU)
    with coupe.LedAmbiance(mats["led"], lampes, facteurs["jour"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "salon.png"), objets + [humain, soleil_iso] + lampes)
        apercu.regler_rendu(scene, taille=TAILLE_GROS_PLAN)
        gros_plan("coin_salon.png", ["meuble_vinyle", "fauteuil"], ["affiche_ouest", "pochettes", "platine", "guitare"])
        gros_plan("meuble_vinyle.png", ["meuble_vinyle"], ["vinyles", "platine"], autres=[POCHETTES_A10])
        # A11 : damiers numérotés sur les faces : gros plan, puis la vue d'ensemble à la taille réelle d'un écran 1080p.
        with Damiers(fin["petits"]):
            gros_plan("damiers.png", ["meuble_vinyle"], ["vinyles", "platine"], autres=[POCHETTES_A10])
            x, y, l, h = CADRE_ECRAN
            droite, haut = maison.axes_camera(fin["camera"]["azimut_deg"], fin["camera"]["elevation_deg"])
            m_px = fin["camera"]["ortho_hauteur"] / TAILLE_ECRAN[1]              # mètres par pixel de la vue d'ensemble
            du, dv = (x + l / 2 - TAILLE_ECRAN[0] / 2) * m_px, (TAILLE_ECRAN[1] / 2 - y - h / 2) * m_px
            cible = tuple(c + du * d + dv * e for c, d, e in zip(fin["camera"]["cible"], droite, haut))
            apercu.regler_rendu(scene, taille=(l, h))
            coupe.camera_de(cam_iso, dict(fin["camera"], cible=cible, ortho_hauteur=h * m_px), (l, h))
            apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "damiers_ensemble.png"), objets + [soleil_iso] + lampes)
        apercu.regler_rendu(scene, taille=TAILLE_GROS_PLAN)
        # Fenêtre : rideaux ouverts et fermés, même cadrage, côte à côte (jour : la couleur du lin se lit).
        ouvert = os.path.join(AO_DOSSIER, "fenetre_ouvert.png")
        ferme = os.path.join(AO_DOSSIER, "fenetre_ferme.png")
        gros_plan("fenetre.png (ouverts)", ["meuble_vinyle", "bibliotheque"], ["rideaux", "tringle"], ouvert)
        with Rideaux(fin["petits"], True):
            apercu.rendre(scene, cam_iso, ferme, objets + [soleil_iso] + lampes)
        apercu.regler_rendu(scene, taille=TAILLE_APERCU)
    coupe.cote_a_cote(os.path.join(APERCUS, "fenetre.png"), ouvert, ferme)
    for f in (ouvert, ferme):
        os.remove(f)

    # Plan coté : vue de dessus, rideaux ouverts (maillage) et fermés (contour), plante, passages, wp, zones.
    textes = [coupe.texte(f"APERCU_txt_{NOM}", f"{NOM.upper()}\n{p['largeur']:g} x {p['profondeur']:g} m", col,
                          (cx + 1.6, cy - 2.4, Z_PLAN + 0.01), taille=0.3)]
    for o in maison.ouvertures(NOM):
        if o["mur"] == "ouest":
            pos, rot = (x0 - 0.75, o["centre"], 0.02), 90.0
        else:
            pos, rot = (o["centre"], y1 + 0.75, 0.02), 0.0
        textes.append(coupe.texte(f"APERCU_txt_{o['nom']}", o["nom"].replace("_", " "), col, pos, taille=0.2,
                                  rotation_z=rot, couleur="#1F4E8C"))
    textes.append(coupe.fleche_camera(f"APERCU_fleche_{NOM}", col, (x1 + 0.6, y0 - 0.6, 0.02), cam["azimut_deg"]))
    textes.append(coupe.texte(f"APERCU_txt_camera_{NOM}", "camera", col, (x1 + 0.6, y0 - 1.15, 0.02), taille=0.22,
                              couleur="#D0364B"))
    textes.append(coupe.texte(f"APERCU_txt_nord_{NOM}", "N ^", col, (x0 - 0.7, y1 + 0.75, 0.02), taille=0.3))
    cotes = elements_plan(col)
    for o in textes + cotes:
        o.visible_shadow = False
    apercu.cadrer(cam_dessus, [o for o in objets if o.type == "MESH"] + textes, taille=TAILLE_APERCU)
    apercu.rendre(scene, cam_dessus, os.path.join(APERCUS, f"plan_{NOM}.png"), objets + textes + cotes + [soleil_haut])

    # Nuit : seulement la LED, monde sombre, rideaux fermés.
    coupe.camera_de(cam_iso, fin["camera"], TAILLE_APERCU)
    apercu.monde(scene, ciel="#0B0F1C", ambiance="#0B0F1C", force=0.02)
    with coupe.LedAmbiance(mats["led"], lampes, facteurs["nuit"]), Rideaux(fin["petits"], True):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "salon_nuit.png"), objets + [humain] + lampes)
    apercu.monde(scene)

    # Comparaisons : aperçus d'A10 (archive figée, mêmes caméras, même jour) à gauche, d'A11 à droite.
    for sortie, vue in (("comparaison.png", "salon.png"), ("comparaison_meuble.png", "meuble_vinyle.png")):
        avant = os.path.join(AVANT, vue)
        if not os.path.exists(avant):
            erreur(f"{avant} absent : archive des aperçus d'A10 (versionnée)")
        coupe.cote_a_cote(os.path.join(APERCUS, sortie), avant, os.path.join(APERCUS, vue))

    mesurer("salon.png", "jour", fin["camera"], "guitare", ["corps"])
    mesurer("salon_nuit.png", "nuit", fin["camera"], "guitare", ["corps"], MORPH)
    mesurer("salon.png", "jour", fin["camera"], "rideaux")
    mesurer("salon_nuit.png", "nuit", fin["camera"], "rideaux", None, MORPH)
    mesurer("salon.png", "jour", fin["camera"], "plante", [q["cle"] for q in ns["plante"]["parties"]
                                                           if q["mat"].startswith("feuille")])


# ====================================================================== principal

def main():
    print(f"[a04] Blender {bpy.app.version_string} · maison.json version {maison.version()}")
    if maison.version() != 2:
        erreur(f"maison.json version {maison.version()} (2 attendue)")
    outils.nouvelle_scene()
    for c in (COL, COL_APERCU, a01_salon.COL_OUTILS):
        outils.vider_collection(c)
    lignes, ok = maison.controler(NOM)
    lignes2, ok2 = maison.controler_finitions(NOM)
    lignes3, ok3 = meubles.controler(NOM)
    lignes4, ok4 = petits_objets.controler(NOM)
    for ligne in lignes + lignes2:
        print(f"CONTROLE {NOM} : {ligne}")
    for ligne in lignes3:
        print(f"MEUBLES {NOM} : {ligne}")
    for ligne in lignes4:
        print(f"OBJETS {NOM} : {ligne}")
    for ligne in petits_objets.lignes_visibilite(NOM):
        print(f"VISIBILITE {NOM} : {ligne}")
    if not (ok and ok2 and ok3 and ok4):
        erreur("contrôles géométriques du salon et de ses objets")

    os.makedirs(AO_DOSSIER, exist_ok=True)
    mats = a01_salon.creer_materiaux()
    mats_meubles = a02_salon.creer_materiaux_meubles()
    mats_petits = creer_materiaux_petits()
    parties, petits, zones = construire(mats, mats_meubles, mats_petits)
    sig1 = coupe.signature({NOM: dict(parties, **petits, **{z.name: z for z in zones})})
    parties, petits, zones = construire(mats, mats_meubles, mats_petits)     # vidée puis reconstruite
    sig2 = coupe.signature({NOM: dict(parties, **petits, **{z.name: z for z in zones})})
    print(f"IDEMPOTENCE : 1re construction {sig1[0]} ({sig1[1]} objets, {sum(sig1[2].values())} triangles)"
          f" · 2e {sig2[0]} ({sig2[1]} objets, {sum(sig2[2].values())} triangles) -> "
          + ("identiques" if sig1 == sig2 else "DIFFÉRENTES"))
    if sig1 != sig2:
        erreur("construction non idempotente")
    for role, o in dict(parties, **petits).items():
        print(f"TRIANGLES {NOM} {role} : {outils.triangles([o])}")

    fin = finaliser(parties, petits, zones)
    apercus(parties, fin, mats)
    outils.sauvegarder(BLEND)
    print("[a04] terminé")


if __name__ == "__main__":
    main()
