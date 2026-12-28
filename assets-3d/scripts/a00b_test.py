"""A00b — socle v2 : trois pièces indépendantes en diorama « mur coupé » et une scène extérieure provisoire.

Produit (chemins relatifs à assets-3d/) :
  blend/a00b_test.blend                   scène de travail (non versionnée)
  blend/textures/<matériau>/*.png         textures répétables cuites (cache, non versionné, voir lib/materiaux.py)
  blend/ao_a00b/*.png                     AO cuites (non versionnées, embarquées dans les GLB)
  export/brut/salon_test.glb, bureau_test.glb, chambre_test.glb, exterieur_test.glb   exports bruts (+Y up, extras)
  apercus/a00b/plan_<pièce>.png, <pièce>.png, exterieur.png, led_jour.png, led_nuit.png

Lancement (voir reconstruire.sh et CONVENTIONS §1), depuis la racine du dépôt :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/a00b_test.py

Toutes les dimensions viennent de maison.json version 2 (lib/maison.py) : aucune n'est écrite ici. Les seules
valeurs du script sont celles des objets de test et des aperçus (zone de clic, décalage du second point de passage,
silhouette, étiquettes, lampes des aperçus).

Chaque pièce (contrat v2, CONVENTIONS §5) : <pièce>__racine, __statique (dalle + sol + deux murs de fond),
__chapeau, __led, __camera_cible, __wp_apparition, __wp_fond, __lumiere_led_nord, __lumiere_led_ouest,
__zone_clic_test. L'extérieur : exterieur__racine, __statique, __camera_cible, __entree_<pièce> ×3,
__ancre_enseigne.

Construction commune aux pièces (dalle, murs en L percés, chapeau, LED, lumières de la LED, cuisson, aperçus) :
lib/coupe.py depuis A01 (code déplacé tel quel ; GLB et aperçus identiques au bit près).

Idempotent : repart d'une scène vide, vide puis reconstruit ses propres collections ; les trois pièces et
l'extérieur sont construits deux fois de suite et comparés (sommets, faces, matériaux : ligne IDEMPOTENCE).
"""

import math
import os
import sys

import bpy

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "lib"))

import apercu  # noqa: E402
import coupe  # noqa: E402
import cuisson  # noqa: E402
import maison  # noqa: E402
import materiaux  # noqa: E402
import outils  # noqa: E402
from coupe import (LedAmbiance, ao_dans_couleur, boite, chanfreiner, extras_camera, fleche_camera,  # noqa: E402
                   lampes_led, prisme_x, signature, silhouette, texte)

ASSETS = os.path.dirname(ICI)
BLEND = os.path.join(ASSETS, "blend", "a00b_test.blend")
AO_DOSSIER = os.path.join(ASSETS, "blend", "ao_a00b")
BRUT = os.path.join(ASSETS, "export", "brut")
APERCUS = os.path.join(ASSETS, "apercus", "a00b")

SUFFIXE = "_test"                       # GLB de test : export/<pièce>_test.glb (les vrais viendront en A01…)
BUDGET_STRUCTURE = 3000
AO = dict(cuisson.AO_DEFAUT)
TAILLE_AO = 1024
TAILLE_APERCU = (1280, 720)             # 16:9, comme le cadre de l'application
COL_APERCU = "APERCU_A00B"
erreur = outils.erreur


def col_scene(nom):
    return "EXTERIEUR" if nom == "exterieur" else f"PIECE_{nom.upper()}"


# ====================================================================== matériaux

