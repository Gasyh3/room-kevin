"""A05 — silhouette et style du personnage : trois variantes de proportions (V1 à V3), modélisées par script, sans
squelette ni détails fins, montrées en studio et dans le salon pour que Kévin en choisisse une.

Tout vient du bloc `personnage` de maison.json, lu par lib/personnage.py. Rien n'est exporté (aucun livrable en
A05) : ni GLB, ni AO. Le salon n'est pas reconstruit : export/brut/salon.glb (produit par a04_salon, juste avant
dans la chaîne) est importé tel quel pour salon.png ; les meubles et les mangas sont relus dans maison.json
(lib/meubles.py, lib/petits_objets.py) pour les informations fauteuil et bras levé.

Produit (chemins relatifs à assets-3d/) :
  blend/a05_personnage.blend       scène de travail (non versionnée) : les trois variantes, le salon importé
  apercus/a05/planche_v1.png, planche_v2.png, planche_v3.png, comparaison.png, salon.png, tete.png
  HORS DÉPÔT (dépôt public, droits inconnus) : ../a05_hors_depot/references.png (à côté du dépôt), chaque image
  de référence (../references_personnage/) à côté de la variante qui lui ressemble le plus. Sauté, avec une
  ligne d'information, si le dossier des références n'existe pas.

Lancement (voir reconstruire.sh et CONVENTIONS §1), depuis la racine du dépôt, APRÈS a04_salon :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/a05_personnage.py

Idempotent : repart d'une scène vide ; chaque variante est construite deux fois et comparée (lignes IDEMPOTENCE).
Les seules valeurs du script sont celles des aperçus (cadrages, tailles d'image, couleurs du studio, des
silhouettes et des masques de mesure).
"""

import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "lib"))

import apercu  # noqa: E402
import coupe  # noqa: E402
import maison  # noqa: E402
import materiaux  # noqa: E402
import meubles  # noqa: E402
import outils  # noqa: E402
import pbr  # noqa: E402
import personnage  # noqa: E402
import petits_objets  # noqa: E402

PIECE = "salon"
ASSETS = os.path.dirname(ICI)
DEPOT = os.path.dirname(ASSETS)
BLEND = os.path.join(ASSETS, "blend", "a05_personnage.blend")
SALON_BRUT = os.path.join(ASSETS, "export", "brut", "salon.glb")
APERCUS = os.path.join(ASSETS, "apercus", "a05")
TMP = os.path.join(ASSETS, "blend", "a05_tmp")
REFERENCES = os.path.join(os.path.dirname(DEPOT), "references_personnage")      # hors dépôt
HORS_DEPOT = os.path.join(os.path.dirname(DEPOT), "a05_hors_depot")              # hors dépôt
# références triées par nom de fichier -> variante la plus proche (nombre de têtes mesuré sur les images :
# 3,0 ; 4,4 ; 5,0 — numérotation de Kévin : image 2, image 1, image 3)
REFERENCES_VERS = ("V1", "V3", "V2")

COL_SALON = "SALON_IMPORTE"
COL_APERCU = "APERCU_A05"
TAILLE_APERCU = (1280, 720)            # 16:9, comme le cadre de l'application
TAILLE_VUE = (360, 560)                # une vue de planche
TAILLE_TETE = (1024, 576)
HAUTEUR_PLANCHE_M = 1.55               # même échelle pour les trois planches (V3 : 1,40 m)
VUES_PLANCHE = (("face", 0.0), ("trois_quarts", 40.0), ("profil", 90.0), ("dos", 180.0))
FOND_STUDIO = "#ECEAE6"
AMBIANCE_STUDIO = "#F4F2EE"
SOL_STUDIO = "#E2DFDA"
GRIS_SILHOUETTE = "#9A9A9A"
ECART_SALON_M = 0.75                   # salon.png : écart entre les variantes côte à côte
AVANCEE_SALON_M = 0.8                  # salon.png : rangée avancée vers la caméra depuis le wp apparition (canapé)
ECART_COMPARAISON_M = 0.92
MASQUES = {"sweat": "#FF0000", "short": "#00FF00", "bonnet": "#FFFF00", "verres": "#FF00FF", "sol": "#0000FF",
           "mur": "#00FFFF", "autre_perso": "#FFFFFF"}
SEUIL_MASQUE = 0.06
FENETRE_MESURE = 0.5                   # sol et mur mesurés dans la boîte des personnages agrandie de 50 % par côté
AZIMUT_REFERENCES = 25.0
HAUTEUR_REFERENCES_PX = 560

