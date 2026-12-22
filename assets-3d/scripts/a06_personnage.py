"""A06 — personnage fini : variante retenue (V2) détaillée, triangles répartis, carte de normales 512², export de
personnage.glb SANS squelette (A07) ni animation (A08).

Depuis A07, ce script est retiré de la chaîne : a07_personnage.py importe ses fonctions et exporte personnage.glb ;
apercus/a06/ est une archive figée.

Tout vient du bloc `personnage` de maison.json (dont `details`), lu par lib/personnage.py. Les valeurs d'A05 restent
dans `personnage.figees_avant_a06` : a05_personnage les relit et garde ses sorties.

Deux passages, lancés par reconstruire.sh :
  1. sans option, après a05_personnage : construit deux fois et compare (IDEMPOTENCE), contrôle, écrit la carte de
     normales et le GLB brut ;
  2. `-- --relire`, après l'optimisation : relit export/brut/personnage.glb et export/personnage.glb dans une scène
     vide, les compare à la géométrie construite (RELECTURE), puis rend tous les aperçus DEPUIS le GLB optimisé et
     mesure la lumière. Son journal est ajouté à a06_personnage.log.

Produit (chemins relatifs à assets-3d/) :
  blend/a06_personnage.blend, blend/a06_tmp/          travail (non versionnés)
  blend/textures/personnage/personnage_normale.png    carte de normales (OpenGL), et personnage_hauteur.png (contrôle)
  export/brut/personnage.glb                          export brut ; optimisé par reconstruire.sh -> export/personnage.glb
  apercus/a06/planche.png, details.png, avant_apres.png, salon_jour.png, salon_nuit.png
  HORS DÉPÔT : ../a06_hors_depot/references.png (à côté du dépôt), sauté si ../references_personnage/ n'existe pas.

Lancement (voir reconstruire.sh et CONVENTIONS §1), depuis la racine du dépôt :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/a06_personnage.py [-- --relire]

Les seules valeurs du script sont celles des aperçus (cadrages, tailles d'image, éclairage du studio).
"""

import hashlib
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "lib"))

import a05_personnage as a05  # noqa: E402
import apercu  # noqa: E402
import coupe  # noqa: E402
import export  # noqa: E402
import maison  # noqa: E402
import outils  # noqa: E402
import palette  # noqa: E402
import pbr  # noqa: E402
import personnage  # noqa: E402

PIECE = "salon"
ASSETS = os.path.dirname(ICI)
DEPOT = os.path.dirname(ASSETS)
BLEND = os.path.join(ASSETS, "blend", "a06_personnage.blend")
CACHE = os.path.join(ASSETS, "blend", "textures", "personnage")
TMP = os.path.join(ASSETS, "blend", "a06_tmp")
BRUT = os.path.join(ASSETS, "export", "brut", "personnage.glb")
OPTIMISE = os.path.join(ASSETS, "export", "personnage.glb")
APERCUS = os.path.join(ASSETS, "apercus", "a06")
REFERENCES = a05.REFERENCES                                                       # hors dépôt
HORS_DEPOT = os.path.join(os.path.dirname(DEPOT), "a06_hors_depot")               # hors dépôt
COL_APERCU = "APERCU_A06"

# aperçus : cadrages (m), tailles (px), lumière du studio
TAILLE_VUE = (400, 620)
HAUTEUR_VUE_M = 1.36
VUES = (("face", 0.0), ("trois_quarts", 40.0), ("profil", 90.0), ("dos", 180.0))
VUES_AVANT_APRES = (("face", 0.0), ("trois_quarts", 40.0))
TAILLE_DETAIL = (640, 480)
EXPOSITION_STUDIO = 0.55
CLE_STUDIO = {"energie": 3.6, "rotation": (48.0, 0.0, -55.0), "angle": 12.0}
TAILLE_SALON = a05.TAILLE_APERCU
NUIT = {"ciel": "#0B0F1C", "ambiance": "#0B0F1C", "force": 0.02}                   # comme salon_nuit.png d'A04
# references.png : azimut de la vue et place du personnage dans chaque image (haut et bas, part de la hauteur),
# dans l'ordre des noms de fichier
CADRES_REFERENCES = ((30.0, 0.064, 0.989), (12.0, 0.048, 0.984), (0.0, 0.014, 0.975))
HAUTEUR_REFERENCES_PX = 620

