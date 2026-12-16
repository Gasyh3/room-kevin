"""A03 — objets des hobbys du salon, ceux qu'on clique : guitare électrique et son support, écran plat et console
(avec une manette), platine et vinyles, mangas. Aucun rideau, aucune affiche, aucune déco (A04), aucun personnage.

Le salon meublé d'A02b est reconstruit tel quel (a01_salon.construire puis meubles.construire : même code, mêmes
gros meubles), puis les petits objets sont posés par lib/petits_objets.py d'après maison.json
(style_petits_objets, pieces[salon].petits_objets) ; zones de clic recalculées (manga et musique agrandies pour
englober les objets, guitare et jeux_video nouvelles). Cuisson : structure et meubles comme en A02b (petits objets
masqués : leurs AO propres sont celles d'A02b), puis UNE AO commune de 512 px pour tous les petits objets
(CONVENTIONS §7). Export dans salon.glb.

Produit (chemins relatifs à assets-3d/) :
  blend/a03_salon.blend                   scène de travail (non versionnée)
  blend/ao_a03/*.png                      AO cuites et atlas des petits objets (non versionnés, embarqués dans le GLB)
  export/brut/salon.glb                   export brut ; optimisé par reconstruire.sh -> export/salon.glb
  apercus/a03/salon.png, salon_nuit.png, plan_salon.png, coin_salon.png, coin_tele.png, objets.png, comparaison.png

Retiré de la chaîne depuis A04 : main() s'arrête en erreur ; module importé par a04_salon.py (constantes
d'aperçu), apercus/a03 est une archive figée.

Lancement (avant A04 ; voir reconstruire.sh et CONVENTIONS §1), depuis la racine du dépôt, APRÈS a01_salon (comparaison.png
reprend apercus/a02b/salon.png, archive figée d'A02b depuis A03) :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/a03_salon.py

Nœuds (contrat v2, CONVENTIONS §5) : ceux d'A02b, plus un nœud par petit objet (salon__guitare,
__support_guitare, __tele, __ecran (dalle, UV 0-1, sans AO), __console, __manette, __platine,
__platine_couvercle (fumé, alpha blend, extra vitre), __vinyles, __mangas : extras petit_objet, objet, type,
dimensions, support, zone_clic) ; points de passage __wp_sud_fauteuil, __wp_guitare, __wp_tele ; zones de clic
__zone_clic_manga, __zone_clic_musique, __zone_clic_guitare, __zone_clic_jeux_video (extras cliquable, cible,
meuble s'il y en a un, objets).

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
BLEND = os.path.join(ASSETS, "blend", "a03_salon.blend")
AO_DOSSIER = os.path.join(ASSETS, "blend", "ao_a03")
BRUT = os.path.join(ASSETS, "export", "brut", f"{NOM}.glb")
APERCUS = os.path.join(ASSETS, "apercus", "a03")
APERCU_A02B = os.path.join(ASSETS, "apercus", "a02b", "salon.png")   # salon d'A02b (archive), même caméra, jour

BUDGET_STRUCTURE = a01_salon.BUDGET_STRUCTURE
TAILLE_APERCU = a01_salon.TAILLE_APERCU
TAILLE_GROS_PLAN = a01_salon.TAILLE_GROS_PLAN
MARGE_COIN_M = 0.3                                   # gros plans : boîtes agrandies de 30 cm
COTE_MAX_M = a02_salon.COTE_MAX_M
Z_PLAN = a02_salon.Z_PLAN
COULEUR_EXCEPTION = a02_salon.COULEUR_EXCEPTION
DECALAGE_EXCEPTION = a02_salon.DECALAGE_EXCEPTION
COULEURS_ZONES = {"manga": "#7B3FA0", "musique": "#C2410C", "guitare": "#2E7D4F", "jeux_video": "#0E6BA8"}
COULEUR_WP_A03 = "#B5179E"                           # plan : points de passage ajoutés en A03
ECART_PLANCHE_M = 0.25                               # objets.png : écart entre deux objets
FOND_PLANCHE = "#C9C9C9"                             # objets.png : fond neutre
ELEVATION_PLANCHE = 30.0                             # objets.png : même élévation que la caméra du jeu
FORCE_PLANCHE = 1.2                                 # objets.png : ambiance plus forte (objets seuls, sans murs qui renvoient la lumière)
COL = a01_salon.COL
COL_APERCU = "APERCU_A03"
COL_PLANCHE = "APERCU_A03_PLANCHE"
erreur = outils.erreur


# ====================================================================== matériaux

def creer_materiaux_petits():
    """Aplats par matériau (couleur et rugosité de maison.json, métal 0), atlas commun (tranches des mangas et des
    pochettes, PNG écrit dans blend/ao_a03 puis relu), dalle noire brillante, couvercle fumé en alpha blend."""
    sp = maison.style_petits_objets()["materiaux"]
    chemin = os.path.join(AO_DOSSIER, f"{NOM}_petits_objets_atlas.png")
    coupe.ecrire_png(chemin, petits_objets.pixels_atlas(NOM))
    img = bpy.data.images.load(chemin, check_existing=False)
    img.name = f"{NOM}_petits_objets_atlas"
    img.colorspace_settings.name = "sRGB"
    mats = {}
    for k, v in sp.items():
        if k == "atlas":
            mats[k] = materiaux.pbr_materiau("MAT_petits_objets_atlas", textures={"couleur": img}, rugosite=v["rugosite"])
        elif k == "couvercle":
            mats[k] = materiaux.materiau_vitre("MAT_couvercle", v["couleur"], v["alpha"], v["rugosite"])
        else:
            mats[k] = materiaux.pbr_materiau(f"MAT_{k}", couleur=v["couleur"], rugosite=v["rugosite"])
    return mats


# ====================================================================== construction

def construire(mats, mats_meubles, mats_petits):
    """Salon d'A02b (même code) + un objet par nœud de petit objet + zones de clic. Renvoie (parties, petits, zones)."""
    parties = a01_salon.construire(mats)
    col = bpy.data.collections[COL]
    parties.update(meubles.construire(NOM, col, mats_meubles))
    petits = petits_objets.construire(NOM, col, mats_petits)
    zones = petits_objets.zones_clic(NOM, col)
    return parties, petits, zones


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
    sans_ao = [o for nn, o in petits.items() if ns[nn]["cle"] in ("dalle", "couvercle")]
    avec_ao = [o for o in petits.values() if o not in sans_ao]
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
    return {"racine": racine, "vides": vides, "camera": c, "a_cuire": a_cuire, "petits": petits, "ao_info": ao_info}


