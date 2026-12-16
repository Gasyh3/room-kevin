"""A02 — gros meubles du salon : canapé, fauteuil, tapis, bibliothèque, meuble vinyle, meuble télé bas. Aucun
petit objet (A03), aucun personnage.

Depuis A03 : retiré de la chaîne (reconstruire.sh). a03_salon.py produit export/brut/salon.glb et importe ce module
(matériaux des meubles, éléments du plan) ; apercus/a02b/ est une archive figée. Lancé seul, main() s'arrête en
erreur (il écraserait l'archive et le salon d'A03).

Le salon d'A01 est reconstruit tel quel (a01_salon.creer_materiaux et a01_salon.construire : même code), puis les
meubles sont posés par lib/meubles.py d'après maison.json (style_meubles, pieces[salon].meubles) ; tout est cuit
ensemble (les meubles ombrent le sol et les murs dans l'AO de __statique) et exporté dans salon.glb.

Produit (chemins relatifs à assets-3d/) :
  blend/a02_salon.blend                   scène de travail (non versionnée)
  blend/textures/{bois_meuble,tissu,tapis_salon}/   textures des meubles (cache, non versionné)
  blend/ao_a02/*.png                      AO cuites (non versionnées, embarquées dans le GLB)
  export/brut/salon.glb                   export brut ; optimisé par reconstruire.sh -> export/salon.glb
  apercus/a02b/salon.png, salon_nuit.png, plan_salon.png, coin_salon.png, coin_tele.png, comparaison.png
  (depuis A02b ; apercus/a02/ est l'archive figée d'A02, plus produite : le salon d'A02 n'existe plus dans le
  code, comme apercus/a00/)

Lancement (voir reconstruire.sh et CONVENTIONS §1), depuis la racine du dépôt, APRÈS a01_salon (comparaison.png
reprend apercus/a02/salon.png, archive figée d'A02) :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/a02_salon.py

Nœuds (contrat v2, CONVENTIONS §5) : ceux d'A01 (salon__racine, __statique, __chapeau, __led, __fenetre,
__vitre, __camera_cible, __lumiere_led_nord, __lumiere_led_ouest), les meubles (salon__canape, __fauteuil,
__tapis, __bibliotheque, __meuble_vinyle, __meuble_tele : un nœud par meuble, extras meuble, type,
dimensions), les points de passage (__wp_apparition, __wp_fond, __wp_fenetre, __wp_fauteuil, __wp_canape) et
les zones de clic (__zone_clic_manga sur la bibliothèque, __zone_clic_musique sur le meuble vinyle).
A02b : __wp_fauteuil et __wp_canape portent l'extra `assise` (pose assise, maison.extras_assise).

Idempotent : repart d'une scène vide ; le salon meublé est construit deux fois de suite et comparé (ligne
IDEMPOTENCE). Les seules valeurs du script sont celles des aperçus (cadrages, cotes, étiquettes).
"""

import math
import os
import sys

import bpy

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "lib"))

import a01_salon  # noqa: E402
import apercu  # noqa: E402
import coupe  # noqa: E402
import maison  # noqa: E402
import materiaux  # noqa: E402
import meubles  # noqa: E402
import outils  # noqa: E402

NOM = "salon"
ASSETS = os.path.dirname(ICI)
BLEND = os.path.join(ASSETS, "blend", "a02_salon.blend")
AO_DOSSIER = os.path.join(ASSETS, "blend", "ao_a02")
BRUT = os.path.join(ASSETS, "export", "brut", f"{NOM}.glb")
APERCUS = os.path.join(ASSETS, "apercus", "a02b")
APERCU_A02 = os.path.join(ASSETS, "apercus", "a02", "salon.png")   # salon d'A02 (archive), même caméra, jour

BUDGET_STRUCTURE = a01_salon.BUDGET_STRUCTURE
TAILLE_APERCU = a01_salon.TAILLE_APERCU
TAILLE_GROS_PLAN = a01_salon.TAILLE_GROS_PLAN        # 1024 × 576 (en 1280 × 720, détail > 600 Ko)
MARGE_COIN_M = 0.3                                   # gros plans des coins : boîtes agrandies de 30 cm
COTE_MAX_M = 2.15                                    # plan : passages cotés jusqu'à cette distance
Z_PLAN = 2.0                                         # plan : cotes et points dessinés au-dessus des meubles
COULEUR_EXCEPTION = "#E07B00"                        # plan : passage déclaré en exception (A02b)
DECALAGE_EXCEPTION = (0.8, 0.75)                     # plan : étiquette de l'exception, au nord-est de la cote (hors du mur)
COL = a01_salon.COL
COL_APERCU = "APERCU_A02"
erreur = outils.erreur