erreurs = []


def erreur(msg):
    print(f"ERREUR {msg}")
    erreurs.append(msg)


# ====================================================================== construction

def ecrire_cartes(c):
    """Carte de normales (celle du GLB) et carte de hauteur (contrôle de la convention, verification.py)."""
    import numpy as np
    h = c["hauteur"]
    h = (h - h.min()) / (h.max() - h.min())
    normale = os.path.join(CACHE, "personnage_normale.png")
    coupe.ecrire_png(normale, c["normale"][::-1])
    coupe.ecrire_png(os.path.join(CACHE, "personnage_hauteur.png"), np.repeat(h[::-1, :, None], 3, 2))
    img = bpy.data.images.load(normale, check_existing=False)
    img.name = "personnage_normale"
    img.colorspace_settings.name = "Non-Color"
    return img


def construire():
    nom = personnage.config()["variante_retenue"]
    pr, pieces, info = personnage.construire_pieces(nom)
    c = personnage.cartes(pieces)
    emp = personnage.empreinte(pieces)
    h = hashlib.sha256()
    for pc in pieces:
        h.update(";".join("%.6f,%.6f" % q for f in pc.uv for q in f).encode())
    h.update((c["normale"] * 255.0).round().astype("uint8").tobytes())
    return nom, pr, pieces, info, c, (*emp, h.hexdigest()[:16])


# ====================================================================== contrôles

def articulations(pr):
    """Centres des anneaux d'articulation (repère Blender, côté gauche ; le droit en miroir sur X)."""
    coude = pr.epaule + pr.dir_bras * (0.5 * pr.B)
    x = pr.x_jambe
    return {"cou": Vector((0.0, 0.0, pr.menton)), "epaule": pr.epaule, "coude": coude, "poignet": pr.poignet,
            "hanche": Vector((x, 0.0, pr.L)), "genou": Vector((x, 0.0, pr.genou)), "cheville": Vector((x, 0.0, pr.cheville)),
            "pointe_pied": Vector((x, (personnage.config()["baskets"]["axe_cheville"] - 1.0) * pr.P, pr.semelle))}


def controles(nom, pr, pieces, info, c):
    r = {"pr": pr, "pieces": pieces, "info": info}
    tab = a05.controles({nom: r})                       # mêmes contrôles et mêmes seuils qu'A05 (budget d'A06)
    erreurs.extend(a05.erreurs)
    d = personnage.details()
    tri = sum(pc.triangles() for pc in pieces)
    if tri > d["budget"]["triangles_arret"]:
        erreur(f"clause d'arrêt : {tri} triangles > {d['budget']['triangles_arret']}")
    print("NOEUDS " + " · ".join(f"personnage__{k} {len(l)} pièces, {sum(p.triangles() for p in l)} triangles"
                                 for k, l in personnage.groupes(pieces).items()))
    dens = d["textures"]["densite"]
    print(f"[uv] carte {d['textures']['normale_px']} px · {len(c['ilots'])} îlots sans chevauchement · occupation "
          f"{c['occupation']:.0%} · " + " · ".join(
              f"{i['pc'].nom} {i['w']}×{i['h']} px ({dens * d['textures']['densites'][i['pc'].famille]:.0f} px/m)"
              for i in c["ilots"] if not i["pc"].nom.endswith(".R")))
    for k, p in articulations(pr).items():
        print(f"ARTICULATION {k} : ({p.x:+.4f} ; {p.y:+.4f} ; {p.z:.4f}) m (Blender, côté gauche)")
    a05.informations({nom: r})
    return tab


# ====================================================================== relecture du GLB

def importer(chemin, collection):
    col = outils.collection(collection)
    avant = set(bpy.data.objects)
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children[collection]
    bpy.ops.import_scene.gltf(filepath=chemin, disable_bone_shape=True)
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection
    bpy.context.view_layer.update()
    return [o for o in bpy.data.objects if o not in avant]