# ====================================================================== aperçus

def elements_plan(col):
    """Plan coté : passages entre meubles (≤ COTE_MAX_M, exception en orange), points de passage et graphe des
    trajets (ajouts d'A03 en magenta), zones de clic (contour de couleur et nom de la cible), emprise de la guitare."""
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
            res += etiquette(f"APERCU_txt_cote_{a}_{b}", f"{d:.2f} m", col,
                             (mx + 0.42 * nx, my + 0.2 * ny, Z_PLAN + 0.02), 0.2, couleur)
    # zones de clic : contour au sol de la boîte, nom de la cible
    for c, z in sorted(petits_objets.zones(NOM).items()):
        (x0, y0, _), (x1, y1, _) = z["boite"]
        coul = COULEURS_ZONES.get(c, "#444444")
        for i, (a, b) in enumerate((((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)))):
            res.append(barre(f"APERCU_zone_{c}_{i}", col, a, b, Z_PLAN + 0.005, coul, largeur=0.025))
        pos = {"manga": (x1 + 0.55, (y0 + y1) / 2), "musique": (x1 + 0.75, y1 + 0.15),
               "guitare": ((x0 + x1) / 2 + 0.25, y0 - 0.5), "jeux_video": ((x0 + x1) / 2, y0 - 0.2)}[c]
        res += etiquette(f"APERCU_txt_zone_{c}", f"clic : {c}", col, (pos[0], pos[1], Z_PLAN + 0.03), 0.16, coul)
    # emprise des objets posés au sol (guitare et support)
    for k, (a, b) in petits_objets.emprises_sol(NOM).items():
        for i, (p, q) in enumerate((((a[0], a[1]), (b[0], a[1])), ((b[0], a[1]), (b[0], b[1])), ((b[0], b[1]), (a[0], b[1])),
                                    ((a[0], b[1]), (a[0], a[1])))):
            res.append(barre(f"APERCU_sol_{k}_{i}", col, p, q, Z_PLAN, "#1E6B3C", largeur=0.012))
    # points de passage et graphe des trajets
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