def creer_materiaux():
    s = maison.style()
    e = maison.donnees()["exterieur"]
    return {
        "brique": materiaux.pbr_materiau("MAT_mur_briques", textures=materiaux.textures("mur_briques")),
        # A00c : murs extérieurs (façades et pignons) en variante teintée du même mur (maison.json, exterieur.mur).
        "brique_exterieur": materiaux.pbr_materiau(f"MAT_{e['mur']['materiau']}",
                                                   textures=materiaux.textures(e["mur"]["materiau"])),
        "tuile": materiaux.pbr_materiau("MAT_toit_tuiles", textures=materiaux.textures("toit_tuiles")),
        "chapeau": materiaux.pbr_materiau("MAT_chapeau", couleur=s["chapeau"]["couleur"],
                                          rugosite=s["chapeau"]["rugosite"]),
        "sol": materiaux.pbr_materiau("MAT_sol_bois", couleur=s["sol"]["couleur"], rugosite=s["sol"]["rugosite"]),
        "dalle": materiaux.pbr_materiau("MAT_dalle", couleur=s["dalle"]["couleur_tranche"],
                                        rugosite=s["dalle"]["rugosite"]),
        "led": materiaux.materiau_emissif("MAT_led", s["led"]["couleur"], s["led"]["intensite"]),
        "vitre": materiaux.pbr_materiau("MAT_vitre", couleur=e["vitre"]["couleur"], rugosite=e["vitre"]["rugosite"]),
        "porte": materiaux.pbr_materiau("MAT_porte", couleur=s["chapeau"]["couleur"], rugosite=0.7),
        "sol_provisoire": materiaux.pbr_materiau("MAT_sol_provisoire", couleur=e["sol_provisoire"]["couleur"],
                                                 rugosite=e["sol_provisoire"]["rugosite"]),
    }


# ====================================================================== géométrie (depuis maison.json)

def construire_piece(nom, mats):
    """Parties d'une pièce : statique (dalle + sol + murs de fond percés de leurs ouvertures), chapeau, LED."""
    col = outils.collection(col_scene(nom))
    outils_col = outils.collection("OUTILS_A00B")
    st = coupe.structure_piece(nom, mats, col, outils_col)
    statique = outils.fusionner([st["dalle"], st["murs"]], f"{nom}__statique")
    outils.vider_collection("OUTILS_A00B")
    return {"statique": statique, "chapeau": st["chapeau"], "led": st["led"]}


def toit(nom, e, col, mats):
    """Toit à deux pans (prisme selon X, chanfrein léger) et volume des pignons en briques sous les pans (briques
    des murs extérieurs, A00c)."""
    t = e["toit"]
    (x0, x1) = e["emprise"]["x"]
    tg = math.tan(math.radians(t["pente_deg"]))
    W = t["demi_portee"] + t["debord_egout"]
    ep = t["epaisseur"] / math.cos(math.radians(t["pente_deg"]))
    cy = t["centre_y"]
    profil = [(cy + W, t["egout_z"]), (cy + W, t["egout_z"] + ep), (cy, t["faitage_z"] + ep),
              (cy - W, t["egout_z"] + ep), (cy - W, t["egout_z"]), (cy, t["faitage_z"])]
    pans = prisme_x(f"{nom}__pans", profil, t["x"][0], t["x"][1], col)
    pans.data.materials.append(mats["tuile"])
    if t["chanfrein"] > 0:
        mod = pans.modifiers.new("Bevel", "BEVEL")
        mod.width = t["chanfrein"]
        mod.segments = 1
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(30)
        mod.use_clamp_overlap = True
        outils.lisser(pans)
        outils.appliquer_modificateurs([pans])
    pignons = prisme_x(f"{nom}__pignons", [(cy - t["demi_portee"], t["appui_z"]), (cy + t["demi_portee"], t["appui_z"]),
                                            (cy, t["faitage_z"])], x0, x1, col)
    pignons.data.materials.append(mats["brique_exterieur"])
    return [pans, pignons]


def construire_exterieur(mats):
    """Volume provisoire de la maison (murs en briques, pignons, toit violet, vitres et porte en saillie) posé sur
    un sol plat provisoire, fusionnés dans exterieur__statique."""
    col = outils.collection(col_scene("exterieur"))
    e = maison.exterieur()
    murs = boite("exterieur__murs", e["murs"], col, mats["brique_exterieur"])
    chanfreiner(murs, e["mur_chanfrein"], sauf_z=(e["murs"][0][2], e["murs"][1][2]))
    parties = [murs] + toit("exterieur", e, col, mats)
    for o in e["ouvertures"]:
        parties.append(boite(f"exterieur__{o['nom']}", o["boite"], col,
                             mats["porte" if o["type"] == "porte" else "vitre"]))
    parties.append(boite("exterieur__sol", e["sol"], col, mats["sol_provisoire"]))
    return {"statique": outils.fusionner(parties, "exterieur__statique")}