def relire(chemin, pieces, etiquette, autres=()):
    """Compare un GLB relu dans une scène vide à la géométrie construite : sommets (dans les deux sens), triangles et
    matériaux par nœud, UV au centre des faces à relief, pixels de la carte de normales. autres : nœuds maillés en plus (A08 :
    manga), non comparés ici ; une armature animée est ramenée au repos."""
    import numpy as np
    outils.nouvelle_scene()
    objs = {o.name: o for o in importer(chemin, "RELU") if o.name not in autres}
    for o in objs.values():
        if o.type == "ARMATURE" and o.animation_data:
            o.animation_data_clear()
            for pb in o.pose.bones:
                pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    lim = personnage.details()["budget"]["ecart_reimport_m"]
    attendus = {f"personnage__{k}": l for k, l in personnage.groupes(pieces).items()}
    if set(objs) != set(attendus) | {"personnage__racine"}:
        erreur(f"relecture {etiquette} : nœuds {sorted(objs)}")
        return
    ecart = ecart_uv = 0.0
    for nom, lot in attendus.items():
        o = objs[nom]
        me, mw = o.data, o.matrix_world
        lus = [mw @ v.co for v in me.vertices]
        faits = [p for pc in lot for p in pc.v]
        for a, b in ((lus, faits), (faits, lus)):
            t = KDTree(len(b))
            for i, p in enumerate(b):
                t.insert(p, i)
            t.balance()
            ecart = max(ecart, max(t.find(p)[2] for p in a))
        me.calc_loop_triangles()
        nt, attendu = len(me.loop_triangles), sum(pc.triangles() for pc in lot)
        par_mat, par_att = {}, {}
        for lt in me.loop_triangles:
            k = me.materials[lt.material_index].name.replace("MAT_personnage_", "")
            par_mat[k] = par_mat.get(k, 0) + 1
        for pc in lot:
            par_att[pc.mat] = par_att.get(pc.mat, 0) + pc.triangles()
        if nt != attendu or par_mat != par_att:
            erreur(f"relecture {etiquette} {nom} : triangles {par_mat} (attendu {par_att})")
        # UV : coins relus contre coins construits à la même position (le plus proche en UV : les coutures en ont deux)
        coins = [(pc.v[s], uv) for pc in lot for f, q in zip(pc.f, pc.uv) for s, uv in zip(f, q)]
        t = KDTree(len(coins))
        for i, (p, _) in enumerate(coins):
            t.insert(p, i)
        t.balance()
        couche = me.uv_layers[0].data
        for lp in me.loops:
            u = couche[lp.index].uv
            proches = [coins[i][1] for _, i, _ in t.find_range(mw @ me.vertices[lp.vertex_index].co, lim)]
            ecart_uv = max(ecart_uv, min((math.hypot(u.x - a, u.y - b) for a, b in proches), default=1.0))
        for m in me.materials:
            v = personnage.materiaux_cfg()[m.name.replace("MAT_personnage_", "")]
            b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            e = max(abs(x - y) for x, y in zip(b.inputs["Base Color"].default_value, palette.hex_vers_lineaire(v["couleur"])))
            if e > 1e-3 or abs(b.inputs["Roughness"].default_value - v["rugosite"]) > 1e-3 or b.inputs["Metallic"].default_value:
                erreur(f"relecture {etiquette} : matériau {m.name} différent de maison.json (écart {e:.4f})")
    imgs = [i for i in bpy.data.images if i.size[0]]
    faite = coupe.lire_png_srgb(os.path.join(CACHE, "personnage_normale.png"))
    if len(imgs) != 1 or tuple(imgs[0].size) != faite.shape[1::-1]:
        erreur(f"relecture {etiquette} : images {[(i.name, tuple(i.size)) for i in imgs]}")
        return
    px = np.empty(faite.shape[0] * faite.shape[1] * 4, dtype=np.float32)
    imgs[0].pixels.foreach_get(px)
    lue = px.reshape(faite.shape[0], faite.shape[1], 4)[::-1, :, :3]
    diff = np.abs(lue - faite) * 255.0
    corr = [float(np.corrcoef(lue[:, :, i].ravel(), faite[:, :, i].ravel())[0, 1]) for i in (0, 1)]
    ok = ecart <= lim and ecart_uv <= 1.0 / faite.shape[0] and min(corr) >= personnage.details()["budget"]["correlation_normale"]
    print(f"RELECTURE {etiquette} : {os.path.basename(os.path.dirname(chemin))}/{os.path.basename(chemin)} · nœuds "
          f"{', '.join(sorted(objs))} · écart de position max {ecart * 1000:.4f} mm / {lim * 1000:g} mm · écart d'UV max "
          f"{ecart_uv * faite.shape[0]:.3f} texel · carte de normales {faite.shape[1]}×{faite.shape[0]} : écart moyen "
          f"{diff.mean():.2f}/255, corrélation R {corr[0]:.4f} G {corr[1]:.4f} · couleurs, rugosités et triangles par "
          f"matériau conformes -> {'OK' if ok else 'ERREUR'}")
    if not ok:
        erreur(f"relecture {etiquette}")


