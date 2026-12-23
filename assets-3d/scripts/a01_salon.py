"""A01 — le vrai salon en coupe, vide et fini : sol en lames de bois, murs de fond en briques, plinthes, fenêtre
(menuiserie et vitre), chapeau, bande LED. Aucun meuble, aucun objet, aucun personnage.

Produit (chemins relatifs à assets-3d/) :
  blend/a01_salon.blend                   scène de travail (non versionnée)
  blend/textures/sol_lames/*.png          lames cuites (cache, non versionné, voir lib/materiaux.py)
  blend/ao_a01/*.png                      AO cuites (non versionnées, embarquées dans le GLB)
  blend/a01_salon.glb                     export brut du salon VIDE (non versionné) : depuis A02, export/brut/salon.glb
                                          (salon meublé) est produit par a02_salon.py, qui reprend la construction d'ici
  apercus/a01/salon.png, salon_nuit.png, plan_salon.png, sol.png, fenetre.png, comparaison.png

Lancement (voir reconstruire.sh et CONVENTIONS §1), depuis la racine du dépôt, APRÈS a00b_test (comparaison.png
reprend apercus/a00b/led_jour.png) :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/a01_salon.py

Toutes les dimensions, couleurs et tailles d'AO viennent de maison.json (lib/maison.py) ; la construction commune
aux pièces est dans lib/coupe.py. Les seules valeurs du script sont celles des aperçus (silhouette, cadrages des
gros plans, étiquettes).

Nœuds (contrat v2, CONVENTIONS §5) : salon__racine, __statique (dalle avec le sol en lames, murs de fond,
plinthes), __chapeau, __led, __fenetre (menuiserie opaque), __vitre (alpha blend, sans AO), __camera_cible,
__wp_apparition, __wp_fond, __wp_fenetre, __lumiere_led_nord, __lumiere_led_ouest. Pas de zone de clic.

Idempotent : repart d'une scène vide ; la pièce est construite deux fois de suite et comparée (sommets, faces,
matériaux : ligne IDEMPOTENCE).
"""

import os
import sys

import bpy

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "lib"))

import apercu  # noqa: E402
import coupe  # noqa: E402
import maison  # noqa: E402
import materiaux  # noqa: E402
import outils  # noqa: E402

NOM = "salon"
ASSETS = os.path.dirname(ICI)
BLEND = os.path.join(ASSETS, "blend", "a01_salon.blend")
AO_DOSSIER = os.path.join(ASSETS, "blend", "ao_a01")
BRUT = os.path.join(ASSETS, "blend", "a01_salon.glb")   # A02 : le salon meublé (a02_salon.py) a pris export/brut/salon.glb
APERCUS = os.path.join(ASSETS, "apercus", "a01")
APERCU_A00B = os.path.join(ASSETS, "apercus", "a00b", "led_jour.png")   # salon_test, même caméra, LED « jour »

BUDGET_STRUCTURE = 3000
TAILLE_APERCU = (1280, 720)              # 16:9, comme le cadre de l'application
ZOOM_MAX_PX_M = 533.0                    # zoom maximal de référence de C09 (vue proche élargie, 533 px/m d'écran)
TAILLE_GROS_PLAN = (1024, 576)           # sol.png, fenetre.png : 16:9 réduit (en 1280 × 720, PNG > 600 Ko)
MARGE_FENETRE_M = 0.35                   # gros plan de la fenêtre : cadre agrandi de 35 cm de chaque côté
COL = "PIECE_SALON"
COL_OUTILS = "OUTILS_A01"
COL_APERCU = "APERCU_A01"
ROLES_STRUCTURE = ("statique", "chapeau", "led", "fenetre", "vitre")
erreur = outils.erreur


# ====================================================================== matériaux

