"""A12 — le bureau : pièce finie, bureau en L sur tréteaux, double écran, tour PC, chaise, pouf, tapis rond, trois diplômes,
panneau perforé « compétences », étagères, plantes. Aucune animation, aucun personnage.

Même méthode que le salon : structure par lib/coupe.py, meubles par lib/meubles.py, objets par lib/petits_objets.py, tout
d'après maison.json (style_meubles, style_petits_objets, pieces[bureau]) ; une AO par meuble, une AO commune de 512 px pour
les petits objets (pas les dalles, la vitre de la tour ni les images des diplômes).

Produit (chemins relatifs à assets-3d/) :
  blend/a12_bureau.blend, blend/ao_a12/*.png   scène de travail, AO et images (non versionnés)
  export/brut/bureau.glb                       export brut ; optimisé par reconstruire.sh -> export/bureau.glb
  apercus/a12b/bureau.png (apercus/a12/ : archive figée depuis A12b), bureau_nuit.png, bureau_nuit_cible.png, plan_bureau.png, gros_plan_bureau.png

Lancement, depuis la racine du dépôt (voir reconstruire.sh) :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \\
      --python-exit-code 1 --python assets-3d/scripts/a12_bureau.py

Idempotent : scène vide, pièce construite deux fois et comparée (ligne IDEMPOTENCE). Les seules valeurs du script sont
celles des aperçus.
"""

import math
import os
import sys

import bpy
from mathutils import Vector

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
import palette  # noqa: E402
import petits_objets  # noqa: E402

NOM = "bureau"
ASSETS = os.path.dirname(ICI)
BLEND = os.path.join(ASSETS, "blend", "a12_bureau.blend")
AO_DOSSIER = os.path.join(ASSETS, "blend", "ao_a12")
BRUT = os.path.join(ASSETS, "export", "brut", f"{NOM}.glb")
APERCUS = os.path.join(ASSETS, "apercus", "a12b")
COL, COL_OUTILS, COL_APERCU = "PIECE_BUREAU", "OUTILS_A12", "APERCU_A12"
BUDGET_STRUCTURE = a01_salon.BUDGET_STRUCTURE
TAILLE_APERCU = a01_salon.TAILLE_APERCU
TAILLE_GROS_PLAN = (928, 522)             # en 1024 × 576, le PNG dépasse 600 Ko
Z_PLAN = 3.2
COULEURS_ZONES = {"projets": "#0E6BA8", "diplomes": "#7B3FA0", "competences": "#C2410C"}
ETIQUETTES_ZONES = {"projets": (-3.1, 1.5), "diplomes": (-3.1, 0.6), "competences": (-0.7, 2.75)}   # plan
ETIQUETTES_WP = {"diplomes": (-0.12, 0.2), "competences": (0.1, 0.2)}      # plan : décalage de l'étiquette (sinon dessous)
SILHOUETTE = (1.95, 0.85)                 # aperçus : silhouette de 1,75 m, à côté du tapis
erreur = outils.erreur


# ====================================================================== matériaux

def image_png(nom, px):
    chemin = os.path.join(AO_DOSSIER, f"{nom}.png")
    coupe.ecrire_png(chemin, px)
    im = bpy.data.images.load(chemin, check_existing=False)
    im.name = nom
    im.colorspace_settings.name = "sRGB"
    return im


def image_emise(m, image, force):
    """Écran allumé : `image` en texture d'émission (couche REPETE), couleur de base presque noire gardée."""
    nt = m.node_tree
    uv, t = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeTexImage")
    uv.uv_map = materiaux.UV_REPETE
    t.image = image
    nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], nt.nodes["BSDF"].inputs["Emission Color"])
    nt.nodes["BSDF"].inputs["Emission Strength"].default_value = force


def creer_materiaux_meubles():
    sm = maison.style_meubles()["materiaux"]
    tapis = next(m for m in maison.meubles(NOM) if m["type"] == "tapis_rond")
    nom_tapis = materiaux.reglage_tapis_rond(f"tapis_{NOM}", tapis["dimensions"])
    mats = {
        "bois_clair": materiaux.pbr_materiau("MAT_bois_clair", textures=materiaux.textures("bois_clair"),
                                             rugosite=sm["bois_clair"]["rugosite"]),
        "tissu": materiaux.pbr_materiau("MAT_tissu", textures=materiaux.textures("tissu"), rugosite=sm["tissu"]["rugosite"]),
        "tapis": materiaux.pbr_materiau(f"MAT_{nom_tapis}", textures=materiaux.textures(nom_tapis),
                                        rugosite=sm["tapis_rond"]["rugosite"]),
    }
    for k in ("metal_noir", "laque_blanche", "tissu_chaise"):
        mats[k] = materiaux.pbr_materiau(f"MAT_{k}", couleur=sm[k]["couleur"], rugosite=sm[k]["rugosite"])
    return mats