# ====================================================================== aperçus

def studio(scene, col):
    """Studio d'A05 (fond uni clair, sol qui reçoit l'ombre) avec une clé plus latérale, qui montre les côtes."""
    st = a05.studio(scene, col)
    cle = st[1]
    cle.data.energy = CLE_STUDIO["energie"]
    cle.data.angle = math.radians(CLE_STUDIO["angle"])
    cle.rotation_euler = [math.radians(a) for a in CLE_STUDIO["rotation"]]
    scene.view_settings.exposure = EXPOSITION_STUDIO
    return st


def vue(scene, cam, objs, azimut, cible, hauteur, taille, elevation=0.0):
    apercu.regler_rendu(scene, taille=taille, echantillons=64)
    a05.camera_vue(cam, azimut, cible, hauteur, taille, elevation_deg=elevation)
    cam.data.sensor_fit = "VERTICAL"
    cam.data.ortho_scale = hauteur
    ch = os.path.join(TMP, "vue.png")
    apercu.rendre(scene, cam, ch, objs)
    return a05.lire01(ch)


def apercus_studio(scene, col, cam, perso, avant, pr):
    import numpy as np
    st = studio(scene, col)
    mi = (0.0, 0.0, pr.H / 2 - 0.005)
    coupe_ = lambda ims: a05.coller(os.path.join(APERCUS, ims[0]), ims[1])      # noqa: E731
    coupe_(("planche.png", [vue(scene, cam, perso + st, az, mi, HAUTEUR_VUE_M, TAILLE_VUE) for _, az in VUES]))
    ims = []
    for _, az in VUES_AVANT_APRES:
        ims += [vue(scene, cam, o + st, az, mi, HAUTEUR_VUE_M, TAILLE_VUE) for o in (avant, perso)]
    coupe_(("avant_apres.png", ims))
    main = pr.poignet + pr.dir_bras * (0.42 * pr.main)
    details = ((35.0, (0.0, 0.0, pr.menton + 0.60 * pr.T), 0.98 * pr.T, 10.0),            # bonnet
               (62.0, tuple(main), 1.35 * pr.main, 8.0),                                  # main
               (48.0, (pr.x_jambe, -0.17 * pr.P, 0.40 * pr.P), 1.12 * pr.P, 18.0),        # basket
               (28.0, (0.0, 0.0, pr.z_bas_sweat - 0.02), 0.34, 6.0))                      # bas du sweat, short
    ims = [vue(scene, cam, perso + st, az, c, h, TAILLE_DETAIL, el) for az, c, h, el in details]
    sep = np.ones((8, 2 * TAILLE_DETAIL[0] + 8, 3))
    lignes = [np.concatenate([ims[i], np.ones((TAILLE_DETAIL[1], 8, 3)), ims[i + 1]], 1) for i in (0, 2)]
    coupe.ecrire_png(os.path.join(APERCUS, "details.png"), np.concatenate([lignes[0], sep, lignes[1]], 0))
    references(scene, cam, perso + st, pr)
    scene.view_settings.exposure = 0.0


def references(scene, cam, objs, pr):
    """HORS DÉPÔT : la V2 finie à côté de chaque image de référence, à la même taille et à la même place."""
    import numpy as np
    if not os.path.isdir(REFERENCES):
        print("APERCU references.png : dossier des références absent, sauté")
        return
    images = []
    fichiers = sorted(f for f in os.listdir(REFERENCES) if f.lower().endswith(".png"))
    for fic, (az, haut, bas) in zip(fichiers, CADRES_REFERENCES):
        px = coupe.lire_png_srgb(os.path.join(REFERENCES, fic))
        h, w = px.shape[:2]
        H = HAUTEUR_REFERENCES_PX
        L = int(round(w * H / h))
        ref = px[np.minimum((np.arange(H) * h / H).astype(int), h - 1)][:, np.minimum((np.arange(L) * w / L).astype(int), w - 1)]
        cadre = pr.H / (bas - haut)
        images += [ref, vue(scene, cam, objs, az, (0.0, 0.0, pr.H - cadre * (0.5 - haut)), cadre, (L, H))]
    os.makedirs(HORS_DEPOT, exist_ok=True)
    a05.coller(os.path.join(HORS_DEPOT, "references.png"), images, separation=12)