erreurs = []


def erreur(msg):
    print(f"ERREUR {msg}")
    erreurs.append(msg)


# ====================================================================== construction

def construire():
    """Les trois variantes, chacune dans sa collection, à l'origine (déplacées pour les aperçus)."""
    mats = personnage.creer_materiaux()
    res = {}
    for nom in personnage.variantes():
        col = outils.collection(f"PERSONNAGE_{nom}")
        pr, pieces, info = personnage.construire_pieces(nom)
        racine = outils.empty(f"personnage_{nom}__racine", col, proprietes={"variante": nom, "etape": "A05"})
        objs = personnage.objets(pieces, col, mats, f"personnage_{nom}", racine)
        res[nom] = {"pr": pr, "pieces": pieces, "info": info, "racine": racine, "objets": objs}
    return res, mats


# ====================================================================== contrôles

def controles(res):
    cf = personnage.config()["controles"]
    tab = {}
    for nom, r in res.items():
        pr, pieces, info = r["pr"], r["pieces"], r["info"]
        zs = [p.z for pc in pieces for p in pc.v]
        bas, haut = min(zs), max(zs)
        h = haut - bas
        menton = min(p.z for pc in pieces if pc.famille == "tete" for p in pc.v)
        t_mes = haut - menton
        ok_h = abs(h - pr.H) <= cf["tolerance_hauteur"]
        print(f"CONTROLE {nom} : hauteur (pieds -> sommet du bonnet) {h:.4f} m (attendu {pr.H} ± "
              f"{cf['tolerance_hauteur']}) · bas {bas:+.4f} · haut {haut:.4f} -> {'OK' if ok_h else 'ERREUR'}")
        if not ok_h:
            erreur(f"{nom} : hauteur {h:.4f}")
        print(f"CONTROLE {nom} : tête (menton -> sommet du bonnet) {t_mes:.4f} m · têtes mesurées {h / t_mes:.2f} "
              f"(visé {pr.tetes}) · correction d'échelle du groupe de la tête {info['correction_tete']:.4f} "
              f"(crâne et coiffure construits pour T = {info['T_construction']:.4f} m)")
        a, b = personnage.tranche_x(pieces, {"sweat", "manche"}, pr.epaule.z)
        a2, b2 = personnage.tranche_x(pieces, {"sweat"}, pr.epaule.z)
        print(f"CONTROLE {nom} : largeur d'épaules (coupe à la couture, z {pr.epaule.z:.3f} m) "
              f"sweat et manches {b - a:.4f} m · sweat seul {b2 - a2:.4f} m (épaules visées {2 * pr.W:.3f})")
        entre = min([p.z for pc in pieces if pc.famille == "bassin" for p in pc.v]
                    or [pc.v[s].z for pc in pieces for s in pc.soude])         # A07 : short d'un seul tenant
        print(f"CONTROLE {nom} : jambes (sol -> entrejambe) {pr.L:.3f} m · bas du bassin du short {entre:.4f} m · "
              f"genou {pr.genou:.3f} · ourlet du short {pr.ourlet:.3f} · haut des chaussettes "
              f"{personnage.config()['jambes']['chaussette_haut'] * pr.L:.3f} · cou et torse {pr.C:.3f} m · bras "
              f"{pr.B:.3f} m · main {pr.main:.3f} m · basket {pr.P:.3f} m")
        par = {}
        for pc in pieces:
            par[pc.famille] = par.get(pc.famille, 0) + pc.triangles()
        tri = sum(par.values())
        ok_t = tri <= cf["triangles_max"]
        print(f"TRIANGLES {nom} : {tri} (lissé : ombrage lisse sur le maillage final, aucun modificateur) / "
              f"{cf['triangles_max']} -> {'OK' if ok_t else 'ERREUR'} · "
              + " · ".join(f"{k} {v}" for k, v in sorted(par.items(), key=lambda x: -x[1])))
        if not ok_t:
            erreur(f"{nom} : {tri} triangles")
        mats = sorted({pc.mat for pc in pieces})
        print(f"MATERIAUX {nom} : " + " · ".join(
            f"{m} {personnage.materiaux_cfg()[m]['couleur']} r {personnage.materiaux_cfg()[m]['rugosite']}"
            for m in mats))
        pen = personnage.penetrations(pieces)
        pire = pen[0] if pen else (0.0, "-", "-", None)
        ok_p = pire[0] <= cf["penetration_max"]
        print(f"PENETRATION {nom} : hors emboîtements voulus, max {pire[0] * 1000:.2f} mm ({pire[1]} dans {pire[2]}) "
              f"/ {cf['penetration_max'] * 1000:g} mm -> {'OK' if ok_p else 'ERREUR'} · paires qui se touchent : "
              f"{len(pen)}")
        for d, a_, b_, p in pen[:6]:
            print(f"PENETRATION {nom} :   {a_} dans {b_} : {d * 1000:.2f} mm en ({p.x:+.3f} ; {p.y:+.3f} ; {p.z:.3f})")
        if not ok_p:
            erreur(f"{nom} : pénétration {pire[0] * 1000:.2f} mm ({pire[1]} dans {pire[2]})")
        vis = {az: personnage.visibilite_verres(pieces, info, az) for az in (0.0, 45.0, -45.0)}
        y_mont = info["y_monture"]
        y_vis = min(p.y for pc in pieces if pc.famille == "tete" for p in pc.v)
        ok_v = all(v >= cf["visibilite_verres"] for az in (0.0, 45.0) for v in vis[az].values())
        print(f"VERRES {nom} : monture à y {y_mont:+.4f}, visage à y {y_vis:+.4f} (verres devant la tête de "
              f"{(y_vis - y_mont) * 1000:.1f} mm) · rayons qui touchent d'abord le verre : de face "
              f"L {vis[0.0]['L']:.0%} R {vis[0.0]['R']:.0%} · 3/4 (côté gauche) L {vis[45.0]['L']:.0%} R "
              f"{vis[45.0]['R']:.0%} · 3/4 (côté droit) L {vis[-45.0]['L']:.0%} R {vis[-45.0]['R']:.0%} / "
              f"{cf['visibilite_verres']:.0%} -> {'OK' if ok_v else 'ERREUR'}")
        if not ok_v:
            erreur(f"{nom} : verres peu visibles {vis}")
        tab[nom] = {"hauteur": h, "tetes": h / t_mes, "epaules": b - a, "sweat": b2 - a2, "triangles": tri,
                    "penetration": pire[0], "vis": vis, "entrejambe": entre}
    return tab