# ====================================================================== matériaux

def creer_materiaux_meubles():
    """Bois et tissu (textures répétables de 1,5 m en 512 px), tapis (image propre), livres (couleurs unies)."""
    sm = maison.style_meubles()["materiaux"]
    tapis = next(m for m in maison.meubles(NOM) if m["type"] == "tapis")
    nom_tapis = materiaux.reglage_tapis(f"tapis_{NOM}", tapis["dimensions"])
    mats = {
        "bois": materiaux.pbr_materiau("MAT_bois_meuble", textures=materiaux.textures("bois_meuble"),
                                       rugosite=sm["bois_meuble"]["rugosite"]),
        "tissu": materiaux.pbr_materiau("MAT_tissu", textures=materiaux.textures("tissu"),
                                        rugosite=sm["tissu"]["rugosite"]),
        "tapis": materiaux.pbr_materiau(f"MAT_{nom_tapis}", textures=materiaux.textures(nom_tapis),
                                        rugosite=sm["tapis"]["rugosite"]),
    }
    for i, c in enumerate(sm["livres"]["couleurs"]):
        mats[f"livre_{i}"] = materiaux.pbr_materiau(f"MAT_livre_{i}", couleur=c, rugosite=sm["livres"]["rugosite"])
    return mats


# ====================================================================== construction

def construire(mats, mats_meubles):
    """Salon d'A01 (même code) + un objet par meuble + zones de clic. Renvoie (parties, zones)."""
    parties = a01_salon.construire(mats)
    col = bpy.data.collections[COL]
    objets = meubles.construire(NOM, col, mats_meubles)
    zones = meubles.zones_clic(NOM, col)
    parties.update(objets)
    return parties, zones


def roles_meubles():
    return [m["nom"] for m in maison.meubles(NOM)]


def finaliser(parties, zones):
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
        if wp.get("assise"):                    # A02b : pose assise tirée du siège (maison.json)
            extras["assise"] = maison.extras_assise(NOM, wp["assise"])
            print(f"ASSISE {NOM} : wp {wp['nom']} · {extras['assise']}")
        vides.append(outils.empty(f"{NOM}__wp_{wp['nom']}", col, wp["position"], proprietes=extras,
                                  affichage="SINGLE_ARROW"))
    vides += coupe.lumieres_led(NOM, col)
    vides += zones
    for z in zones:
        print(f"ZONE {z.name} : cible {z['cible']} · meuble {z['meuble']} · boîte "
              f"{tuple(round(v, 3) for v in z.bound_box[0])} -> {tuple(round(v, 3) for v in z.bound_box[6])}")
    tailles = dict(maison.tailles_ao())
    ms = maison.meubles(NOM)
    tailles.update({m["nom"]: m["ao_px"] for m in ms})
    sm = maison.style_meubles()
    a_cuire = {"statique": parties["statique"], "chapeau": parties["chapeau"], "fenetre": parties["fenetre"]}
    a_cuire.update({m["nom"]: parties[m["nom"]] for m in ms})
    repetitions = {m["nom"]: sm["repetition_m"] for m in ms if m["type"] != "tapis"}
    uv_existantes = tuple(m["nom"] for m in ms if m["type"] == "tapis")
    objets_meubles = [parties[m["nom"]] for m in ms]
    for m in ms:
        print(f"TRIANGLES {NOM} meuble {m['nom']} : {outils.triangles([parties[m['nom']]])} · AO {m['ao_px']} px")
    outils.compter_triangles(objets_meubles, sm["budget_triangles"], f"meubles {NOM} ({len(ms)})")
    coupe.cuire_et_exporter(NOM, parties, racine, vides, col, a_cuire, tailles, AO_DOSSIER, BRUT, BUDGET_STRUCTURE,
                            roles_structure=a01_salon.ROLES_STRUCTURE, masques=[parties["vitre"]] + zones,
                            repetitions=repetitions, uv_existantes=uv_existantes)
    for m in ms:
        o = parties[m["nom"]]
        utilises = sorted({o.data.materials[f.material_index].name for f in o.data.polygons})
        print(f"MATERIAUX {o.name} : {', '.join(utilises)}")
    return {"racine": racine, "vides": vides, "camera": c, "a_cuire": a_cuire}