def apercus_salon(scene, col, cam, racine, perso, pr, pieces):
    """Caméra du salon, personnage au wp apparition, face à la caméra ; salon.glb tel quel, jour puis nuit (LED seule,
    rideaux fermés par leur morph target, comme l'application)."""
    salon = a05.importer_salon()
    apercu.regler_rendu(scene, taille=TAILLE_SALON)
    cam_c = maison.camera_piece(PIECE)
    facteurs = maison.led_intensite(PIECE)
    lampes = coupe.lampes_led({"vides": [o for o in salon if "__lumiere_led_" in o.name]}, col)
    led = next(o for o in salon if o.name.endswith("__led"))
    bsdf = [n for m in led.data.materials for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]
    forces, energies = [b.inputs["Emission Strength"].default_value for b in bsdf], [lo.data.energy for lo in lampes]
    rideaux = [o for o in salon if o.type == "MESH" and o.data.shape_keys]
    soleil = apercu.soleil("APERCU_soleil_iso", col)
    murs = [o for o in salon if o.type == "MESH" and "__zone_clic" not in o.name]
    vb, _ = maison.vers_camera(cam_c["azimut_deg"], cam_c["elevation_deg"])
    rot = math.degrees(math.atan2(vb[0], -vb[1]))
    wp = next(w for w in maison.points_de_passage(PIECE) if w["nom"] == "apparition")
    r = {"racine": racine, "pr": pr, "pieces": pieces}
    a05.placer(r, wp["position"][0], wp["position"][1], rot)
    bpy.context.view_layer.update()
    coupe.camera_de(cam, cam_c, TAILLE_SALON)
    px_m = TAILLE_SALON[1] / cam_c["ortho_hauteur"]
    d = personnage.details()["bonnet"]
    larg = 2 * math.pi * max(p[1] for p in personnage.config()["tete"]["profil"]) * pr.T * personnage.config()["bonnet"]["echelle"] / d["cotes"]
    print(f"SALON V2 : wp apparition {tuple(wp['position'][:2])}, face à la caméra ({rot:.1f}°) · {px_m:.0f} px/m à "
          f"{TAILLE_SALON[1]} px de haut · personnage ≈ {pr.H * px_m * math.cos(math.radians(cam_c['elevation_deg'])):.0f} px · "
          f"une côte du bonnet {larg * 1000:.0f} mm = {larg * px_m:.1f} px")
    a05.obstacles({"V2": r}, None)
    classes = a05.rendre_masque(scene, cam, os.path.join(TMP, "masque.png"), murs + perso, None)
    a05.APERCUS = APERCUS
    for ambiance in ("jour", "nuit"):
        nuit = ambiance == "nuit"
        for b, f in zip(bsdf, forces):
            b.inputs["Emission Strength"].default_value = f * facteurs[ambiance]
        for lo, e in zip(lampes, energies):
            lo.data.energy = e * facteurs[ambiance]
        for o in rideaux:
            for kb in o.data.shape_keys.key_blocks[1:]:
                kb.value = 1.0 if nuit else 0.0
        apercu.monde(scene, **(NUIT if nuit else {}))
        fic = f"salon_{ambiance}.png"
        apercu.rendre(scene, cam, os.path.join(APERCUS, fic), murs + perso + lampes + ([] if nuit else [soleil]))
        lum = a05.mesures(fic, classes, ambiance)
        if "mur" not in lum:                           # pas de mur autour du personnage : mur mesuré sur toute l'image
            px = coupe.lire_png_srgb(os.path.join(APERCUS, fic))
            m = pbr.lineaire_vers_oklab(pbr.srgb_vers_lineaire(px[classes["mur"]]).mean(axis=0))
            print(f"MESURE {ambiance} mur ({fic}), toute l'image : {int(classes['mur'].sum())} pixels · OKLab L {m[0]:.3f} "
                  f"a {m[1]:+.3f} b {m[2]:+.3f}")
            for k in ("sweat", "short", "bonnet", "verres"):
                if k in lum:
                    print(f"MESURE {ambiance} écart {k} / mur : ΔL {lum[k][0] - m[0]:+.3f} · ΔE OKLab "
                          f"{math.sqrt(sum((lum[k][i] - m[i]) ** 2 for i in range(3))):.3f}")
        if "sweat" in lum and "short" in lum:
            a, b = lum["short"], lum["sweat"]
            print(f"MESURE {ambiance} écart short / sweat : ΔL {a[0] - b[0]:+.3f} · ΔE OKLab "
                  f"{math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3))):.3f}")