def creer_materiaux_petits():
    """Aplats de style_petits_objets utilisés par la pièce, livres, dalles, images des diplômes, face du panneau perforé."""
    sp, sl = maison.style_petits_objets(), maison.style_meubles()["materiaux"]["livres"]
    md = sp["modeles"]
    utilises = {q["mat"] for n in petits_objets.noeuds(NOM).values() for q in n["parties"]}
    mats = {}
    for k in sorted(utilises & set(sp["materiaux"])):
        v = sp["materiaux"][k]
        if "alpha" in v:
            mats[k] = materiaux.materiau_vitre(f"MAT_{k}", v["couleur"], v["alpha"], v["rugosite"])
            continue
        mats[k] = materiaux.pbr_materiau(f"MAT_{k}", couleur=v["couleur"], rugosite=v["rugosite"])
        if v.get("emission"):
            bsdf = mats[k].node_tree.nodes["BSDF"]
            bsdf.inputs["Emission Color"].default_value = palette.hex_vers_lineaire(v["couleur"])
            bsdf.inputs["Emission Strength"].default_value = v["emission"]
    for i, c in enumerate(sl["couleurs"]):
        mats[f"livre_{i}"] = materiaux.pbr_materiau(f"MAT_livre_{i}", couleur=c, rugosite=sl["rugosite"])
    for o in maison.petits_objets(NOM):
        if o.get("couleur_dalle"):
            mats[f"ecran_{o['nom']}"] = materiaux.pbr_materiau(f"MAT_{NOM}_{o['noeuds']['dalle']}", couleur=o["couleur_dalle"],
                                                              rugosite=sp["materiaux"]["ecran"]["rugosite"])
        if o.get("fond_u"):
            image_emise(mats[f"ecran_{o['nom']}"], image_png(f"{NOM}_{o['noeuds']['dalle']}", petits_objets.image_ecran(o)),
                        md[o["type"]]["emission"])
        if o["type"] == "diplome":
            im = image_png(f"{NOM}_{o['nom']}", petits_objets.image_diplome(o))
            mats[f"image_{o['nom']}"] = materiaux.pbr_materiau(f"MAT_{NOM}_{o['nom']}_image", textures={"couleur": im},
                                                              rugosite=md["diplome"]["rugosite_image"])
        if o["type"] == "panneau_perfore":
            im = image_png(f"{NOM}_{o['nom']}", petits_objets.image_perforee())
            mats[f"perfore_{o['nom']}"] = materiaux.pbr_materiau(f"MAT_{NOM}_{o['nom']}", textures={"couleur": im},
                                                                rugosite=md["panneau_perfore"]["rugosite"])
    return mats


# ====================================================================== construction

def construire(mats, mats_meubles, mats_petits):
    outils.vider_collection(COL)
    col = outils.collection(COL)
    outils_col = outils.collection(COL_OUTILS)
    st = coupe.structure_piece(NOM, mats, col, outils_col)
    pl = coupe.plinthes(NOM, col, mats["plinthe"])
    parties = {"statique": outils.fusionner([st["dalle"], st["murs"]] + pl, f"{NOM}__statique")}
    outils.vider_collection(COL_OUTILS)
    parties.update({"chapeau": st["chapeau"], "led": st["led"]})
    parties["fenetre"] = outils.fusionner(coupe.menuiserie(NOM, col, mats["menuiserie"], maison.style()["fenetre"]["chanfrein"]),
                                          f"{NOM}__fenetre")
    parties["vitre"] = outils.fusionner(coupe.vitres(NOM, col, mats["vitre"]), f"{NOM}__vitre")
    parties.update(meubles.construire(NOM, col, mats_meubles))
    petits = petits_objets.construire(NOM, col, mats_petits)
    return parties, petits, petits_objets.zones_clic(NOM, col)