def informations(res):
    """Pour A07 et A08 : assise du fauteuil rapportée aux jambes, bras levé rapporté aux mangas."""
    ex = maison.extras_assise(PIECE, "fauteuil")
    h_assise = ex["hauteur_m"]
    m, pavs = meubles.parties_monde(PIECE)["bibliotheque"]
    etageres = sorted(p["monde"][1][2] for p in pavs if p["cle"].startswith("etagere_"))
    mg = petits_objets.noeuds(PIECE)["mangas"]["monde"]
    bandes = sorted({(round(petits_objets.boite([q])[0][2], 3), round(petits_objets.boite([q])[1][2], 3)) for q in mg})
    fm, fpav = meubles.parties_monde(PIECE)["fauteuil"]
    cles = {p["cle"]: p["monde"] for p in fpav}
    regard = ex["regard"]
    # profondeur utile de l'assise le long du regard (glTF x = Blender x) : avant du coussin d'assise -> avant
    # du coussin de dossier
    assise = [b for k, b in cles.items() if k.startswith("coussin_") and abs(b[1][2] - h_assise) < 0.02]
    dossier = [b for k, b in cles.items() if "dossier" in k]
    prof = None
    if assise and dossier and abs(regard[0]) > 0.5:
        s = 1.0 if regard[0] > 0 else -1.0
        avant = max(b[1][0] for b in assise) if s > 0 else -min(b[0][0] for b in assise)
        fond = max(b[1][0] for b in dossier) if s > 0 else -min(b[0][0] for b in dossier)
        prof = avant - fond
    print(f"FAUTEUIL assise à {h_assise:.3f} m (extra assise) · profondeur utile de l'assise "
          f"{'?' if prof is None else f'{prof:.3f} m'} · pavés {sorted(cles)}")
    print(f"PORTEE étagères de la bibliothèque (dessus) {', '.join(f'{z:.3f}' for z in etageres)} m · mangas (bas … "
          f"haut des séries) {', '.join(f'{a:.3f} … {b:.3f}' for a, b in bandes)} m")
    out = {}
    for nom, r in res.items():
        pr = r["pr"]
        cuisse = pr.L - pr.genou
        rc = personnage.config()["short"]["jambe_rayon_haut"] * pr.W
        # assis : cuisse horizontale posée sur le coussin (dessous du short à h_assise), genou au bord
        z_genou_assis = h_assise + rc
        bas_jambe = pr.genou                    # sol -> genou, basket comprise, debout
        vide = z_genou_assis - bas_jambe
        etat = "pieds au sol" if vide <= 0 else "pieds dans le vide"
        print(f"FAUTEUIL {nom} : assise {h_assise:.2f} m / jambes {pr.L:.2f} m = {h_assise / pr.L:.2f} · bas de "
              f"jambe (sol -> genou, basket comprise) {bas_jambe:.3f} m · genou assis à {z_genou_assis:.3f} m -> "
              f"{etat} ({vide * 100:+.1f} cm) · cuisse (entrejambe -> genou) {cuisse:.3f} m"
              + ("" if prof is None else f" / profondeur d'assise {prof:.3f} m ({cuisse / prof:.0%})"))
        z_ep = pr.epaule.z
        haut = z_ep + pr.B + pr.main
        lignes = []
        for a, b in bandes:
            et = "atteint le haut" if haut >= b else ("atteint le bas" if haut >= a else "n'atteint pas")
            lignes.append(f"{a:.3f} … {b:.3f} : {et} ({(haut - a) * 100:+.1f} cm / bas)")
        print(f"PORTEE {nom} : bras levé à la verticale, épaule {z_ep:.3f} + bras {pr.B:.3f} + main {pr.main:.3f} "
              f"= {haut:.3f} m · " + " · ".join(lignes))
        out[nom] = {"vide": vide, "haut": haut, "etat": etat}
    return out