def planche(col_planche, petits, soleil):
    """objets.png : objets seuls, fond neutre, même échelle, chacun tourné face à la caméra (même azimut et même
    élévation que la caméra du jeu), rangés le long de l'horizontale de l'image."""
    ns = petits_objets.noeuds(NOM)
    groupes = {}
    for nn, n in ns.items():
        groupes.setdefault(n["objet"]["nom"], []).append(nn)
    cam = maison.donnees()["camera_interieure"]
    a = math.radians(cam["azimut_deg"])
    droite = (math.cos(a), math.sin(a))
    copies, textes, x = [], [], 0.0
    for objet, noms in groupes.items():
        lo, hi = petits_objets.boite([q for nn in noms for q in ns[nn]["parties"]])
        larg = math.hypot(hi[0] - lo[0], hi[1] - lo[1])
        cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        x += larg / 2
        centre = (x * droite[0], x * droite[1])
        for nn in noms:
            src = petits[nn]
            o = src.copy()                      # même maillage, mêmes matériaux
            col_planche.objects.link(o)
            o.parent = None
            o.rotation_euler = (0.0, 0.0, a)
            ca, sa = math.cos(a), math.sin(a)
            o.location = (centre[0] - (cx * ca - cy * sa), centre[1] - (cx * sa + cy * ca), -lo[2])
            copies.append(o)
        textes.append(coupe.texte(f"APERCU_txt_planche_{objet}", objet, col_planche,
                                  (centre[0] + 0.25 * droite[1], centre[1] - 0.25 * droite[0], 0.0), taille=0.07,
                                  rotation_z=cam["azimut_deg"], couleur="#2B2B2B"))
        x += larg / 2 + ECART_PLANCHE_M
    cam_p = apercu.camera("APERCU_camera_planche", col_planche, (90.0 - ELEVATION_PLANCHE, 0.0, cam["azimut_deg"]))
    apercu.cadrer(cam_p, copies + textes, taille=TAILLE_APERCU)
    scene = bpy.context.scene
    apercu.monde(scene, ciel=FOND_PLANCHE, ambiance="#E8EEF5", force=FORCE_PLANCHE)
    apercu.rendre(scene, cam_p, os.path.join(APERCUS, "objets.png"), copies + textes + [soleil])
    apercu.monde(scene)


def mesurer_guitare(fichier, ambiance, cam_c):
    """Clarté et chroma OKLab du corps de la guitare dans un aperçu de la caméra de la pièce : moyenne linéaire des
    pixels aux points visibles du corps (projection orthographique)."""
    import numpy as np
    px = coupe.lire_png_srgb(os.path.join(APERCUS, fichier))
    h, w = px.shape[:2]
    droite, haut = maison.axes_camera(cam_c["azimut_deg"], cam_c["elevation_deg"])
    H = cam_c["ortho_hauteur"]
    L = H * w / h
    pts = petits_objets.points_visibles(NOM, "guitare", ["corps"])
    touches = set()
    for p in pts:
        d = [p[i] - cam_c["cible"][i] for i in range(3)]
        u = sum(d[i] * droite[i] for i in range(3)) / L + 0.5
        v = 0.5 - sum(d[i] * haut[i] for i in range(3)) / H
        x, y = int(u * w), int(v * h)
        if 0 <= x < w and 0 <= y < h:
            touches.add((x, y))
    # pixels intérieurs seulement (les quatre voisins aussi sur le corps visible) : pas de bord mêlé au fond
    interieurs = sorted(q for q in touches
                        if all((q[0] + a, q[1] + b) in touches for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))))
    vals = [px[y, x] for x, y in interieurs]
    lin = pbr.srgb_vers_lineaire(np.array(vals))
    lab = pbr.lineaire_vers_oklab(lin.mean(axis=0))
    print(f"MESURE {ambiance} guitare (corps, {fichier}) : {len(vals)} pixels · OKLab L {lab[0]:.3f} a {lab[1]:+.3f} "
          f"b {lab[2]:+.3f} · chroma {math.hypot(lab[1], lab[2]):.3f}")