def creer_materiaux():
    s = maison.style()
    f = s["fenetre"]
    return {
        "brique": materiaux.pbr_materiau("MAT_mur_briques", textures=materiaux.textures("mur_briques")),
        "sol": materiaux.pbr_materiau("MAT_sol_lames", textures=materiaux.textures("sol_lames")),
        "dalle": materiaux.pbr_materiau("MAT_dalle", couleur=s["dalle"]["couleur_tranche"],
                                        rugosite=s["dalle"]["rugosite"]),
        "chapeau": materiaux.pbr_materiau("MAT_chapeau", couleur=s["chapeau"]["couleur"],
                                          rugosite=s["chapeau"]["rugosite"]),
        "led": materiaux.materiau_emissif("MAT_led", s["led"]["couleur"], s["led"]["intensite"]),
        "plinthe": materiaux.pbr_materiau("MAT_plinthe", couleur=s["plinthe"]["couleur"],
                                          rugosite=s["plinthe"]["rugosite"]),
        "menuiserie": materiaux.pbr_materiau("MAT_menuiserie", couleur=f["couleur"], rugosite=f["rugosite"]),
        "vitre": materiaux.materiau_vitre("MAT_vitre", f["vitre"]["couleur"], f["vitre"]["alpha"],
                                          f["vitre"]["rugosite"]),
    }


# ====================================================================== construction

def construire(mats):
    """Statique (dalle + sol, murs percés, plinthes), chapeau, LED, fenêtre (menuiserie fusionnée), vitre."""
    outils.vider_collection(COL)
    col = outils.collection(COL)
    outils_col = outils.collection(COL_OUTILS)
    s = maison.style()
    st = coupe.structure_piece(NOM, mats, col, outils_col)
    pl = coupe.plinthes(NOM, col, mats["plinthe"])
    statique = outils.fusionner([st["dalle"], st["murs"]] + pl, f"{NOM}__statique")
    outils.vider_collection(COL_OUTILS)
    fenetre = outils.fusionner(coupe.menuiserie(NOM, col, mats["menuiserie"], s["fenetre"]["chanfrein"]),
                               f"{NOM}__fenetre")
    vitre = outils.fusionner(coupe.vitres(NOM, col, mats["vitre"]), f"{NOM}__vitre")
    return {"statique": statique, "chapeau": st["chapeau"], "led": st["led"], "fenetre": fenetre, "vitre": vitre}


def finaliser(parties):
    col = bpy.data.collections[COL]
    p = maison.piece(NOM)
    c = maison.camera_piece(NOM)
    print(f"CAMERA {NOM} : cible {tuple(round(v, 3) for v in c['cible'])} · azimut {c['azimut_deg']:g}° · élévation "
          f"{c['elevation_deg']:g}° · occupé {c['occupe_l']:.3f} × {c['occupe_h']:.3f} m (largeur × hauteur, "
          f"symétrique autour de la cible) · limite {c['limite']} · ortho_hauteur {c['ortho_hauteur']} m")
    racine = outils.empty(f"{NOM}__racine", col, proprietes={
        "piece": NOM, "scene": NOM, "maison_version": maison.version(),
        "emprise": {"x": list(p["x"]), "y": list(p["y"])}}, affichage="ARROWS", taille=0.5)
    coupe.extras_led(parties["led"], NOM)
    parties["vitre"]["vitre"] = True
    vides = [outils.empty(f"{NOM}__camera_cible", col, c["cible"], proprietes=coupe.extras_camera(c))]
    for wp in maison.points_de_passage(NOM):
        print(f"WP {NOM} : {wp['nom']} · position (Blender) {wp['position']} · voisins {wp['voisins']}")
        vides.append(outils.empty(f"{NOM}__wp_{wp['nom']}", col, wp["position"], proprietes={
            "wp": wp["nom"], "voisins": list(wp["voisins"])}, affichage="SINGLE_ARROW"))
    vides += coupe.lumieres_led(NOM, col)
    tailles = maison.tailles_ao()
    coupe.cuire_et_exporter(NOM, parties, racine, vides, col,
                            {"statique": parties["statique"], "chapeau": parties["chapeau"],
                             "fenetre": parties["fenetre"]},
                            tailles, AO_DOSSIER, BRUT, BUDGET_STRUCTURE, roles_structure=ROLES_STRUCTURE,
                            masques=[parties["vitre"]])
    return {"racine": racine, "vides": vides, "camera": c}


# ====================================================================== aperçus