def construire_tout(mats):
    for nom in maison.pieces() + ["exterieur"]:
        outils.vider_collection(col_scene(nom))
    res = {nom: construire_piece(nom, mats) for nom in maison.pieces()}
    res["exterieur"] = construire_exterieur(mats)
    return res


# ====================================================================== contrat (empties, AO, export)

def cuire_et_exporter(nom, parties, racine, vides, col, a_cuire):
    """UV, AO propre à chaque objet de `a_cuire` (toutes en TAILLE_AO), matériaux avec AO, comptes, export brut."""
    coupe.cuire_et_exporter(nom, parties, racine, vides, col, a_cuire, {r: TAILLE_AO for r in a_cuire}, AO_DOSSIER,
                            os.path.join(BRUT, f"{nom}{SUFFIXE}.glb"), BUDGET_STRUCTURE, reglages_ao=AO)


def finaliser_piece(nom, parties):
    col = bpy.data.collections[col_scene(nom)]
    p = maison.piece(nom)
    s = maison.style()
    el = maison.elements(nom)
    c = maison.camera_piece(nom)
    print(f"CAMERA {nom} : cible {tuple(round(v, 3) for v in c['cible'])} · azimut {c['azimut_deg']:g}° · élévation "
          f"{c['elevation_deg']:g}° · occupé {c['occupe_l']:.3f} × {c['occupe_h']:.3f} m (largeur × hauteur, "
          f"symétrique autour de la cible) · limite {c['limite']} · ortho_hauteur {c['ortho_hauteur']} m")
    racine = outils.empty(f"{nom}__racine", col, proprietes={
        "piece": nom, "scene": nom, "maison_version": maison.version(), "type": "test",
        "emprise": {"x": list(p["x"]), "y": list(p["y"])}}, affichage="ARROWS", taille=0.5)
    coupe.extras_led(parties["led"], nom)
    (x0, x1), (y0, y1) = p["x"], p["y"]
    cx, cy = p["centre"]
    vides = [outils.empty(f"{nom}__camera_cible", col, c["cible"], proprietes=extras_camera(c))]
    # Points de passage : apparition au centre utile ; un second au fond (1 m des murs), voisins l'un de l'autre.
    vides += [
        outils.empty(f"{nom}__wp_apparition", col, (cx, cy, p["sol_z"]), proprietes={
            "wp": "apparition", "voisins": ["fond"]}, affichage="SINGLE_ARROW"),
        outils.empty(f"{nom}__wp_fond", col, (x0 + 1.0, y1 - 1.0, p["sol_z"]), proprietes={
            "wp": "fond", "voisins": ["apparition"]}, affichage="SINGLE_ARROW"),
    ]
    vides += coupe.lumieres_led(nom, col)       # lumières temps réel de la LED (une par mur)
    # Zone de clic de test : boîte simple (12 triangles) au fond de la pièce, sans matériau, jamais rendue.
    zone = outils.boite(f"{nom}__zone_clic_test", (x0 + 0.4, y1 - 1.6, p["sol_z"]), (x0 + 1.6, y1 - 0.4, 1.0), col,
                        chanfrein=0)
    zone["cliquable"] = True
    zone["cible"] = "test"
    zone.hide_render = True
    vides.append(zone)
    cuire_et_exporter(nom, parties, racine, vides, col, {"statique": parties["statique"],
                                                        "chapeau": parties["chapeau"]})
    return {"racine": racine, "vides": vides, "zone": zone, "camera": c}