def apercus(parties, fin, mats):
    scene = bpy.context.scene
    outils.vider_collection(COL_APERCU)
    outils.vider_collection(COL_PLANCHE)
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

    def gros_plan(fichier, noms, petits=()):
        m = MARGE_COIN_M
        boites = [ms[n]["emprise"] for n in noms] + [petits_objets.boite(ns[k]["monde"]) for k in petits]
        boites = [((a[0] - m, a[1] - m, a[2]), (b[0] + m, b[1] + m, b[2] + m)) for (a, b) in boites]
        xs = [c[0] for bx in boites for c in bx]
        ys = [c[1] for bx in boites for c in bx]
        centre = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        cg = maison.cadrage(maison.coins(boites), cam["azimut_deg"], cam["elevation_deg"], centre)
        cg.update({"azimut_deg": cam["azimut_deg"], "elevation_deg": cam["elevation_deg"]})
        print(f"APERCU {fichier} : {', '.join(list(noms) + list(petits))} · cible {tuple(round(v, 3) for v in cg['cible'])} "
              f"· ortho_hauteur {cg['ortho_hauteur']} m")
        coupe.camera_de(cam_iso, cg, TAILLE_GROS_PLAN)
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, fichier), objets + [soleil_iso] + lampes)

    # Vue de la pièce par sa caméra (cadre 16:9 de l'application), jour.
    coupe.camera_de(cam_iso, fin["camera"], TAILLE_APERCU)
    with coupe.LedAmbiance(mats["led"], lampes, facteurs["jour"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "salon.png"), objets + [humain, soleil_iso] + lampes)
        apercu.regler_rendu(scene, taille=TAILLE_GROS_PLAN)
        gros_plan("coin_salon.png", ["bibliotheque", "meuble_vinyle", "fauteuil"],
                  ["guitare", "support_guitare", "platine", "mangas"])
        gros_plan("coin_tele.png", ["meuble_tele"], ["tele", "console", "manette"])
        apercu.regler_rendu(scene, taille=TAILLE_APERCU)

    # Plan coté : vue de dessus, passages, points de passage et graphe des trajets, zones de clic.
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

    # Nuit : seulement la LED, monde sombre.
    coupe.camera_de(cam_iso, fin["camera"], TAILLE_APERCU)
    apercu.monde(scene, ciel="#0B0F1C", ambiance="#0B0F1C", force=0.02)
    with coupe.LedAmbiance(mats["led"], lampes, facteurs["nuit"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "salon_nuit.png"), objets + [humain] + lampes)
    apercu.monde(scene)

    # Planche des objets seuls.
    col_planche = outils.collection(COL_PLANCHE)
    planche(col_planche, fin["petits"], soleil_iso)

    # Comparaison : salon d'A02b (archive figée, même caméra, même jour) et salon d'A03.
    if not os.path.exists(APERCU_A02B):
        erreur(f"{APERCU_A02B} absent : archive des aperçus d'A02b (versionnée)")
    coupe.cote_a_cote(os.path.join(APERCUS, "comparaison.png"), APERCU_A02B, os.path.join(APERCUS, "salon.png"))

    mesurer_guitare("salon.png", "jour", fin["camera"])
    mesurer_guitare("salon_nuit.png", "nuit", fin["camera"])


# ====================================================================== principal

def main():
    print(f"[a03] Blender {bpy.app.version_string} · maison.json version {maison.version()}")
    erreur("a03_salon.py est retiré de la chaîne depuis A04 (module importé par a04_salon.py) : lancer a04_salon.py")
    if maison.version() != 2:
        erreur(f"maison.json version {maison.version()} (2 attendue)")
    outils.nouvelle_scene()
    for c in (COL, COL_APERCU, COL_PLANCHE, a01_salon.COL_OUTILS):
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
    print("[a03] terminé")


if __name__ == "__main__":
    main()