def camera_gros_plan(cible, largeur_m, taille):
    """Caméra de l'application (azimut, élévation) visant `cible`, cadre de `largeur_m` de large au format `taille`."""
    cam = maison.donnees()["camera_interieure"]
    return {"cible": cible, "azimut_deg": cam["azimut_deg"], "elevation_deg": cam["elevation_deg"],
            "ortho_hauteur": largeur_m * taille[1] / taille[0]}


def apercus(parties, fin, mats):
    scene = bpy.context.scene
    outils.vider_collection(COL_APERCU)
    col = outils.collection(COL_APERCU)
    apercu.regler_rendu(scene, taille=TAILLE_APERCU)
    apercu.monde(scene)
    soleil_iso = apercu.soleil("APERCU_soleil_iso", col)
    soleil_haut = apercu.soleil("APERCU_soleil_haut", col, energie=3.5, rotation_deg=(0.0, 0.0, 0.0))
    cam_iso = apercu.camera("APERCU_camera_iso", col)
    cam_dessus = apercu.camera("APERCU_camera_dessus", col, apercu.ROTATION_DESSUS)
    coupe.ao_dans_couleur([parties["statique"], parties["chapeau"], parties["fenetre"]])
    p = maison.piece(NOM)
    (x0, x1), (y0, y1) = p["x"], p["y"]
    cx, cy = p["centre"]
    objets = list(parties.values())
    humain = coupe.silhouette(f"APERCU_silhouette_{NOM}", col, (cx + 0.6, cy - 0.6, p["sol_z"]))
    lampes = coupe.lampes_led(fin, col)
    facteurs = maison.led_intensite(NOM)

    # Vue de la pièce par sa caméra (cadre 16:9 de l'application), jour : ciel, soleil, LED au facteur « jour ».
    coupe.camera_de(cam_iso, fin["camera"], TAILLE_APERCU)
    with coupe.LedAmbiance(mats["led"], lampes, facteurs["jour"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "salon.png"), objets + [humain, soleil_iso] + lampes)
        # Gros plan du sol au zoom maximal de référence de C09 (533 px/m d'écran), même direction que la caméra,
        # centré sur un coin de répétition (x = y = 0 : origine des UV REPETE) ; image réduite (TAILLE_GROS_PLAN).
        apercu.regler_rendu(scene, taille=TAILLE_GROS_PLAN)
        coupe.camera_de(cam_iso, camera_gros_plan((cx, cy, p["sol_z"]), TAILLE_GROS_PLAN[0] / ZOOM_MAX_PX_M, TAILLE_GROS_PLAN),
                        TAILLE_GROS_PLAN)
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "sol.png"), objets + [soleil_iso] + lampes)
        # Gros plan de la fenêtre vue de l'intérieur, depuis la direction de la caméra (cadre : la menuiserie
        # agrandie de MARGE_FENETRE_M, ortho_hauteur calculée par maison.cadrage pour un 16:9).
        cam = maison.donnees()["camera_interieure"]
        for f in maison.menuiseries(NOM):
            (a, b) = f["cadre"]
            m = MARGE_FENETRE_M
            cadre = ((a[0] - m, a[1] - m, a[2] - m), (b[0] + m, b[1] + m, b[2] + m))
            centre = tuple((a[i] + b[i]) / 2 for i in range(2))
            cg = maison.cadrage(maison.coins([cadre]), cam["azimut_deg"], cam["elevation_deg"], centre)
            cg.update({"azimut_deg": cam["azimut_deg"], "elevation_deg": cam["elevation_deg"]})
            print(f"APERCU fenetre {f['nom']} : cible {tuple(round(v, 3) for v in cg['cible'])} · ortho_hauteur "
                  f"{cg['ortho_hauteur']} m")
            coupe.camera_de(cam_iso, cg, TAILLE_GROS_PLAN)
            apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "fenetre.png"), objets + [soleil_iso] + lampes)
        apercu.regler_rendu(scene, taille=TAILLE_APERCU)

    # Plan : vue de dessus (rien au-dessus des murs) ; étiquettes, caméra, nord (comme A00b).
    textes = [coupe.texte(f"APERCU_txt_{NOM}", f"{NOM.upper()}\n{p['largeur']:g} x {p['profondeur']:g} m", col,
                          (cx, cy + 1.0, 0.02), taille=0.4)]
    for o in maison.ouvertures(NOM):
        if o["mur"] == "ouest":
            pos, rot = (x0 - 0.75, o["centre"], 0.02), 90.0
        else:
            pos, rot = (o["centre"], y1 + 0.75, 0.02), 0.0
        textes.append(coupe.texte(f"APERCU_txt_{o['nom']}", o["nom"].replace("_", " "), col, pos, taille=0.2,
                                  rotation_z=rot, couleur="#1F4E8C"))
    az = maison.donnees()["camera_interieure"]["azimut_deg"]
    textes.append(coupe.fleche_camera(f"APERCU_fleche_{NOM}", col, (x1 + 0.6, y0 - 0.6, 0.02), az))
    textes.append(coupe.texte(f"APERCU_txt_camera_{NOM}", "camera", col, (x1 + 0.6, y0 - 1.15, 0.02), taille=0.22,
                              couleur="#D0364B"))
    textes.append(coupe.texte(f"APERCU_txt_nord_{NOM}", "N ^", col, (x0 - 0.7, y1 + 0.75, 0.02), taille=0.3))
    apercu.cadrer(cam_dessus, objets + textes, taille=TAILLE_APERCU)
    apercu.rendre(scene, cam_dessus, os.path.join(APERCUS, f"plan_{NOM}.png"),
                  objets + textes + [humain, soleil_haut])

    # Nuit : seulement la LED (matériau émissif + lampes de zone aux empties __lumiere_led_*), monde sombre.
    coupe.camera_de(cam_iso, fin["camera"], TAILLE_APERCU)
    apercu.monde(scene, ciel="#0B0F1C", ambiance="#0B0F1C", force=0.02)
    with coupe.LedAmbiance(mats["led"], lampes, facteurs["nuit"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "salon_nuit.png"), objets + [humain] + lampes)
    apercu.monde(scene)

    # Comparaison : salon_test d'A00b (led_jour.png : même caméra, même jour, LED au facteur « jour ») et A01.
    if not os.path.exists(APERCU_A00B):
        erreur(f"{APERCU_A00B} absent : lancer a00b_test avant a01_salon")
    coupe.cote_a_cote(os.path.join(APERCUS, "comparaison.png"), APERCU_A00B, os.path.join(APERCUS, "salon.png"))