# ====================================================================== aperçus : outils

def placer(r, x, y, rot_deg):
    r["racine"].location = (x, y, 0.0)
    r["racine"].rotation_euler = (0.0, 0.0, math.radians(rot_deg))


def camera_vue(cam, azimut_deg, cible, hauteur_m, taille, elevation_deg=0.0):
    """Caméra orthographique tournée de azimut_deg autour de Z depuis la face (personnage tourné vers −Y : la
    caméra de face est au sud), inclinée de elevation_deg vers le bas."""
    a = math.radians(azimut_deg)
    e = math.radians(elevation_deg)
    cam.rotation_euler = (math.radians(90.0) - e, 0.0, a)
    d = Vector((-math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e)))
    cam.location = Vector(cible) - d * 10.0
    cam.data.type = "ORTHO"
    cam.data.sensor_fit = "VERTICAL" if taille[1] >= taille[0] else "HORIZONTAL"
    cam.data.ortho_scale = hauteur_m if taille[1] >= taille[0] else hauteur_m * taille[0] / taille[1]
    cam.data.clip_start = 0.1
    cam.data.clip_end = 30.0


def coller(chemin, images, separation=8, fond=1.0):
    """Images (h, w, 3) dans [0, 1] de même hauteur, côte à côte sur fond blanc."""
    import numpy as np
    h = max(i.shape[0] for i in images)
    w = sum(i.shape[1] for i in images) + separation * (len(images) - 1)
    out = np.full((h, w, 3), fond)
    x = 0
    for i in images:
        out[:i.shape[0], x:x + i.shape[1]] = i
        x += i.shape[1] + separation
    return coupe.ecrire_png(chemin, out)


def lire01(chemin, supprimer=True):
    px = coupe.lire_png_srgb(chemin)
    if px.max() > 1.5:
        px = px / 255.0
    if supprimer:
        os.remove(chemin)
    return px


def studio(scene, col):
    """Fond uni clair, sol clair qui reçoit l'ombre, lumière douce (soleil large + ambiance forte)."""
    apercu.monde(scene, ciel=FOND_STUDIO, ambiance=AMBIANCE_STUDIO, force=0.75)
    sol = bpy.data.objects.get("APERCU_sol_studio")
    if sol is None:
        bpy.ops.mesh.primitive_circle_add(vertices=64, radius=2.5, fill_type="NGON", location=(0, 0, -0.0005))
        sol = bpy.context.active_object
        sol.name = "APERCU_sol_studio"
        for c in list(sol.users_collection):
            c.objects.unlink(sol)
        col.objects.link(sol)
        sol.data.materials.append(materiaux.pbr_materiau("APERCU_MAT_sol_studio", couleur=SOL_STUDIO, rugosite=0.95))
    cle = apercu.soleil("APERCU_soleil_studio", col, energie=2.6, rotation_deg=(42.0, 0.0, -35.0))
    cle.data.angle = math.radians(25.0)
    contre = apercu.soleil("APERCU_contre_studio", col, energie=1.2, rotation_deg=(55.0, 0.0, 150.0))
    contre.data.angle = math.radians(30.0)
    return [sol, cle, contre]