def relecture_et_apercus():
    nom, pr, pieces, info, c, _ = construire()
    relire(BRUT, pieces, "brut")
    relire(OPTIMISE, pieces, "optimisé")              # la scène garde l'optimisé : c'est lui qu'on rend
    if erreurs:
        return
    scene = bpy.context.scene
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(APERCUS, exist_ok=True)
    racine = bpy.data.objects["personnage__racine"]
    racine.rotation_mode = "XYZ"
    perso = [o for o in bpy.data.objects if o.name.startswith("personnage__") and o.type == "MESH"]
    # V2 d'A05, reconstruite depuis les valeurs figées, pour avant_apres.png
    personnage.figer("figees_avant_a06")
    _, pieces5, _ = personnage.construire_pieces(nom)
    mats5 = {k: personnage.materiau_fini(f"MAT_a05_{k}", v) for k, v in personnage.materiaux_cfg().items()}
    avant = personnage.objets(pieces5, outils.collection("AVANT_A05"), mats5, "a05_V2")
    personnage.figer(None)
    print(f"APERCU avant_apres.png : V2 d'A05 {personnage.empreinte(pieces5)[0]} (valeurs figées), V2 d'A06 "
          f"{personnage.empreinte(pieces)[0]} (export/personnage.glb)")
    col = outils.collection(COL_APERCU)
    cam = apercu.camera("APERCU_camera", col)
    apercus_studio(scene, col, cam, perso, avant, pr)
    apercus_salon(scene, col, cam, racine, perso, pr, pieces)
    for f in os.listdir(TMP):
        os.remove(os.path.join(TMP, f))
    os.rmdir(TMP)


# ====================================================================== principal

def main():
    # A07 : même usage que a03_salon.py, remplacé par a04_salon.py
    print("ERREUR a06_personnage.py est retiré de la chaîne depuis A07 (module importé par a07_personnage.py et "
          "a08_personnage.py) : lancer a08_personnage.py")
    raise SystemExit(1)


def main_a06():
    print(f"[a06] Blender {bpy.app.version_string} · maison.json version {maison.version()} · étape "
          f"{personnage.details()['etape']} · variante {personnage.config()['variante_retenue']}")
    if "--relire" in sys.argv:
        relecture_et_apercus()
    else:
        outils.nouvelle_scene()
        s1 = construire()[-1]
        outils.nouvelle_scene()
        nom, pr, pieces, info, c, s2 = construire()
        print(f"IDEMPOTENCE {nom} : 1re construction {s1[0]} ({s1[1]} sommets, {s1[2]} triangles, {len(pieces)} pièces, "
              f"UV et normales {s1[3]}) · 2e {s2[0]} ({s2[1]} sommets, {s2[2]} triangles, UV et normales {s2[3]}) -> "
              + ("identiques" if s1 == s2 else "DIFFÉRENTES"))
        if s1 != s2:
            erreur("construction non idempotente")
        controles(nom, pr, pieces, info, c)
        img = ecrire_cartes(c)
        col = outils.collection("PERSONNAGE")
        racine = outils.empty("personnage__racine", col, proprietes={
            "personnage": True, "variante": nom, "etape": personnage.details()["etape"], "maison_version": maison.version(),
            "hauteur_m": pr.H})
        objs, _ = personnage.noeuds_finis(pieces, col, img, racine)
        export.glb(BRUT, [racine] + list(objs.values()))
        outils.sauvegarder(BLEND)
    if erreurs:
        print(f"[a06] {len(erreurs)} ERREUR(S)")
        raise SystemExit(1)
    print("[a06] terminé")


if __name__ == "__main__":
    main()
