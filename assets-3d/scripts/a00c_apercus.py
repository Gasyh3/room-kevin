"""A00c — aperçus des murs extérieurs bleus (maison.json, exterieur.mur) : vue d'ensemble par ambiance, pied de mur sur le sable,
comparaison avant / après, mesures de contraste mur / sable.

Aucune géométrie, aucun export : le script rouvre blend/a00b_test.blend (écrit par a00b_test, qui construit et
exporte la scène extérieure) et ne fait que des rendus et des mesures. Il ne sauvegarde pas le .blend.

Produit (chemins relatifs à assets-3d/) :
  apercus/a00c/exterieur.png              vue d'ensemble, jour (doit être identique à apercus/a00b/exterieur.png)
  apercus/a00c/exterieur_crepuscule.png   même caméra, éclairage de crépuscule (aperçu seulement)
  apercus/a00c/exterieur_nuit.png         même caméra, éclairage de nuit (aperçu seulement)
  apercus/a00c/contraste.png              gros plan du pied de mur sud-est sur le sable (jour)
  apercus/a00c/comparaison.png            extérieur avant (mur blanc cassé de l'intérieur) / après, même caméra
  blend/a00c_avant.png                    rendu « avant » (intermédiaire, non versionné)

« Avant » : le matériau des murs extérieurs reçoit, le temps d'un rendu, la carte de couleur du mur intérieur
(mur_briques, #E3DED6 : c'était le mur extérieur jusqu'à A00b) ; normale et rugosité sont les mêmes cartes.

Lancement (voir reconstruire.sh et CONVENTIONS §1), depuis la racine du dépôt, APRÈS a00b_test :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/a00c_apercus.py

Couleurs et dimensions de la maison : maison.json. Les seules valeurs du script sont celles des aperçus
(éclairages de crépuscule et de nuit, cadrage du gros plan, zones de mesure), comme dans a00b_test et a01_salon.
"""

import hashlib
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "lib"))

import apercu  # noqa: E402
import coupe  # noqa: E402
import maison  # noqa: E402
import materiaux  # noqa: E402
import outils  # noqa: E402
import pbr  # noqa: E402

ASSETS = os.path.dirname(ICI)
BLEND = os.path.join(ASSETS, "blend", "a00b_test.blend")
APERCUS = os.path.join(ASSETS, "apercus", "a00c")
APERCU_A00B = os.path.join(ASSETS, "apercus", "a00b", "exterieur.png")
AVANT = os.path.join(ASSETS, "blend", "a00c_avant.png")

TAILLE_APERCU = (1280, 720)              # comme a00b_test (cadre 16:9 de l'application)
TAILLE_GROS_PLAN = (1024, 576)           # comme les gros plans d'A01 (en 1280 × 720, PNG > 600 Ko)
LARGEUR_GROS_PLAN_M = 3.0                # contraste.png : 3 m de large autour de l'angle sud-est
HAUTEUR_VISEE_M = 0.6                    # contraste.png : point visé à 0,6 m au-dessus du pied de l'angle

# Éclairages des aperçus seulement (jamais exportés : l'application a ses propres ambiances). Jour = éclairage
# par défaut d'apercu.py (ciel, soleil du sud-est), comme a00b. Nuit : monde de led_nuit (a00b, a01) + lune.
AMBIANCES = {
    "crepuscule": {"ciel": "#E8A27C", "ambiance": "#9C8FB0", "force": 0.25,
                   "soleil": {"energie": 2.2, "rotation_deg": (78.0, 0.0, 70.0), "couleur": (1.0, 0.72, 0.50)}},
    "nuit": {"ciel": "#0B0F1C", "ambiance": "#0B0F1C", "force": 0.02,
             "soleil": {"energie": 0.35, "rotation_deg": (40.0, 0.0, 20.0), "couleur": (0.80, 0.86, 1.0)}},
}
erreur = outils.erreur