# ====================================================================== aperçus

def barre(nom, col, a, b, z, couleur, largeur=0.025):
    """Trait horizontal de `a` à `b` (x, y) à l'altitude z (plan) : boîte fine, matériau d'aperçu."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    long = math.hypot(dx, dy)
    me = bpy.data.meshes.new(nom)
    h = largeur / 2
    me.from_pydata([(0, -h, 0), (long, -h, 0), (long, h, 0), (0, h, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new(nom, me)
    o.location = (a[0], a[1], z)
    o.rotation_euler = (0, 0, math.atan2(dy, dx))
    me.materials.append(coupe.materiau_apercu(f"APERCU_trait_{couleur[1:]}", couleur))
    col.objects.link(o)
    return o


def disque(nom, col, centre, z, rayon, couleur):
    me = bpy.data.meshes.new(nom)
    n = 24
    me.from_pydata([(rayon * math.cos(2 * math.pi * i / n), rayon * math.sin(2 * math.pi * i / n), 0)
                    for i in range(n)], [], [list(range(n))])
    o = bpy.data.objects.new(nom, me)
    o.location = (centre[0], centre[1], z)
    me.materials.append(coupe.materiau_apercu(f"APERCU_trait_{couleur[1:]}", couleur))
    col.objects.link(o)
    return o


def etiquette(nom, corps, col, position, taille, couleur):
    """Texte à plat sur une plaque claire (lisible sur le parquet comme sur le tapis)."""
    t = coupe.texte(nom, corps, col, position, taille=taille, couleur=couleur)
    bpy.context.view_layer.update()
    lx, ly = t.dimensions.x + 0.08, t.dimensions.y + 0.06
    me = bpy.data.meshes.new(f"{nom}_plaque")
    me.from_pydata([(-lx / 2, -ly / 2, 0), (lx / 2, -ly / 2, 0), (lx / 2, ly / 2, 0), (-lx / 2, ly / 2, 0)], [],
                   [(0, 1, 2, 3)])
    pl = bpy.data.objects.new(f"{nom}_plaque", me)
    pl.location = (position[0], position[1], position[2] - 0.005)
    me.materials.append(coupe.materiau_apercu("APERCU_plaque", "#F4EFE6"))
    col.objects.link(pl)
    return [t, pl]


def elements_plan(col):
    """Plan coté : passages entre meubles (≤ COTE_MAX_M), points de passage et trajets, place de la guitare,
    zone devant la fenêtre ; textes à plat."""
    res = []
    exceptions = maison.exceptions_passage(NOM)
    for a, b, d in meubles.passages(NOM):
        if d > COTE_MAX_M:
            continue
        exc = frozenset((a, b)) in exceptions             # A02b : passage non exigé, coté en orange
        couleur = COULEUR_EXCEPTION if exc else "#B0102A"
        obs = meubles.obstacles(NOM)
        pa, pb = meubles.points_proches(obs[a], obs[b], fraction=0.75)   # cote décalée des points de passage
        res.append(barre(f"APERCU_cote_{a}_{b}", col, pa, pb, Z_PLAN, couleur, largeur=0.03))
        mx, my = (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2
        lg = max(math.hypot(pb[0] - pa[0], pb[1] - pa[1]), 1e-9)
        nx, ny = -(pb[1] - pa[1]) / lg, (pb[0] - pa[0]) / lg          # normale au trait, texte à côté
        if nx < 0 or (abs(nx) < 1e-9 and ny < 0):
            nx, ny = -nx, -ny
        if exc:                                  # étiquette au nord-est de la cote, hors du mur et des autres cotes
            res += etiquette(f"APERCU_txt_cote_{a}_{b}", f"{d:.2f} m (exception)", col,
                             (mx + DECALAGE_EXCEPTION[0], my + DECALAGE_EXCEPTION[1], Z_PLAN + 0.02), 0.17,
                             couleur)
        else:
            res += etiquette(f"APERCU_txt_cote_{a}_{b}", f"{d:.2f} m", col,
                             (mx + 0.42 * nx, my + 0.2 * ny, Z_PLAN + 0.02), 0.2, couleur)
    wps = {w["nom"]: w for w in maison.points_de_passage(NOM)}
    vus = set()
    for w in wps.values():
        res.append(disque(f"APERCU_wp_{w['nom']}", col, w["position"], Z_PLAN, 0.09, "#1F4E8C"))
        res += etiquette(f"APERCU_txt_wp_{w['nom']}", w["nom"], col,
                         (w["position"][0], w["position"][1] - 0.26, Z_PLAN + 0.02), 0.17, "#123A6B")
        for v in w["voisins"]:
            if (v, w["nom"]) in vus:
                continue
            vus.add((w["nom"], v))
            res.append(barre(f"APERCU_trajet_{w['nom']}_{v}", col, w["position"], wps[v]["position"], Z_PLAN - 0.01,
                             "#6F8FB8", largeur=0.015))
    g = maison.place_guitare(NOM)
    if g is not None:
        (x0, y0), (x1, y1) = g
        for i, (a, b) in enumerate((((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)),
                                    ((x0, y1), (x0, y0)))):
            res.append(barre(f"APERCU_guitare_{i}", col, a, b, Z_PLAN, "#2E7D4F", largeur=0.02))
        res += etiquette("APERCU_txt_guitare", "guitare (A03)", col, (x1 + 0.6, (y0 + y1) / 2, Z_PLAN + 0.02), 0.16,
                         "#1E6B3C")
    return res


def apercus(parties, fin, mats):
    scene = bpy.context.scene
    outils.vider_collection(COL_APERCU)
    col = outils.collection(COL_APERCU)
    apercu.regler_rendu(scene, taille=TAILLE_APERCU)
    apercu.monde(scene)
    soleil_iso = apercu.soleil("APERCU_soleil_iso", col)
    # Plan : soleil incliné (à la verticale, son reflet sur les meubles lisses blanchit tout le dessus des meubles)
    soleil_haut = apercu.soleil("APERCU_soleil_haut", col, energie=3.5, rotation_deg=(30.0, 0.0, 35.0))
    cam_iso = apercu.camera("APERCU_camera_iso", col)
    cam_dessus = apercu.camera("APERCU_camera_dessus", col, apercu.ROTATION_DESSUS)
    coupe.ao_dans_couleur(list(fin["a_cuire"].values()))
    p = maison.piece(NOM)
    (x0, x1), (y0, y1) = p["x"], p["y"]
    cx, cy = p["centre"]
    objets = list(parties.values())
    humain = coupe.silhouette(f"APERCU_silhouette_{NOM}", col, (cx + 0.6, cy - 0.6, p["sol_z"]))
    lampes = coupe.lampes_led(fin, col)
    facteurs = maison.led_intensite(NOM)
    cam = maison.donnees()["camera_interieure"]
    ms = {m["nom"]: m for m in maison.meubles(NOM)}

    def gros_plan(fichier, noms, extra=()):
        """Gros plan depuis la direction de la caméra sur les meubles `noms` (+ boîtes `extra`), agrandis de
        MARGE_COIN_M, au format TAILLE_GROS_PLAN."""
        m = MARGE_COIN_M
        boites = [((a[0] - m, a[1] - m, a[2]), (b[0] + m, b[1] + m, b[2] + m))
                  for (a, b) in [ms[n]["emprise"] for n in noms] + list(extra)]
        xs = [c[0] for bx in boites for c in bx]
        ys = [c[1] for bx in boites for c in bx]
        centre = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        cg = maison.cadrage(maison.coins(boites), cam["azimut_deg"], cam["elevation_deg"], centre)
        cg.update({"azimut_deg": cam["azimut_deg"], "elevation_deg": cam["elevation_deg"]})
        print(f"APERCU {fichier} : {', '.join(noms)} · cible {tuple(round(v, 3) for v in cg['cible'])} · ortho_hauteur "
              f"{cg['ortho_hauteur']} m")
        coupe.camera_de(cam_iso, cg, TAILLE_GROS_PLAN)
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, fichier), objets + [soleil_iso] + lampes)

    # Vue de la pièce par sa caméra (cadre 16:9 de l'application), jour : ciel, soleil, LED au facteur « jour ».
    coupe.camera_de(cam_iso, fin["camera"], TAILLE_APERCU)
    with coupe.LedAmbiance(mats["led"], lampes, facteurs["jour"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "salon.png"), objets + [humain, soleil_iso] + lampes)
        apercu.regler_rendu(scene, taille=TAILLE_GROS_PLAN)
        g = maison.place_guitare(NOM)
        gb = [((g[0][0], g[0][1], 0.0), (g[1][0], g[1][1], 0.0))] if g else []
        gros_plan("coin_salon.png", ["bibliotheque", "meuble_vinyle", "fauteuil"], gb)
        gros_plan("coin_tele.png", ["meuble_tele", "canape", "tapis"])
        apercu.regler_rendu(scene, taille=TAILLE_APERCU)

    # Plan coté : vue de dessus (rien au-dessus des murs), passages, points de passage, place de la guitare.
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
    for o in textes + cotes:              # annotations flottantes : aucune ombre portée sur le plan
        o.visible_shadow = False
    apercu.cadrer(cam_dessus, objets + textes, taille=TAILLE_APERCU)
    apercu.rendre(scene, cam_dessus, os.path.join(APERCUS, f"plan_{NOM}.png"), objets + textes + cotes + [soleil_haut])

    # Nuit : seulement la LED (matériau émissif + lampes de zone aux empties __lumiere_led_*), monde sombre.
    coupe.camera_de(cam_iso, fin["camera"], TAILLE_APERCU)
    apercu.monde(scene, ciel="#0B0F1C", ambiance="#0B0F1C", force=0.02)
    with coupe.LedAmbiance(mats["led"], lampes, facteurs["nuit"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "salon_nuit.png"), objets + [humain] + lampes)
    apercu.monde(scene)

    # Comparaison : salon d'A02 (archive figée, même caméra, même jour) et salon d'A02b.
    if not os.path.exists(APERCU_A02):
        erreur(f"{APERCU_A02} absent : archive des aperçus d'A02 (versionnée)")
    coupe.cote_a_cote(os.path.join(APERCUS, "comparaison.png"), APERCU_A02, os.path.join(APERCUS, "salon.png"))


# ====================================================================== principal

def main():
    print(f"[a02] Blender {bpy.app.version_string} · maison.json version {maison.version()}")
    erreur("a02_salon.py est retiré de la chaîne depuis A03 (module importé par a03_salon.py) : lancer a03_salon.py")
    if maison.version() != 2:
        erreur(f"maison.json version {maison.version()} (2 attendue)")
    outils.nouvelle_scene()
    for c in (COL, COL_APERCU, a01_salon.COL_OUTILS):
        outils.vider_collection(c)
    lignes, ok = maison.controler(NOM)
    lignes2, ok2 = maison.controler_finitions(NOM)
    lignes3, ok3 = meubles.controler(NOM)
    for ligne in lignes + lignes2:
        print(f"CONTROLE {NOM} : {ligne}")
    for ligne in lignes3:
        print(f"MEUBLES {NOM} : {ligne}")
    if not (ok and ok2 and ok3):
        erreur("contrôles géométriques du salon meublé")

    mats = a01_salon.creer_materiaux()
    mats_meubles = creer_materiaux_meubles()
    parties, zones = construire(mats, mats_meubles)
    sig1 = coupe.signature({NOM: dict(parties, **{z.name: z for z in zones})})
    parties, zones = construire(mats, mats_meubles)     # vidée puis reconstruite : même résultat attendu
    sig2 = coupe.signature({NOM: dict(parties, **{z.name: z for z in zones})})
    print(f"IDEMPOTENCE : 1re construction {sig1[0]} ({sig1[1]} objets, {sum(sig1[2].values())} triangles)"
          f" · 2e {sig2[0]} ({sig2[1]} objets, {sum(sig2[2].values())} triangles) -> "
          + ("identiques" if sig1 == sig2 else "DIFFÉRENTES"))
    if sig1 != sig2:
        erreur("construction non idempotente")
    for role, o in parties.items():
        print(f"TRIANGLES {NOM} {role} : {outils.triangles([o])}")

    fin = finaliser(parties, zones)
    apercus(parties, fin, mats)
    outils.sauvegarder(BLEND)
    print("[a02] terminé")


if __name__ == "__main__":
    main()