def finaliser(parties, petits, zones):
    col = bpy.data.collections[COL]
    p, c = maison.piece(NOM), maison.camera_piece(NOM)
    print(f"CAMERA {NOM} : cible {tuple(round(v, 3) for v in c['cible'])} · azimut {c['azimut_deg']:g}° · élévation "
          f"{c['elevation_deg']:g}° · ortho_hauteur {c['ortho_hauteur']} m")
    racine = outils.empty(f"{NOM}__racine", col, proprietes={
        "piece": NOM, "scene": NOM, "maison_version": maison.version(),
        "emprise": {"x": list(p["x"]), "y": list(p["y"])}}, affichage="ARROWS", taille=0.5)
    coupe.extras_led(parties["led"], NOM)
    parties["vitre"]["vitre"] = True
    vides = [outils.empty(f"{NOM}__camera_cible", col, c["cible"], proprietes=coupe.extras_camera(c))]
    for wp in maison.points_de_passage(NOM):
        extras = {"wp": wp["nom"], "voisins": list(wp["voisins"])}
        if wp.get("assise"):
            extras["assise"] = maison.extras_assise(NOM, wp["assise"])
            print(f"ASSISE {NOM} : wp {wp['nom']} · {extras['assise']}")
        extras.update(maison.extras_regard(wp) or {})
        print(f"WP {NOM} : {wp['nom']} · position (Blender) {wp['position']} · voisins {wp['voisins']}")
        vides.append(outils.empty(f"{NOM}__wp_{wp['nom']}", col, wp["position"], proprietes=extras, affichage="SINGLE_ARROW"))
    vides += coupe.lumieres_led(NOM, col) + zones
    ms = maison.meubles(NOM)
    sm, sp = maison.style_meubles(), maison.style_petits_objets()
    tailles = dict(maison.tailles_ao())
    tailles.update({m["nom"]: m["ao_px"] for m in ms})
    a_cuire = {k: parties[k] for k in ("statique", "chapeau", "fenetre")}
    a_cuire.update({m["nom"]: parties[m["nom"]] for m in ms})
    objets_meubles = [parties[m["nom"]] for m in ms]
    outils.compter_triangles(objets_meubles, sm["budget_triangles"], f"meubles {NOM} ({len(ms)})")
    outils.compter_triangles(list(petits.values()), sp["budget_triangles"], f"petits objets {NOM} ({len(petits)})")
    ns = petits_objets.noeuds(NOM)
    sans = {nn for nn, n in ns.items() if n["cle"] in ("dalle", "couvercle") or petits_objets.est_image(n)}
    print(f"[uv] {NOM} petits objets sans AO : {', '.join(sorted(sans))}")

    def ao_commune():
        _, dens = petits_objets.cuire_ao_commune(NOM, [o for nn, o in petits.items() if nn not in sans], col,
                                                 [parties["vitre"]] + zones + [petits[nn] for nn in sorted(sans)], AO_DOSSIER,
                                                 sm["ao_petits_objets"]["taille_px"], cuisson.AO_DEFAUT)
        for o, d in sorted(dens.items()):
            print(f"[uv] {o} AO commune : densité médiane {d:.0f} px/m")

    coupe.cuire_et_exporter(NOM, dict(parties, **petits), racine, vides, col, a_cuire, tailles, AO_DOSSIER, BRUT,
                            BUDGET_STRUCTURE, roles_structure=a01_salon.ROLES_STRUCTURE,
                            masques=[parties["vitre"]] + zones + list(petits.values()),
                            repetitions={m["nom"]: sm["repetition_m"] for m in ms if not meubles.est_tapis(m)},
                            uv_existantes=tuple(m["nom"] for m in ms if meubles.est_tapis(m)), avant_export=ao_commune)
    outils.compter_triangles(list(parties.values()) + list(petits.values()), maison._brute(NOM)["budget_triangles"], f"{NOM} entier")
    return {"camera": c, "a_cuire": a_cuire, "petits": petits, "vides": vides}


# ====================================================================== aperçus