# ====================================================================== principal

def main():
    print(f"[a01] Blender {bpy.app.version_string} · maison.json version {maison.version()}")
    if maison.version() != 2:
        erreur(f"maison.json version {maison.version()} (2 attendue)")
    maison.figer(NOM, "figees_avant_a04b")          # A04b : salon d'A01 avec sa fenêtre et son wp d'origine (archive)
    outils.nouvelle_scene()
    for c in (COL, COL_APERCU, COL_OUTILS):
        outils.vider_collection(c)
    lignes, ok = maison.controler(NOM)
    lignes2, ok2 = maison.controler_finitions(NOM)
    for ligne in lignes + lignes2:
        print(f"CONTROLE {NOM} : {ligne}")
    if not (ok and ok2):
        erreur("contrôles géométriques du salon")
    for ligne in materiaux.lames_resume("sol_lames"):
        print(f"LAMES {ligne}")

    mats = creer_materiaux()
    res = {NOM: construire(mats)}
    sig1 = coupe.signature(res)
    res = {NOM: construire(mats)}               # vidée puis reconstruite : doit donner exactement la même chose
    sig2 = coupe.signature(res)
    print(f"IDEMPOTENCE : 1re construction {sig1[0]} ({sig1[1]} objets, {sum(sig1[2].values())} triangles)"
          f" · 2e {sig2[0]} ({sig2[1]} objets, {sum(sig2[2].values())} triangles) -> "
          + ("identiques" if sig1 == sig2 else "DIFFÉRENTES"))
    if sig1 != sig2:
        erreur("construction non idempotente")
    parties = res[NOM]
    for role, o in parties.items():
        print(f"TRIANGLES {NOM} {role} : {outils.triangles([o])}")

    fin = finaliser(parties)
    apercus(parties, fin, mats)
    outils.sauvegarder(BLEND)
    print("[a01] terminé")


if __name__ == "__main__":
    main()