# ====================================================================== salon importé, lumières, masques

def importer_salon():
    col = outils.collection(COL_SALON)
    lc = bpy.context.view_layer.layer_collection.children[COL_SALON]
    bpy.context.view_layer.active_layer_collection = lc
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=SALON_BRUT)
    objs = [o for o in bpy.data.objects if o not in avant]
    for o in objs:
        for c in list(o.users_collection):
            if c != col:
                c.objects.unlink(o)
        if o.name not in col.objects:
            col.objects.link(o)
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection
    print(f"APERCU salon importé : export/brut/salon.glb ({len(objs)} objets, tel quel)")
    coupe.ao_dans_couleur([o for o in objs if o.type == "MESH"])
    return objs


def materiau_emission(nom, couleur):
    m = bpy.data.materials.get(nom)
    if m is None:
        m = bpy.data.materials.new(nom)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = (*[pbr.srgb_vers_lineaire(c) for c in hex01(couleur)], 1.0)
        e.inputs["Strength"].default_value = 1.0
        s = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(e.outputs["Emission"], s.inputs["Surface"])
    return m


def hex01(h):
    return [int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]


def classe(o, m, mesure):
    """Classe de masque d'un emplacement de matériau : pièces du personnage mesuré, autres personnages, sol et
    mur du salon (statique)."""
    if m is None:
        return None
    if o.name.startswith("personnage_"):
        if not o.name.startswith(f"personnage_{mesure}__") and mesure is not None:
            return "autre_perso"
        k = m.name.replace("MAT_personnage_", "")
        return k if k in MASQUES else "autre_perso"
    if o.name.endswith("__statique"):
        n = m.name.lower()
        if "sol" in n or "parquet" in n:
            return "sol"
        if "mur" in n or "brique" in n:
            return "mur"
    return None


def rendre_masque(scene, cam, chemin, visibles, mesure=None):
    """Rendu d'identification (émission plate par classe, le reste en noir) : {classe: pixels intérieurs}."""
    import numpy as np
    noir = materiau_emission("MASQUE_noir", "#000000")
    etats = []
    for o in visibles:
        if o.type != "MESH":
            continue
        slots = list(o.material_slots)
        etats.append((o, [s.material for s in slots], [s.link for s in slots]))
        for s in slots:
            cl = classe(o, s.material, mesure)
            s.link = "OBJECT"
            s.material = materiau_emission(f"MASQUE_{cl}", MASQUES[cl]) if cl in MASQUES else noir
    vt, ech, filtre, monde = (scene.view_settings.view_transform, scene.eevee.taa_render_samples,
                              scene.render.filter_size, scene.world)
    scene.view_settings.view_transform = "Standard"
    scene.eevee.taa_render_samples = 1
    scene.render.filter_size = 0.0
    apercu.monde(scene, ciel="#000000", ambiance="#000000", force=0.0)
    apercu.rendre(scene, cam, chemin, [o for o in visibles if o.type == "MESH"])
    scene.view_settings.view_transform, scene.eevee.taa_render_samples = vt, ech
    scene.render.filter_size, scene.world = filtre, monde
    for o, mats, links in etats:
        for s, m, lk in zip(o.material_slots, mats, links):
            s.material = m
            s.link = lk
    px = lire01(chemin)
    classes = {}
    for k, c in MASQUES.items():
        m = np.abs(px - np.array(c and hex01(c))).max(axis=2) < SEUIL_MASQUE
        inter = m.copy()
        inter[1:, :] &= m[:-1, :]
        inter[:-1, :] &= m[1:, :]
        inter[:, 1:] &= m[:, :-1]
        inter[:, :-1] &= m[:, 1:]
        classes[k] = inter
    return classes