def elements_plan(col):
    """Passages cotés, emprise des zones de clic, points de passage et trajets."""
    barre, disque, etiquette = a02_salon.barre, a02_salon.disque, a02_salon.etiquette
    res = []
    obs = meubles.obstacles(NOM)
    for a, b, d in meubles.passages(NOM):
        if d > 1.6 or "caisson" in (a, b):
            continue
        pa, pb = meubles.points_proches(obs[a], obs[b], fraction=0.8)
        res.append(barre(f"APERCU_cote_{a}_{b}", col, pa, pb, Z_PLAN, "#B0102A", largeur=0.025))
        vertical = abs(pb[1] - pa[1]) > abs(pb[0] - pa[0])
        res += etiquette(f"APERCU_txt_cote_{a}_{b}", f"{d:.2f} m", col, ((pa[0] + pb[0]) / 2 + (0.3 if vertical else 0.0),
                         (pa[1] + pb[1]) / 2 + (0.0 if vertical else 0.13), Z_PLAN + 0.02), 0.14, "#B0102A")
    for c, z in sorted(petits_objets.zones(NOM).items()):
        (x0, y0, _), (x1, y1, _) = z["boite"]
        coul = COULEURS_ZONES[c]
        for i, (a, b) in enumerate((((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)))):
            res.append(barre(f"APERCU_zone_{c}_{i}", col, a, b, Z_PLAN + 0.005, coul, largeur=0.025))
        res += etiquette(f"APERCU_txt_zone_{c}", f"clic : {c}", col, (*ETIQUETTES_ZONES[c], Z_PLAN + 0.03), 0.14, coul)
    wps = {w["nom"]: w for w in maison.points_de_passage(NOM)}
    for w in wps.values():
        res.append(disque(f"APERCU_wp_{w['nom']}", col, w["position"], Z_PLAN, 0.06, "#1F4E8C"))
        res += etiquette(f"APERCU_txt_wp_{w['nom']}", w["nom"], col, (w["position"][0] + ETIQUETTES_WP.get(w["nom"], (0.0, -0.17))[0],
                         w["position"][1] + ETIQUETTES_WP.get(w["nom"], (0.0, -0.17))[1], Z_PLAN + 0.02), 0.13, "#123A6B")
        for v in w["voisins"]:
            if w["nom"] < v:
                res.append(barre(f"APERCU_trajet_{w['nom']}_{v}", col, w["position"], wps[v]["position"], Z_PLAN - 0.01, "#6F8FB8",
                                 largeur=0.015))
    return res


def lampes_cible(col):
    """Aperçu `bureau_nuit_cible.png` seulement : lumière que l'application pourrait projeter depuis les écrans, l'abat-jour et la
    LED basse. Rien de tout cela n'est dans le GLB."""
    res = []

    def lampe(nom, type_, energie, couleur, position, direction=None, taille=None):
        ld = bpy.data.lights.new(f"APERCU_{nom}", type_)
        ld.energy, ld.color = energie, palette.hex_vers_lineaire(couleur)[:3]
        if taille:
            ld.shape, ld.size, ld.size_y = "RECTANGLE", *taille
        else:
            ld.shadow_soft_size = 0.08
        o = bpy.data.objects.new(ld.name, ld)
        o.location = position
        if direction:
            o.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
        col.objects.link(o)
        res.append(o)
    ns = petits_objets.noeuds(NOM)
    for nn, n in ns.items():
        if n["cle"] == "dalle":
            a, b = petits_objets.boite(n["monde"])
            d = petits_objets._normale_dalle(n)
            lampe(nn, "AREA", 30.0, "#E77C8A", [(a[i] + b[i]) / 2 + 0.03 * d[i] for i in range(3)], d, (0.6, 0.33))
    a, b = petits_objets.boite([q for q in ns["lampe"]["monde"] if q["cle"] == "tete"])
    lampe("lampe", "POINT", 32.0, "#FFC27A", ((a[0] + b[0]) / 2 + 0.16, (a[1] + b[1]) / 2 - 0.1, a[2] - 0.03))
    el = maison.elements(NOM)
    for cle, d in (("led_bas_nord", (0, -1, -0.25)), ("led_bas_ouest", (1, 0, -0.25))):
        (x0, y0, z0), (x1, y1, z1) = el[cle]
        lampe(cle, "AREA", 60.0, maison.style()["led"]["couleur"], ((x0 + x1) / 2 + 0.03 * d[0], (y0 + y1) / 2 + 0.03 * d[1], z1), d,
              (max(x1 - x0, y1 - y0), 0.03))
    return res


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
    objets = list(parties.values()) + list(fin["petits"].values())
    humain = coupe.silhouette(f"APERCU_silhouette_{NOM}", col, (*SILHOUETTE, p["sol_z"]))
    lampes = coupe.lampes_led(fin, col)
    facteurs = maison.led_intensite(NOM)
    cam = maison.donnees()["camera_interieure"]

    coupe.camera_de(cam_iso, fin["camera"], TAILLE_APERCU)
    with coupe.LedAmbiance(mats["led"], lampes, facteurs["jour"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "bureau.png"), objets + [humain, soleil_iso] + lampes)
        ms = {m["nom"]: m["emprise"] for m in maison.meubles(NOM)}
        zs = petits_objets.zones(NOM)
        boites = [ms["plan_ouest"], ms["plan_nord"], ms["chaise"]] + [z["boite"] for z in zs.values()]
        xs, ys = [b[i][0] for b in boites for i in (0, 1)], [b[i][1] for b in boites for i in (0, 1)]
        cg = maison.cadrage(maison.coins(boites), cam["azimut_deg"], cam["elevation_deg"],
                            ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
        cg.update({"azimut_deg": cam["azimut_deg"], "elevation_deg": cam["elevation_deg"]})
        apercu.regler_rendu(scene, taille=TAILLE_GROS_PLAN)
        coupe.camera_de(cam_iso, cg, TAILLE_GROS_PLAN)
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "gros_plan_bureau.png"), objets + [soleil_iso] + lampes)
        apercu.regler_rendu(scene, taille=TAILLE_APERCU)

    f = next(o for o in maison.ouvertures(NOM) if o["type"] == "fenetre")
    textes = [coupe.texte(f"APERCU_txt_{NOM}", f"{NOM.upper()}\n{p['largeur']:g} x {p['profondeur']:g} m", col,
                          (x1 + 1.1, y0 + 1.6, 0.02), taille=0.24),
              coupe.texte("APERCU_txt_fenetre", "fenetre", col, (f["centre"], y1 + 0.5, 0.02), taille=0.16, couleur="#1F4E8C"),
              coupe.fleche_camera(f"APERCU_fleche_{NOM}", col, (x1 + 0.6, y0 - 0.2, 0.02), cam["azimut_deg"]),
              coupe.texte("APERCU_txt_camera", "camera", col, (x1 + 1.2, y0 - 0.2, 0.02), taille=0.18, couleur="#D0364B"),
              coupe.texte("APERCU_txt_nord", "N ^", col, (x0 - 0.7, y1 + 0.3, 0.02), taille=0.24)]
    cotes = elements_plan(col)
    for o in textes + cotes:
        o.visible_shadow = False
    apercu.cadrer(cam_dessus, [o for o in objets if o.type == "MESH"] + textes, taille=TAILLE_APERCU)
    apercu.rendre(scene, cam_dessus, os.path.join(APERCUS, f"plan_{NOM}.png"), objets + textes + cotes + [soleil_haut])

    coupe.camera_de(cam_iso, fin["camera"], TAILLE_APERCU)
    apercu.monde(scene, ciel="#0B0F1C", ambiance="#0B0F1C", force=0.02)
    with coupe.LedAmbiance(mats["led"], lampes, facteurs["nuit"]):
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "bureau_nuit.png"), objets + [humain] + lampes)
        apercu.rendre(scene, cam_iso, os.path.join(APERCUS, "bureau_nuit_cible.png"),
                      objets + lampes + lampes_cible(col))
    apercu.monde(scene)