def finaliser_exterieur(parties):
    nom = "exterieur"
    col = bpy.data.collections[col_scene(nom)]
    e = maison.exterieur()
    c = e["camera"]
    print(f"CAMERA {nom} : cible {tuple(round(v, 3) for v in c['cible'])} · azimut {c['azimut_deg']:g}° · élévation "
          f"{c['elevation_deg']:g}° · occupé {c['occupe_l']:.3f} × {c['occupe_h']:.3f} m · limite {c['limite']} · "
          f"ortho_hauteur {c['ortho_hauteur']} m")
    racine = outils.empty(f"{nom}__racine", col, proprietes={
        "piece": nom, "scene": nom, "maison_version": maison.version(), "type": "test",
        "emprise": {"x": list(e["emprise"]["x"]), "y": list(e["emprise"]["y"])}}, affichage="ARROWS", taille=0.5)
    vides = [outils.empty(f"{nom}__camera_cible", col, c["cible"], proprietes=extras_camera(c))]
    for o in e["ouvertures"]:
        if "piece" not in o:
            continue
        v = o["vue"]
        print(f"ENTREE {o['piece']} : {o['nom']} · façade {o['facade']} · position (Blender) "
              f"{tuple(round(x, 3) for x in o['milieu'])} · ortho_hauteur {v['ortho_hauteur']} m (limite {v['limite']})")
        vides.append(outils.empty(f"{nom}__entree_{o['piece']}", col, o["milieu"], proprietes={
            "piece": o["piece"], "ouverture": o["nom"], "azimut_deg": v["azimut_deg"],
            "elevation_deg": v["elevation_deg"], "ortho_hauteur": v["ortho_hauteur"]},
            affichage="SPHERE", taille=0.2))
    vides.append(outils.empty(f"{nom}__ancre_enseigne", col, e["enseigne_position"], proprietes={
        "ancre": "enseigne", "texte": "KEVIN HOUSE"}, affichage="SINGLE_ARROW"))
    cuire_et_exporter(nom, parties, racine, vides, col, {"statique": parties["statique"]})
    return {"racine": racine, "vides": vides, "camera": c}


# ====================================================================== aperçus

def camera_de(cam, c):
    """Caméra de l'aperçu = caméra de l'application (lib/coupe.py), cadre TAILLE_APERCU."""
    coupe.camera_de(cam, c, TAILLE_APERCU)


def apercus(res, fins, mats):
    scene = bpy.context.scene
    outils.vider_collection(COL_APERCU)
    col = outils.collection(COL_APERCU)
    apercu.regler_rendu(scene, taille=TAILLE_APERCU)
    apercu.monde(scene)
    soleil_iso = apercu.soleil("APERCU_soleil_iso", col)
    soleil_haut = apercu.soleil("APERCU_soleil_haut", col, energie=3.5, rotation_deg=(0.0, 0.0, 0.0))
    cam_iso = apercu.camera("APERCU_camera_iso", col)
    cam_dessus = apercu.camera("APERCU_camera_dessus", col, apercu.ROTATION_DESSUS)
    for nom, parties in res.items():
        a_ao = [parties["statique"]] + ([parties["chapeau"]] if "chapeau" in parties else [])
        ao_dans_couleur(a_ao)

    for nom in maison.pieces():
        p = maison.piece(nom)
        parties = list(res[nom].values())
        (x0, x1), (y0, y1) = p["x"], p["y"]
        cx, cy = p["centre"]
        humain = silhouette(f"APERCU_silhouette_{nom}", col, (cx + 0.6, cy - 0.6, p["sol_z"]))
        # Plan : vue de dessus, sans coupe (rien au-dessus des murs) ; étiquettes, caméra, nord.
        textes = [texte(f"APERCU_txt_{nom}", f"{nom.upper()}\n{p['largeur']:g} x {p['profondeur']:g} m", col,
                        (cx, cy + 1.0, 0.02), taille=0.4)]
        for o in maison.ouvertures(nom):
            if o["mur"] == "ouest":
                pos, rot = (x0 - 0.75, o["centre"], 0.02), 90.0
            else:
                pos, rot = (o["centre"], y1 + 0.75, 0.02), 0.0
            textes.append(texte(f"APERCU_txt_{o['nom']}", o["nom"].replace("_", " "), col, pos, taille=0.2,
                                rotation_z=rot, couleur="#1F4E8C"))
        az = maison.donnees()["camera_interieure"]["azimut_deg"]
        textes.append(fleche_camera(f"APERCU_fleche_{nom}", col, (x1 + 0.6, y0 - 0.6, 0.02), az))
        textes.append(texte(f"APERCU_txt_camera_{nom}", "camera", col, (x1 + 0.6, y0 - 1.15, 0.02), taille=0.22,
                            couleur="#D0364B"))
        textes.append(texte(f"APERCU_txt_nord_{nom}", "N ^", col, (x0 - 0.7, y1 + 0.75, 0.02), taille=0.3))
        apercu.cadrer(cam_dessus, parties + textes, taille=TAILLE_APERCU)
        apercu.rendre(scene, cam_dessus, os.path.join(APERCUS, f"plan_{nom}.png"),
                      parties + textes + [humain, soleil_haut])
        # Vue de la pièce par sa caméra (cadre 16:9 de l'application).
        camera_de(cam_iso, fins[nom]["camera"])
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, f"{nom}.png"), parties + [humain, soleil_iso])
        if nom == "salon":
            humain_salon = humain

    # Extérieur : vue d'ensemble par exterieur__camera_cible, silhouette devant la porte.
    e = maison.exterieur()
    porte = next(o for o in e["ouvertures"] if o["type"] == "porte")
    humain_dehors = silhouette("APERCU_silhouette_exterieur", col, (porte["centre"] + 0.9, porte["milieu"][1] - 1.2,
                                                                     0.0))
    camera_de(cam_iso, fins["exterieur"]["camera"])
    apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "exterieur.png"),
                  list(res["exterieur"].values()) + [humain_dehors, soleil_iso])

    # LED par ambiance (salon) : force émissive et puissance des lampes × facteur led_intensite de l'ambiance.
    lampes = lampes_led(fins["salon"], col)
    facteurs = maison.led_intensite("salon")
    camera_de(cam_iso, fins["salon"]["camera"])
    # Jour : éclairage des aperçus (ciel, soleil du sud-est) + LED au facteur « jour ».
    with LedAmbiance(mats["led"], lampes, facteurs["jour"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "led_jour.png"),
                      list(res["salon"].values()) + [humain_salon, soleil_iso] + lampes)
    # Nuit : salon avec seulement la LED (matériau émissif + lampes de zone aux empties __lumiere_led_*).
    apercu.monde(scene, ciel="#0B0F1C", ambiance="#0B0F1C", force=0.02)
    with LedAmbiance(mats["led"], lampes, facteurs["nuit"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "led_nuit.png"),
                      list(res["salon"].values()) + [humain_salon] + lampes)
    apercu.monde(scene)