def mesures(fichier, classes, etiquette):
    """Lignes MESURE : clarté et chroma OKLab moyens (moyenne linéaire) des pixels intérieurs ; sol et mur pris
    dans la fenêtre autour des personnages."""
    import numpy as np
    px = lire01(os.path.join(APERCUS, fichier), supprimer=False)
    perso = classes["sweat"] | classes["short"] | classes["bonnet"] | classes["verres"]
    ys, xs = np.nonzero(perso)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    dy, dx = (y1 - y0) * FENETRE_MESURE, (x1 - x0) * FENETRE_MESURE
    fen = np.zeros_like(perso)
    fen[max(0, int(y0 - dy)):int(y1 + dy) + 1, max(0, int(x0 - dx)):int(x1 + dx) + 1] = True
    res = {}
    for nom in ("sweat", "short", "bonnet", "verres", "sol", "mur"):
        m = classes[nom] & fen if nom in ("sol", "mur") else classes[nom]
        n = int(m.sum())
        if n == 0:
            print(f"MESURE {etiquette} {nom} ({fichier}) : aucun pixel")
            continue
        lab = pbr.lineaire_vers_oklab(pbr.srgb_vers_lineaire(px[m]).mean(axis=0))
        res[nom] = lab
        print(f"MESURE {etiquette} {nom} ({fichier}) : {n} pixels · OKLab L {lab[0]:.3f} a {lab[1]:+.3f} b "
              f"{lab[2]:+.3f} · chroma {math.hypot(lab[1], lab[2]):.3f}")
    for a in ("sweat", "short", "bonnet", "verres"):
        for b in ("sol", "mur"):
            if a in res and b in res:
                de = math.sqrt(sum((res[a][i] - res[b][i]) ** 2 for i in range(3)))
                print(f"MESURE {etiquette} écart {a} / {b} : ΔL {res[a][0] - res[b][0]:+.3f} · ΔE OKLab {de:.3f}")
    return res


# ====================================================================== aperçus

def objets_variante(r):
    return list(r["objets"])