# ====================================================================== principal

def main():
    print(f"[a12] Blender {bpy.app.version_string} · maison.json version {maison.version()}")
    outils.nouvelle_scene()
    tout = True
    for titre, f in (("CONTROLE", maison.controler), ("CONTROLE", maison.controler_finitions), ("MEUBLES", meubles.controler),
                     ("OBJETS", petits_objets.controler)):
        lignes, ok = f(NOM)
        tout &= ok
        for ligne in lignes:
            print(f"{titre} {NOM} : {ligne}")
    for ligne in petits_objets.lignes_visibilite(NOM):
        print(f"VISIBILITE {NOM} : {ligne}")
    if not tout:
        erreur("contrôles géométriques du bureau")
    os.makedirs(AO_DOSSIER, exist_ok=True)
    os.makedirs(APERCUS, exist_ok=True)
    mats, mm, mp = a01_salon.creer_materiaux(), creer_materiaux_meubles(), creer_materiaux_petits()
    signatures = []
    for _ in range(2):
        parties, petits, zones = construire(mats, mm, mp)
        signatures.append(coupe.signature({NOM: dict(parties, **petits, **{z.name: z for z in zones})}))
    s1, s2 = signatures
    print(f"IDEMPOTENCE : {s1[0]} ({s1[1]} objets, {sum(s1[2].values())} triangles) · {s2[0]} -> "
          + ("identiques" if s1 == s2 else "DIFFÉRENTES"))
    if s1 != s2:
        erreur("construction non idempotente")
    for role, o in dict(parties, **petits).items():
        print(f"TRIANGLES {NOM} {role} : {outils.triangles([o])}")
    fin = finaliser(parties, petits, zones)
    apercus(parties, fin, mats)
    outils.sauvegarder(BLEND)
    print("[a12] terminé")


if __name__ == "__main__":
    main()