def sha(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def materiaux_murs(statique, nom_couleur):
    """Matériaux de `statique` dont la carte de couleur est `nom_couleur` (murs et pignons en briques)."""
    res = [m for m in statique.data.materials
           if "COULEUR" in m.node_tree.nodes and m.node_tree.nodes["COULEUR"].image is not None
           and m.node_tree.nodes["COULEUR"].image.name == nom_couleur]
    if not res:
        erreur(f"aucun matériau de {statique.name} avec la carte {nom_couleur}")
    return res


# ====================================================================== mesures

def oklab_lch(lin):
    import numpy as np
    L, a, b = pbr.lineaire_vers_oklab(np.asarray(lin, dtype=float))
    return L, float(np.hypot(a, b)), float(np.degrees(np.arctan2(b, a)) % 360)


def ecarts(nom, lin_mur, lin_sable):
    """Écarts mur / sable dans OKLab : clarté, chroma, teinte (angle), ΔE ; rapport de luminance (WCAG)."""
    import numpy as np
    Lm, Cm, hm = oklab_lch(lin_mur)
    Ls, Cs, hs = oklab_lch(lin_sable)
    dE = float(np.linalg.norm(pbr.lineaire_vers_oklab(np.asarray(lin_mur)) - pbr.lineaire_vers_oklab(
        np.asarray(lin_sable))))
    dh = abs((hm - hs + 180) % 360 - 180)
    ym, ys = float(pbr.luminance(np.asarray(lin_mur))), float(pbr.luminance(np.asarray(lin_sable)))
    rapport = (max(ym, ys) + 0.05) / (min(ym, ys) + 0.05)
    hx = lambda lin: pbr.srgb_vers_hex(pbr.lineaire_vers_srgb(np.asarray(lin)))  # noqa: E731
    print(f"CONTRASTE {nom} : mur {hx(lin_mur)} (L {Lm:.3f} C {Cm:.3f} h {hm:.0f}°) · sable {hx(lin_sable)} "
          f"(L {Ls:.3f} C {Cs:.3f} h {hs:.0f}°) · ΔL {Lm - Ls:+.3f} · Δh {dh:.0f}° · ΔE OKLab {dE:.3f} · "
          f"luminance {ym:.3f} / {ys:.3f} (rapport {rapport:.2f})")


def points_zone(mini, maxi, n=12):
    """Grille de n × n points dans une boîte plate (une des dimensions nulle)."""
    pts = []
    for i in range(n):
        for j in range(n):
            u, v = (i + 0.5) / n, (j + 0.5) / n
            p = [mini[k] if mini[k] == maxi[k] else None for k in range(3)]
            libres = [k for k in range(3) if p[k] is None]
            p[libres[0]] = mini[libres[0]] + u * (maxi[libres[0]] - mini[libres[0]])
            p[libres[1]] = mini[libres[1]] + v * (maxi[libres[1]] - mini[libres[1]])
            pts.append(Vector(p))
    return pts


def moyenne_rendu(chemin, cam, pts, rayon=2):
    """Moyenne linéaire des pixels du rendu `chemin` autour des projections de `pts` (carrés de 2·rayon+1 px)."""
    import numpy as np
    px = coupe.lire_png_srgb(chemin)
    h, w = px.shape[:2]
    scene = bpy.context.scene
    valeurs = []
    for p in pts:
        c = world_to_camera_view(scene, cam, p)
        x, y = int(round(c.x * w)), int(round((1 - c.y) * h))
        if rayon <= x < w - rayon and rayon <= y < h - rayon:
            valeurs.append(pbr.srgb_vers_lineaire(px[y - rayon:y + rayon + 1, x - rayon:x + rayon + 1]).reshape(-1, 3))
    if len(valeurs) < len(pts) // 2:
        erreur(f"zone de mesure hors cadre dans {chemin}")
    return np.concatenate(valeurs).mean(0)


# ====================================================================== principal

def main():
    print(f"[a00c] Blender {bpy.app.version_string} · maison.json version {maison.version()}")
    if not os.path.exists(BLEND):
        erreur(f"{BLEND} absent : lancer a00b_test avant a00c_apercus")
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    scene = bpy.context.scene
    e = maison.exterieur()
    mur = e["mur"]
    statique = bpy.data.objects["exterieur__statique"]
    objets = [o for o in bpy.data.collections["EXTERIEUR"].all_objects if o.type == "MESH"]
    humain = bpy.data.objects["APERCU_silhouette_exterieur"]
    soleil = bpy.data.objects["APERCU_soleil_iso"]
    cam = bpy.data.objects["APERCU_camera_iso"]
    col = bpy.data.collections["APERCU_A00B"]
    murs = materiaux_murs(statique, f"{mur['materiau']}_couleur")
    print(f"[a00c] murs extérieurs : {', '.join(m.name for m in murs)} · carte {mur['materiau']}_couleur · "
          f"cible {mur['couleur']}")

    # Vue d'ensemble par ambiance, caméra de l'application (exterieur__camera_cible).
    apercu.regler_rendu(scene, taille=TAILLE_APERCU)
    coupe.camera_de(cam, e["camera"], TAILLE_APERCU)
    apercu.monde(scene)
    jour = apercu.rendre(scene, cam, os.path.join(APERCUS, "exterieur.png"), objets + [humain, soleil])
    print(f"APERCU exterieur.png {'identique' if sha(jour) == sha(APERCU_A00B) else 'DIFFÉRENT'} de "
          f"apercus/a00b/exterieur.png")
    rendus = {"jour": jour}
    for nom, a in AMBIANCES.items():
        apercu.monde(scene, ciel=a["ciel"], ambiance=a["ambiance"], force=a["force"])
        s = a["soleil"]
        astre = apercu.soleil(f"APERCU_soleil_{nom}", col, energie=s["energie"], rotation_deg=s["rotation_deg"],
                              couleur=s["couleur"])
        rendus[nom] = apercu.rendre(scene, cam, os.path.join(APERCUS, f"exterieur_{nom}.png"),
                                    objets + [humain, astre])
    apercu.monde(scene)

    # Couleurs de base : moyenne de la texture des murs (= dernier mip du GPU) et couleur du sable (maison.json),
    # avant éclairage ; puis le mur intérieur (avant A00c) pour comparaison.
    import numpy as np
    sable = pbr.srgb_vers_lineaire(np.array(pbr.hex_vers_srgb(e["sol_provisoire"]["couleur"])))
    base = materiaux.REGLAGES[mur["materiau"]]["variante_de"]         # mur intérieur (#E3DED6)
    for carte in (f"{mur['materiau']}_couleur", f"{base}_couleur"):
        img = bpy.data.images[carte]
        # image en octets : pixels = valeurs encodées sRGB
        lin = pbr.srgb_vers_lineaire(pbr.lire_pixels(img)[:, :, :3]).reshape(-1, 3).mean(0)
        ecarts(f"couleurs de base ({carte})", lin, sable)

    # Zones de mesure (façade sud, entre la porte et l'angle sud-est, et sable devant), dans le repère de la scène.
    (x0, x1), (y0, y1) = e["emprise"]["x"], e["emprise"]["y"]
    porte = next(o for o in e["ouvertures"] if o["type"] == "porte")
    xa, xb = porte["centre"] + porte["largeur"] / 2 + 0.3, x1 - 0.3
    zone_mur = points_zone((xa, y0, 0.3), (xb, y0, 2.0))
    zone_sable = points_zone((xa, y0 - 1.2, 0.0), (xb, y0 - 0.4, 0.0))
    for nom, chemin in rendus.items():
        ecarts(f"rendu {nom} (exterieur_*.png, façade sud)", moyenne_rendu(chemin, cam, zone_mur),
               moyenne_rendu(chemin, cam, zone_sable))

    # Gros plan : pied de l'angle sud-est sur le sable (même direction que la caméra), jour.
    apercu.regler_rendu(scene, taille=TAILLE_GROS_PLAN)
    c = e["camera"]
    coupe.camera_de(cam, {"cible": (x1, y0, HAUTEUR_VISEE_M), "azimut_deg": c["azimut_deg"],
                          "elevation_deg": c["elevation_deg"],
                          "ortho_hauteur": LARGEUR_GROS_PLAN_M * TAILLE_GROS_PLAN[1] / TAILLE_GROS_PLAN[0]},
                    TAILLE_GROS_PLAN)
    gros = apercu.rendre(scene, cam, os.path.join(APERCUS, "contraste.png"), objets + [soleil])
    zone_mur_gp = points_zone((x1 - 1.2, y0, 0.15), (x1 - 0.2, y0, 0.9))
    zone_sable_gp = points_zone((x1 - 1.2, y0 - 0.6, 0.0), (x1 - 0.2, y0 - 0.15, 0.0))
    ecarts("rendu gros plan (contraste.png)", moyenne_rendu(gros, cam, zone_mur_gp, rayon=4),
           moyenne_rendu(gros, cam, zone_sable_gp, rayon=4))
    apercu.regler_rendu(scene, taille=TAILLE_APERCU)

    # Avant / après : la carte de couleur du mur intérieur (#E3DED6) le temps d'un rendu, même caméra, jour.
    ancienne = bpy.data.images.get(f"{base}_couleur")
    if ancienne is None:
        erreur(f"image {base}_couleur absente de a00b_test.blend")
    nouvelles = {m: m.node_tree.nodes["COULEUR"].image for m in murs}
    for m in murs:
        m.node_tree.nodes["COULEUR"].image = ancienne
    coupe.camera_de(cam, e["camera"], TAILLE_APERCU)
    apercu.rendre(scene, cam, AVANT, objets + [humain, soleil])
    for m, img in nouvelles.items():
        m.node_tree.nodes["COULEUR"].image = img
    coupe.cote_a_cote(os.path.join(APERCUS, "comparaison.png"), AVANT, jour)
    print("[a00c] terminé")


if __name__ == "__main__":
    main()