def apercus(res, salon):
    scene = bpy.context.scene
    outils.vider_collection(COL_APERCU)
    col = outils.collection(COL_APERCU)
    os.makedirs(APERCUS, exist_ok=True)
    os.makedirs(TMP, exist_ok=True)
    cam = apercu.camera("APERCU_camera", col)
    noms = list(res)

    # ---- planches : face, 3/4, profil, dos ; studio ; même échelle pour les trois
    apercu.regler_rendu(scene, taille=TAILLE_VUE, echantillons=64)
    st = studio(scene, col)
    for nom in noms:
        r = res[nom]
        placer(r, 0.0, 0.0, 0.0)
        vues = []
        for vue, az in VUES_PLANCHE:
            camera_vue(cam, az, (0.0, 0.0, HAUTEUR_PLANCHE_M / 2 - 0.04), HAUTEUR_PLANCHE_M, TAILLE_VUE)
            ch = os.path.join(TMP, f"planche_{vue}.png")
            apercu.rendre(scene, cam, ch, objets_variante(r) + st)
            vues.append(lire01(ch))
        coller(os.path.join(APERCUS, f"planche_{nom.lower()}.png"), vues)

    # ---- tête de V2, 3/4, gros plan
    r = res["V2"] if "V2" in res else res[noms[0]]
    pr = r["pr"]
    apercu.regler_rendu(scene, taille=TAILLE_TETE, echantillons=64)
    camera_vue(cam, 35.0, (0.0, 0.0, pr.menton + 0.36 * pr.T), pr.T * 1.25, TAILLE_TETE, elevation_deg=8.0)
    apercu.rendre(scene, cam, os.path.join(APERCUS, "tete.png"), objets_variante(r) + st)
    print(f"APERCU tete.png : {r['racine'].name} · 3/4 (azimut 35°, élévation 8°) · cadre {pr.T * 1.25:.3f} m de haut")

    # ---- comparaison : côte à côte, même échelle, devant les silhouettes grises de la bibliothèque et du fauteuil
    apercu.regler_rendu(scene, taille=TAILLE_APERCU, echantillons=64)
    gris = materiaux.pbr_materiau("APERCU_MAT_silhouette", couleur=GRIS_SILHOUETTE, rugosite=0.95)
    sil = []
    for meuble, x0 in (("bibliotheque", 1.25), ("fauteuil", -1.25)):
        m, pavs = meubles.parties_monde(PIECE)[meuble]
        for p in meubles.parties(m):
            (a, b) = p["boite"]
            o = outils.boite(f"APERCU_sil_{meuble}_{p['cle']}", Vector(a) + Vector((x0, 0.55, 0.0)),
                             Vector(b) + Vector((x0, 0.55, 0.0)), col, chanfrein=0.0, materiau=gris)
            sil.append(o)
    xs = [(i - (len(noms) - 1) / 2) * ECART_COMPARAISON_M for i in range(len(noms))]
    for nom, x in zip(noms, xs):
        placer(res[nom], x, 0.0, 0.0)
    textes = []
    for nom, x in zip(noms, xs):
        t = coupe.texte(f"APERCU_txt_{nom}", f"{nom} · {res[nom]['pr'].H:.2f} m".replace(".", ","), col,
                        (x, -0.3, res[nom]["pr"].H + 0.09), taille=0.075)
        t.rotation_euler = (math.radians(90.0), 0.0, 0.0)        # debout, face à la caméra
        textes.append(t)
    camera_vue(cam, 0.0, (0.0, 0.0, 1.0), 2.15, TAILLE_APERCU, elevation_deg=4.0)
    visibles = [o for nom in noms for o in objets_variante(res[nom])] + sil + st + textes
    apercu.rendre(scene, cam, os.path.join(APERCUS, "comparaison.png"), visibles)
    print(f"APERCU comparaison.png : variantes en x {', '.join(f'{x:+.2f}' for x in xs)} · silhouettes grises "
          f"(pavés de maison.json) : bibliothèque (1,9 m) à droite, fauteuil (assise 0,45 m) à gauche, 0,55 m derrière")
    for o in sil + textes:
        bpy.data.objects.remove(o)

    # ---- salon de jour : caméra de la pièce, les trois variantes côte à côte vers le centre
    apercu.regler_rendu(scene, taille=TAILLE_APERCU)
    apercu.monde(scene)
    soleil = apercu.soleil("APERCU_soleil_iso", col)
    cam_c = maison.camera_piece(PIECE)
    facteurs = maison.led_intensite(PIECE)
    lampes = coupe.lampes_led({"vides": [o for o in salon if "__lumiere_led_" in o.name]}, col)
    led = next(o for o in salon if o.name.endswith("__led"))
    bsdf = [n for m in led.data.materials for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]
    for b in bsdf:
        b.inputs["Emission Strength"].default_value *= facteurs["jour"]
    for lo in lampes:
        lo.data.energy *= facteurs["jour"]
    murs = [o for o in salon if o.type == "MESH" and "__zone_clic" not in o.name]
    vb, _ = maison.vers_camera(cam_c["azimut_deg"], cam_c["elevation_deg"])
    f = Vector((vb[0], vb[1], 0.0)).normalized()                # vers la caméra
    cote = Vector((-f.y, f.x, 0.0))
    rot = math.degrees(math.atan2(f.x, -f.y))
    wp = next(w for w in maison.points_de_passage(PIECE) if w["nom"] == "apparition")
    c0 = Vector((wp["position"][0], wp["position"][1], 0.0)) + f * AVANCEE_SALON_M
    places = {}
    for i, nom in enumerate(noms):
        p = c0 + cote * ((i - (len(noms) - 1) / 2) * ECART_SALON_M)
        placer(res[nom], p.x, p.y, rot)
        places[nom] = p
    bpy.context.view_layer.update()
    coupe.camera_de(cam, cam_c, TAILLE_APERCU)
    perso = [o for nom in noms for o in objets_variante(res[nom])]
    apercu.rendre(scene, cam, os.path.join(APERCUS, "salon.png"), murs + perso + [soleil] + lampes)
    print(f"APERCU salon.png : caméra de la pièce, jour · variantes autour du wp apparition {tuple(wp['position'][:2])} avancé de {AVANCEE_SALON_M} m vers la caméra, "
          f"face à la caméra (rotation {rot:.1f}°), écart {ECART_SALON_M} m : "
          + " · ".join(f"{n} ({p.x:+.2f} ; {p.y:+.2f})" for n, p in places.items()))
    obstacles(res, places)
    cl = rendre_masque(scene, cam, os.path.join(TMP, "masque.png"), murs + perso, None)
    lum = mesures("salon.png", cl, "jour")
    os.rmdir(TMP)
    return lum


def obstacles(res, places):
    """Les variantes posées dans salon.png ne touchent aucun pavé de meuble (information)."""
    pav = [(f"{n}/{p['cle']}", p["monde"]) for n, (m, ps) in meubles.parties_monde(PIECE).items()
           if m["type"] != "tapis" for p in ps]
    for nom, r in res.items():
        mw = r["racine"].matrix_world
        pts = [mw @ p for pc in r["pieces"] for p in pc.v]
        best = (1e9, None)
        for nm, (a, b) in pav:
            for p in pts[::7]:
                dx = max(a[0] - p.x, 0.0, p.x - b[0])
                dy = max(a[1] - p.y, 0.0, p.y - b[1])
                dz = max(a[2] - p.z, 0.0, p.z - b[2])
                d = math.sqrt(dx * dx + dy * dy + dz * dz)
                if d < best[0]:
                    best = (d, nm)
        print(f"SALON {nom} : meuble le plus proche {best[1]} à {best[0]:.3f} m"
              + (" -> ERREUR (contact)" if best[0] <= 0.0 else ""))
        if best[0] <= 0.0:
            erreur(f"salon.png : {nom} touche {best[1]}")