# ====================================================================== principal

def main():
    print(f"[a00b] Blender {bpy.app.version_string} · maison.json version {maison.version()}")
    if maison.version() != 2:
        erreur(f"maison.json version {maison.version()} (2 attendue)")
    maison.figer("bureau", "figees_avant_a12")      # A12 : maquette bureau_test sans la LED basse (archive)
    maison.figer("salon", "figees_avant_a04b")      # A04b : maquette salon_test avec la fenêtre d'A00b (archive)
    outils.nouvelle_scene()
    for c in [col_scene(n) for n in maison.pieces() + ["exterieur"]] + [COL_APERCU, "OUTILS_A00B"]:
        outils.vider_collection(c)
    tout_ok = True
    for nom in maison.pieces():
        lignes, ok = maison.controler(nom)
        for ligne in lignes:
            print(f"CONTROLE {nom} : {ligne}")
        tout_ok &= ok
    if not tout_ok:
        erreur("contrôles géométriques des pièces")

    mats = creer_materiaux()
    res = construire_tout(mats)
    sig1 = signature(res)
    res = construire_tout(mats)                  # vidée puis reconstruite : doit donner exactement la même chose
    sig2 = signature(res)
    print(f"IDEMPOTENCE : 1re construction {sig1[0]} ({sig1[1]} objets, {sum(sig1[2].values())} triangles)"
          f" · 2e {sig2[0]} ({sig2[1]} objets, {sum(sig2[2].values())} triangles) -> "
          + ("identiques" if sig1 == sig2 else "DIFFÉRENTES"))
    if sig1 != sig2:
        erreur("construction non idempotente")
    for nom, n in sig2[2].items():
        print(f"TRIANGLES {nom} (statique + chapeau + led) : {n}")

    fins = {nom: finaliser_piece(nom, res[nom]) for nom in maison.pieces()}
    fins["exterieur"] = finaliser_exterieur(res["exterieur"])
    apercus(res, fins, mats)
    outils.sauvegarder(BLEND)
    print("[a00b] terminé")


if __name__ == "__main__":
    main()