def references(res):
    """HORS DÉPÔT : chaque image de référence à côté de la variante la plus proche, même hauteur d'image."""
    import numpy as np
    if not os.path.isdir(REFERENCES):
        print(f"APERCU references.png : dossier des références absent, sauté")
        return
    fichiers = sorted(f for f in os.listdir(REFERENCES) if f.lower().endswith(".png"))
    scene = bpy.context.scene
    col = outils.collection(COL_APERCU)
    cam = apercu.camera("APERCU_camera", col)
    st = studio(scene, col)
    os.makedirs(TMP, exist_ok=True)
    images = []
    for fic, nom in zip(fichiers, REFERENCES_VERS):
        img = bpy.data.images.load(os.path.join(REFERENCES, fic))
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, img.channels)[::-1, :, :3]
        bpy.data.images.remove(img)
        H = HAUTEUR_REFERENCES_PX
        W = int(round(w * H / h))
        iy = np.minimum((np.arange(H) * h / H).astype(int), h - 1)
        ix = np.minimum((np.arange(W) * w / W).astype(int), w - 1)
        ref = px[iy][:, ix]
        r = res[nom]
        placer(r, 0.0, 0.0, 0.0)
        taille = (W, H)
        apercu.regler_rendu(scene, taille=taille, echantillons=64)
        camera_vue(cam, AZIMUT_REFERENCES, (0.0, 0.0, r["pr"].H / 2), r["pr"].H * 1.08, taille)
        cam.data.sensor_fit = "VERTICAL"
        cam.data.ortho_scale = r["pr"].H * 1.08
        ch = os.path.join(TMP, "ref.png")
        apercu.rendre(scene, cam, ch, objets_variante(r) + st)
        images += [ref, lire01(ch)]
        print(f"APERCU references.png : {fic} -> {nom}")
    os.makedirs(HORS_DEPOT, exist_ok=True)
    coller(os.path.join(HORS_DEPOT, "references.png"), images, separation=12)
    os.rmdir(TMP)


# ====================================================================== principal

def main():
    # A09 : même usage que a06_personnage.py ; son aperçu salon.png montre le salon d'avant A09 (archive)
    print("ERREUR a05_personnage.py est retiré de la chaîne depuis A09 (module importé par a06, a07 et a08_personnage.py) : "
          "lancer a08_personnage.py")
    raise SystemExit(1)


def main_a05():
    personnage.figer("figees_avant_a06")          # A06 : valeurs d'A05 (maison.json), sorties inchangées
    outils.nouvelle_scene()
    print(f"[a05] Blender {bpy.app.version_string} · maison.json version {maison.version()} · variantes "
          f"{', '.join(personnage.variantes())}")
    if maison.version() != 2:
        outils.erreur(f"maison.json version {maison.version()} (2 attendue)")
    res, _ = construire()
    sig1 = {n: personnage.empreinte(r["pieces"]) for n, r in res.items()}
    outils.nouvelle_scene()
    res, mats = construire()
    sig2 = {n: personnage.empreinte(r["pieces"]) for n, r in res.items()}
    for n in res:
        a, b = sig1[n], sig2[n]
        print(f"IDEMPOTENCE {n} : 1re construction {a[0]} ({a[1]} sommets, {a[2]} triangles, "
              f"{len(res[n]['pieces'])} pièces) · 2e {b[0]} ({b[1]} sommets, {b[2]} triangles) -> "
              + ("identiques" if a == b else "DIFFÉRENTES"))
        if a != b:
            erreur(f"{n} : construction non idempotente")
    controles(res)
    informations(res)
    salon = importer_salon()
    apercus(res, salon)
    references(res)
    for nom, r in res.items():
        placer(r, 0.0, 0.0, 0.0)
    outils.sauvegarder(BLEND)
    if erreurs:
        print(f"[a05] {len(erreurs)} ERREUR(S)")
        raise SystemExit(1)
    print("[a05] terminé")


if __name__ == "__main__":
    main()
