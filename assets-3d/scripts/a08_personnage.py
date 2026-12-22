"""A08 — animations du personnage et manga tenu, export de personnage.glb animé.

Remplace a07_personnage.py dans la chaîne (ses fonctions, comme celles d'A06, sont importées). Modèle, couleurs, squelette et
poids inchangés. Tout vient du bloc `personnage` de maison.json (`animations`, `manga`, `poses`, `placements`) ; code
réutilisable : lib/animation.py (clips), lib/manga.py (livre), lib/controles_animation.py (contrôles image par image).

Passages :
  1. sans option (reconstruire.sh, après a05_personnage) : construit deux fois et compare (IDEMPOTENCE), refait les contrôles
     d'A06 et A07, contrôle chaque clip sur toutes ses images, puis écrit le GLB brut ;
  2. `-- --relire` (après l'optimisation) : relit les deux GLB dans une scène vide, joue toutes leurs animations et compare
     chaque image à la source, puis rend une planche par clip DEPUIS le GLB optimisé ;
  3. `-- --video <part> <parts>` puis `-- --assembler` (à la main, voir videos_a08.sh) : images puis vidéos HORS DÉPÔT.

Produit (chemins relatifs à assets-3d/) :
  blend/a08_personnage.blend, blend/a08_tmp/          travail (non versionnés)
  blend/textures/personnage/                          cartes d'A07, identiques
  export/brut/personnage.glb                          optimisé par reconstruire.sh -> export/personnage.glb
  apercus/a08/<clip>.png                              une planche par clip

Lancement (voir reconstruire.sh et CONVENTIONS §1), depuis la racine du dépôt :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/a08_personnage.py [-- --relire]

Les seules valeurs du script sont celles des aperçus (cadrages, tailles, minutage de la vidéo d'enchaînement).
"""

import hashlib
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.kdtree import KDTree

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "lib"))

import a05_personnage as a05  # noqa: E402
import a06_personnage as a06  # noqa: E402
import a07_personnage as a07  # noqa: E402
import animation as an  # noqa: E402
import apercu  # noqa: E402
import controles_animation as ca  # noqa: E402
import controles_pose as cp  # noqa: E402
import coupe  # noqa: E402
import export  # noqa: E402
import maison  # noqa: E402
import manga as mg  # noqa: E402
import outils  # noqa: E402
import personnage  # noqa: E402
import squelette as sq  # noqa: E402

PIECE = "salon"
ASSETS = os.path.dirname(ICI)
BLEND = os.path.join(ASSETS, "blend", "a08_personnage.blend")
TMP = os.path.join(ASSETS, "blend", "a08_tmp")
APERCUS = os.path.join(ASSETS, "apercus", "a08")
VIDEOS = os.path.join(os.path.dirname(os.path.dirname(ASSETS)), "a08_apercus_animes")          # hors dépôt
BRUT, OPTIMISE = a06.BRUT, a06.OPTIMISE

# planches : 8 images à la caméra du salon (recentrée), 8 de 3/4 ; tailles en px, hauteurs cadrées en m
NB_PLANCHE = 8
TAILLE_PLANCHE = (205, 215)
CADRE_SALON, CADRE_TROIS_QUARTS = 1.75, 1.55
AZIMUTS = {"prendre_manga": -40.0, "marche_manga": -40.0}                          # 3/4 du côté du manga ; 40° sinon
# vidéos : taille, zoom des clips seuls, répétitions des boucles
TAILLE_VIDEO, ZOOM_CLIP = (960, 540), 2.6
REPETITIONS = {"attente": 2, "marche": 6, "marche_manga": 6, "lire": 1}
VITESSE_TOUR = 300.0                                                               # degrés par seconde, vidéo seulement

erreur, erreurs = a06.erreur, a06.erreurs
mm = a07.mm


# ====================================================================== construction

def construire():
    s = a07.construire()
    pr = s["pr"]
    s["peau"] = ca.Peau(s["lot"], s["repos"], [Vector((x * pr.epaule.x, 0.0, pr.epaule.z)) for x in (1, -1)])
    s["attache"] = mg.attache(s["repos"])
    s["clips"], s["manque"], h = {}, {}, hashlib.sha256()
    for nom in an.clips():
        s["clips"][nom], s["manque"][nom] = an.calculer(nom, s["repos"], s["lot"])
        for p in s["clips"][nom]:
            h.update((nom + "".join("%s%.6f,%.6f,%.6f,%.6f;" % (k, *q) for k, q in sorted(p["quats"].items()))
                      + "%.6f,%.6f,%.6f" % tuple(p["bassin"])).encode())
    for etat in mg.ETATS:
        h.update("".join("%.6f,%.6f,%.6f;" % tuple(p) for f, _ in mg.faces(etat) for p in f).encode())
    s["signature"] = (*s["signature"], h.hexdigest()[:16])
    return s


def lieu(c):
    """Place du nœud racine pendant le clip (Blender), None si l'application le déplace."""
    return cp.placement(PIECE, personnage.config()["placements"][c["lieu"]]) if "lieu" in c else None


def etat_manga(c, t):
    """État du manga (« ferme », « ouvert » ou None) à l'instant t : [apparaît, disparaît[, dernière image comprise."""
    for e, (a, b) in c.get("manga", {}).items():
        if a - 1e-6 <= t < b - 1e-6 or (abs(t - b) < 1e-6 and abs(b - c["duree"]) < 1e-6):
            return e
    return None


def clip(nom):
    c = an.clips()[nom]
    return {**an.clips()[c["comme"]], **c} if "comme" in c else c


# ====================================================================== contrôles des clips

def controler_clip(nom, s, salon):
    """Tous les contrôles d'un clip, sur toutes ses images ; une ligne ANIMATION, une ligne AMPLITUDES."""
    c, lim, lp, pe = clip(nom), ca.seuils(), cp.seuils(), s["peau"]
    M, fps, images = lieu(c), an.images_s(), s["clips"][nom]
    pire = {k: (0.0, "", 0) for k in ("visible", "cachée", "épaule", "meubles", "sol", "assise", "pieds", "distance", "main", "livre", "livre_meuble")}
    contact, retournes, vus, amp, vs = [], 0, [], {}, []

    def noter(k, v, quoi, f):
        if v > pire[k][0]:
            pire[k] = (v, quoi, f)
    for f, p in enumerate(images):
        t = f / fps
        m = sq.transformations(s["repos"], p)
        v, mats = pe.poser(m)
        vs.append(v)
        for k, (d, q) in zip(("visible", "cachée", "épaule"), ca.penetrations(pe, v)):
            noter(k, d, q, f)
        n, r = ca.retournees(pe, v, mats)
        retournes = max(retournes, n)
        vus += [(f, x) for x in r]
        for k, a in ca.angles(p).items():
            amp[k] = max(amp.get(k, -180.0), a)
        w = ca.monde(v, M) if M else v
        if M:
            ms = ca.meubles_et_sol(pe, w, salon)
            noter("meubles", *ms["meubles"], f)
            noter("assise", ms["assise"], "", f)
            noter("pieds", ms["pieds_assise"], "", f)
            if "assis" in c and c["assis"][0] - 1e-6 <= t <= c["assis"][1] + 1e-6:
                contact.append(ms["contact"] if ms["contact"] is not None else 1.0)
        noter("sol", max(0.0, salon.sol - float(w[:, 2].min())), "", f)
        e = etat_manga(c, t)
        if e:
            os_ = mg.config()["os"]
            blocs = mg.blocs(e, m[os_] @ s["attache"])
            d, dedans, (q, piece) = ca.manga(pe, v, blocs, os_[-1])
            noter("distance", d, e, f)
            noter("main", dedans, e, f)
            noter("livre", q, piece, f)
            if M:
                pts = np.array([tuple(M @ x) for x in ca.points_paves(blocs)])
                for k, b in salon.pav.items():
                    noter("livre_meuble", ca.profondeur(pts, b), "/".join(k), f)
    ok = {"pénétration": pire["visible"][0] <= lp["penetration_visible"], "triangles retournés visibles": not vus,
          "meubles": pire["meubles"][0] <= lim["meubles"], "sol": pire["sol"][0] <= lim["sol"],
          "assise": pire["assise"][0] <= lim["ecrasement_assise"] and pire["pieds"][0] <= lim["meubles"],
          "contact": not contact or max(contact) <= lim["contact_assise"],
          "manga": pire["distance"][0] <= lim["main_manga"] and max(pire[k][0] for k in ("main", "livre", "livre_meuble")) <= lim["manga_corps"],
          "portée": s["manque"][nom] <= lim["enchainement"]}
    lgn = f"ANIMATION {nom} : {c['duree']:g} s, {len(images)} images"
    lgn += f" · pénétration visible {mm(pire['visible'][0])} ({pire['visible'][1]}, image {pire['visible'][2]}), cachée {mm(pire['cachée'][0])}"
    lgn += f", épaule {mm(pire['épaule'][0])} · triangles retournés {retournes}, visibles {len(vus)} · sol {mm(pire['sol'][0])}"
    if M:
        lgn += f" · meubles {mm(pire['meubles'][0])} {pire['meubles'][1] if pire['meubles'][0] else ''}"
    if contact:
        lgn += (f" · assise écrasée de {mm(pire['assise'][0])} au plus, contact de {mm(-max(contact))} au moins sur {len(contact)} images, "
                f"pieds dans l'assise {mm(pire['pieds'][0])}")
    if "manga" in c:
        lgn += (f" · manga à {mm(pire['distance'][0])} de la main, main dans le livre {mm(pire['main'][0])}, livre et corps {mm(pire['livre'][0])} "
                f"{pire['livre'][1]}, livre et meuble {mm(pire['livre_meuble'][0])} {pire['livre_meuble'][1]}")
    if c.get("boucle"):
        v0, v1 = (pe.poser(sq.transformations(s["repos"], images[k]))[0] for k in (0, -1))
        e = float(np.abs(v0 - v1).max())
        ok["boucle"] = e <= lim["boucle"]
        lgn += f" · boucle : écart {e * 1000:.6f} mm"
    if c["type"] == "marche":
        g, ou = ca.glissement(pe, vs, c["vitesse"], fps, lim["contact_sol"])
        sem = pe.masque("semelle")
        vol = max(float(v[sem][:, 2].min()) for v in vs)
        ok["glissement"] = g <= lim["glissement"] and vol <= lim["contact_sol"]
        lgn += f" · vitesse {c['vitesse']:g} m/s : glissement {mm(g)} (pied {ou[0]}, images {ou[1]} à {ou[2]}), un pied au sol à {mm(vol)} au plus"
    print(lgn + " -> " + ("OK" if all(ok.values()) else "ERREUR " + ", ".join(k for k, v in ok.items() if not v)))
    print(f"AMPLITUDES {nom} : " + " · ".join(f"{k} {a:.0f}°" for k, a in amp.items()))
    if vus:
        print(f"ANIMATION {nom} : triangles retournés visibles {sorted(set(vus))[:8]}")
    if not all(ok.values()):
        erreur(f"clip {nom}")


def ecart_images(s, p, q):
    a, b = (s["peau"].poser(sq.transformations(s["repos"], x))[0] for x in (p, q))
    return float(np.linalg.norm(a - b, axis=1).max())


def meler(p, q, k):
    """Fondu de deux images, comme un mélangeur d'animations : os un à un, os intermédiaires compris."""
    rp, rq = ({b: m.to_quaternion() for b, m in sq.rotations(x).items()} for x in (p, q))
    return {"angles": {}, "quats": {b: rp.get(b, Quaternion()).slerp(rq.get(b, Quaternion()), k) for b in set(rp) | set(rq)},
            "bassin": tuple(Vector(p["bassin"]).lerp(Vector(q["bassin"]), k))}


def controler_enchainements(s):
    cfg, lim, fps = an.config(), ca.seuils(), an.images_s()
    for a, b in cfg["enchainements"]:
        e = ecart_images(s, s["clips"][a][-1], s["clips"][b][0])
        print(f"ENCHAINEMENT {a} -> {b} : écart {e * 1000:.6f} mm / {lim['enchainement'] * 1000:g} mm -> "
              + ("OK" if e <= lim["enchainement"] else "ERREUR"))
        if e > lim["enchainement"]:
            erreur(f"enchaînement {a} -> {b}")
    n = round(cfg["fondus"]["duree"] * fps)
    for a, b in cfg["fondus"]["passages"]:
        pen, sol, vus, dist = (0.0, ""), 0.0, 0, []
        for t in cfg["fondus"]["marche_tenue_s"]:           # la marche est tenue, l'autre clip aussi : on fond deux poses
            p, q = (s["clips"][c][round(t * fps)] if clip(c)["type"] == "marche" else s["clips"][c][k] for c, k in ((a, -1), (b, 0)))
            dist.append(ecart_images(s, p, q))
            for f in range(n + 1):
                v, mats = s["peau"].poser(sq.transformations(s["repos"], meler(p, q, f / n)))
                pen = max(pen, ca.penetrations(s["peau"], v)[0])
                sol = max(sol, -float(v[:, 2].min()))
                vus += len(ca.retournees(s["peau"], v, mats)[1])
        ok = pen[0] <= cp.seuils()["penetration_visible"] and sol <= lim["sol"] and not vus
        print(f"FONDU {a} -> {b} : poses distantes de {mm(max(dist))} au plus, fondu de {cfg['fondus']['duree']:g} s, marche tenue à "
              f"{' ou '.join('%g' % t for t in cfg['fondus']['marche_tenue_s'])} s · pénétration visible {mm(pen[0])} {pen[1]}, sol {mm(sol)}, "
              f"triangles retournés visibles {vus} -> {'OK' if ok else 'ERREUR'}")
        if not ok:
            erreur(f"fondu {a} -> {b}")


def approche():
    """Point d'approche du fauteuil : extras de la racine (repère glTF)."""
    pl = personnage.config()["placements"]["approche"]
    M, a = cp.placement(PIECE, pl), maison.pose_assise(PIECE, pl["assise"])
    wp = next(w for w in maison.points_de_passage(PIECE) if w["assise"] == pl["assise"])
    return {"position": [round(x, 6) + 0.0 for x in maison.vers_gltf(*M.translation)], "rotation_y_deg": round(a["rotation_y_deg"], 6),
            "meuble": pl["assise"], "depuis": f"{PIECE}__wp_{wp['nom']}", "demi_tour": an.config()["demi_tour"],
            "arret_marche_s": float(an.config()["fondus"]["arrivee_fauteuil_s"])}


def controler_approche(s, salon):
    """Jambes libres au point d'approche, chemin depuis le wp et demi-tour sur place, manga en main."""
    pl, lim = personnage.config()["placements"]["approche"], ca.seuils()
    M, x = cp.placement(PIECE, pl), approche()
    wp = next(w for w in maison.points_de_passage(PIECE) if w["assise"] == pl["assise"])
    m = sq.transformations(s["repos"], s["clips"]["asseoir"][0])
    v = s["peau"].poser(m)[0]
    livre = [tuple(p) for p in ca.points_paves(mg.blocs("ferme", m[mg.config()["os"]] @ s["attache"]))]
    jambes = ca.monde(v[s["peau"].masque("jambe", "jambe_short", "semelle", "tige", "bout", "chaussette", "poche", "rabat")], M)
    tout = np.concatenate([v, np.array(livre)])
    boites = [b for b in salon.pav.values()]
    dist = lambda p: min(float(np.sqrt((np.maximum(0.0, np.maximum(b[0] - p, p - b[1])) ** 2).sum(1)).min()) for b in boites)      # noqa: E731
    pen = lambda p: max(ca.profondeur(p, b) for b in boites)                                                                        # noqa: E731
    base = M.to_3x3().to_4x4()
    tour = {}
    for nom, sens in (("gauche", 1.0), ("droite", -1.0)):
        tour[nom] = max(pen(ca.monde(tout, Matrix.Translation(M.translation) @ Matrix.Rotation(sens * math.radians(k - 180), 4, "Z") @ base))
                        for k in range(0, 181, 3))
    de = Vector(wp["position"])
    chemin = max(pen(ca.monde(v, Matrix.Translation(de.lerp(M.translation, k / 10)) @ Matrix.Rotation(math.pi, 4, "Z") @ base)) for k in range(11))
    # arrivée en marchant : images du dernier cycle, chacune à la distance qui lui reste, arrêt à arrivee_fauteuil_s
    fps, c, w = an.images_s(), clip("marche_manga"), s["clips"]["marche_manga"]
    n, fin = len(w) - 1, round(an.config()["fondus"]["arrivee_fauteuil_s"] * fps)
    recul = (de - M.translation).normalized() * (c["vitesse"] / fps)
    pas = max(pen(ca.monde(s["peau"].poser(sq.transformations(s["repos"], w[(fin - k) % n]))[0],
                           Matrix.Translation(M.translation + recul * k) @ Matrix.Rotation(math.pi, 4, "Z") @ base)) for k in range(n))
    d = dist(jambes)
    ok = d > 0.0 and max(tour[x["demi_tour"]], chemin, pas) <= lim["meubles"]
    print(f"APPROCHE glTF {tuple(x['position'])}, rotation y {x['rotation_y_deg']:g}° · à {(de - M.translation).length:.3f} m de {x['depuis']}, "
          f"{(M.translation - Vector(maison.pose_assise(PIECE, pl['assise'])['point_blender'])).xy.length:.3f} m du point d'assise · jambes à {d:.3f} m du "
          f"meuble le plus proche · trajet depuis le wp {mm(chemin)}, arrivée en marchant (arrêt à {an.config()['fondus']['arrivee_fauteuil_s']:g} s du cycle) {mm(pas)} · demi-tour avec le manga : par la gauche "
          f"{mm(tour['gauche'])}, par la droite {mm(tour['droite'])} -> {'OK' if ok else 'ERREUR'}")
    if not ok:
        erreur("point d'approche")


def extras(s):
    res = {}
    for nom in an.clips():
        c = clip(nom)
        res[nom] = {"duree_s": float(c["duree"]), "boucle": bool(c.get("boucle"))}
        if c["type"] == "marche":
            res[nom]["vitesse_m_s"] = float(c["vitesse"])
        if "lieu" in c:
            res[nom]["lieu"] = {"manga": f"{PIECE}__wp_{personnage.config()['placements']['manga'].get('point_de_passage')}"}.get(c["lieu"], c["lieu"])
        if "manga" in c:
            res[nom]["manga"] = {f"personnage__manga_{e}": [float(x) for x in iv] for e, iv in c["manga"].items()}
    return {"personnage": True, "variante": s["nom"], "etape": personnage.details()["etape"], "maison_version": maison.version(),
            "hauteur_m": s["pr"].H, "images_s": an.images_s(), "fondu_marche_s": an.config()["fondus"]["duree"],
            "marche_tenue_s": [float(t) for t in an.config()["fondus"]["marche_tenue_s"]],
            "approche_fauteuil": approche(), "animations": res}


# ====================================================================== relecture

def importer_anime(chemin):
    """GLB dans une scène vide, à la cadence des clips. Renvoie (armature, maillages, {nom du clip: action})."""
    outils.nouvelle_scene()
    bpy.context.scene.render.fps = an.images_s()
    objs = a06.importer(chemin, "RELU")
    arm = next(o for o in objs if o.type == "ARMATURE")
    pistes = {t.name: t for t in arm.animation_data.nla_tracks} if arm.animation_data else {}
    actions = {}
    for nom, t in pistes.items():
        actions[nom] = (t.strips[0].action, t.strips[0].action_slot)
    if arm.animation_data:
        arm.animation_data.action = None
        for t in list(arm.animation_data.nla_tracks):
            arm.animation_data.nla_tracks.remove(t)
    au_repos(arm)
    return arm, [o for o in objs if o.type == "MESH"], actions


def au_repos(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def jouer(arm, actions, nom, f):
    ad = arm.animation_data
    if ad.action != actions[nom][0]:
        ad.action = actions[nom][0]
        ad.action_slot = actions[nom][1]
    bpy.context.scene.frame_set(int(f))


def sommets(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    res = {}
    for o in objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        x = np.empty(3 * len(me.vertices), dtype=np.float32)
        me.vertices.foreach_get("co", x)
        res[o.name] = ca.monde(x.reshape(-1, 3).astype(float), ev.matrix_world)
        ev.to_mesh_clear()
    return res


def relire_animations(chemin, s, etiquette):
    """Joue chaque clip du GLB relu et compare tous les sommets, manga compris, à la source, image par image."""
    arm, objs, actions = importer_anime(chemin)
    attendus = list(an.clips())
    if sorted(actions) != sorted(attendus):
        erreur(f"relecture {etiquette} : animations {sorted(actions)} (attendu {sorted(attendus)})")
        return None
    pe = s["peau"]
    src = np.concatenate([pe.v0] + [np.array([tuple(s["attache"] @ p) for f, _ in mg.faces(e) for p in f]) for e in mg.ETATS])
    nb = [len(pe.v0)] + [4 * len(mg.faces(e)) for e in mg.ETATS]
    groupes = {f"personnage__{k}": {pc.nom for pc in l} for k, l in personnage.groupes(s["pieces"]).items()}
    lus, corr, repos = sommets(objs), {}, 0.0
    for nom, x in lus.items():
        if nom in groupes:
            ids = [i for n in groupes[nom] for i in range(*pe.debut[n])]
        else:
            k = 1 + [f"personnage__manga_{e}" for e in mg.ETATS].index(nom)
            ids = list(range(sum(nb[:k]), sum(nb[:k + 1])))
        t = KDTree(len(ids))
        for i in ids:
            t.insert(src[i], i)
        t.balance()
        l = []
        for p in x:
            d = t.find(p)[2]
            repos = max(repos, d)
            l.append([i for _, i, _ in t.find_range(p, d + 2e-5)])                # sommets superposés : tous candidats
        n = max(len(c) for c in l)
        corr[nom] = np.array([(c * n)[:n] for c in l])
    lim, os_ = cp.seuils(), mg.config()["os"]
    ok, res = repos <= lim["repos_optimise"], []
    for nom in attendus:
        pire, (deb, fin) = 0.0, actions[nom][0].frame_range
        for f, p in enumerate(s["clips"][nom]):
            jouer(arm, actions, nom, f)
            m = sq.transformations(s["repos"], p)
            y = np.concatenate([pe.poser(m)[0], ca.monde(src[nb[0]:], m[os_])])
            for k, x in sommets(objs).items():
                pire = max(pire, float(np.linalg.norm(y[corr[k]] - x[:, None], axis=2).min(1).max()))
        bon = pire <= lim["ecart_relecture"] and abs(deb) < 1e-3 and abs(fin - (len(s["clips"][nom]) - 1)) < 1e-3
        ok = ok and bon
        res.append(f"{nom} {pire * 1000:.4f} mm (images {deb:g} à {fin:g})")
    print(f"RELECTURE {etiquette} animations : {len(actions)} clips · repos {repos * 1000:.4f} mm · " + " · ".join(res)
          + f" / {lim['ecart_relecture'] * 1000:g} mm -> {'OK' if ok else 'ERREUR'}")
    if not ok:
        erreur(f"relecture des animations {etiquette}")
    return arm, objs, actions


# ====================================================================== aperçus

def matrice_marche():
    """Marche montrée au centre de la pièce, de l'apparition vers le fauteuil."""
    pos = {w["nom"]: Vector(w["position"]) for w in maison.points_de_passage(PIECE)}
    return cap(pos["apparition"], pos["fauteuil"] - pos["apparition"])


def cap(position, direction):
    """Racine en `position`, regard (−y du personnage) vers `direction`."""
    return Matrix.Translation(position) @ Matrix.Rotation(math.atan2(direction.x, -direction.y), 4, "Z")


def preparer_salon(scene, col):
    salon = a05.importer_salon()
    apercu.monde(scene)
    facteurs = maison.led_intensite(PIECE)
    lampes = coupe.lampes_led({"vides": [o for o in salon if "__lumiere_led_" in o.name]}, col)
    led = next(o for o in salon if o.name.endswith("__led"))
    for m in led.data.materials:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                n.inputs["Emission Strength"].default_value *= facteurs["jour"]
    for lo in lampes:
        lo.data.energy *= facteurs["jour"]
    return [o for o in salon if o.type == "MESH" and "__zone_clic" not in o.name] + lampes + [apercu.soleil("APERCU_soleil_iso", col)]


def camera_salon(cam, taille, cible=None, hauteur=None):
    """Caméra du salon ; avec `cible`, même direction, recentrée, `hauteur` m visibles."""
    coupe.camera_de(cam, maison.camera_piece(PIECE), taille)
    bpy.context.view_layer.update()
    if cible is not None:
        r = cam.matrix_world.to_3x3()
        d = r.transposed() @ (Vector(cible) - cam.matrix_world.translation)
        cam.location = cam.location + r @ Vector((d.x, d.y, 0.0))
        cam.data.sensor_fit = "VERTICAL"
        cam.data.ortho_scale = hauteur
        bpy.context.view_layer.update()


def planches(relu):
    arm, objs, actions = relu
    scene, col = bpy.context.scene, outils.collection("APERCU_A08")
    cam = apercu.camera("APERCU_camera", col)
    a06.TMP = TMP
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(APERCUS, exist_ok=True)
    arm.rotation_mode = "XYZ"
    perso = [o for o in objs if "__manga_" not in o.name]
    livre = {e: next(o for o in objs if o.name.endswith("__manga_" + e)) for e in mg.ETATS}
    mi = Vector((0.0, 0.0, 0.62))
    st, fps = a06.studio(scene, col), an.images_s()
    vues = {}

    def instants(nom):
        c = clip(nom)
        n = round(c["duree"] * fps)
        return [round(k * n / (NB_PLANCHE if c.get("boucle") else NB_PLANCHE - 1)) for k in range(NB_PLANCHE)]

    def montrer(nom, f, M):
        jouer(arm, actions, nom, f)
        arm.matrix_world = M
        bpy.context.view_layer.update()
        e = etat_manga(clip(nom), f / fps)
        return perso + ([livre[e]] if e else [])
    for nom in actions:                                     # 3/4, en studio ; les clips du fauteuil : au salon, plus bas
        if clip(nom).get("lieu") != "approche":
            vues[nom] = [a06.vue(scene, cam, montrer(nom, f, Matrix.Identity(4)) + st, AZIMUTS.get(nom, 40.0), mi, CADRE_TROIS_QUARTS,
                                 TAILLE_PLANCHE, 10.0) for f in instants(nom)]
    scene.view_settings.exposure = 0.0
    for o in st:
        o.hide_render = True
    fond = preparer_salon(scene, col)
    ch = os.path.join(TMP, "vue.png")
    for nom in actions:
        M = lieu(clip(nom)) or matrice_marche()
        ims, bas = [], []
        for f in instants(nom):
            ex = montrer(nom, f, M)
            c = M @ (Vector((0.0, 0.2, 0.62)) if clip(nom).get("lieu") == "approche" else mi)
            apercu.regler_rendu(scene, taille=TAILLE_PLANCHE)
            camera_salon(cam, TAILLE_PLANCHE, c, CADRE_SALON)
            apercu.rendre(scene, cam, ch, fond + ex)
            ims.append(a05.lire01(ch))
            if clip(nom).get("lieu") == "approche":
                a05.camera_vue(cam, 12.0, c, CADRE_TROIS_QUARTS, TAILLE_PLANCHE, elevation_deg=12.0)
                cam.data.sensor_fit = "VERTICAL"
                cam.data.ortho_scale = CADRE_TROIS_QUARTS
                apercu.rendre(scene, cam, ch, fond + ex)
                bas.append(a05.lire01(ch))
        coupe.ecrire_png(os.path.join(APERCUS, f"{nom}.png"), a07.grille(ims + (bas or vues[nom]), NB_PLANCHE // 2, 4))
        print(f"APERCU a08/{nom}.png : {NB_PLANCHE} images {instants(nom)}, caméra du salon puis 3/4")
    for f in os.listdir(TMP):
        os.remove(os.path.join(TMP, f))
    os.rmdir(TMP)


# ====================================================================== vidéos (hors dépôt)

def scenario():
    """Enchaînement complet comme l'application pourrait le jouer : [(clip, image, place, clip quitté, image, part du fondu)]."""
    fps, v = an.images_s(), clip("marche")["vitesse"]
    pos = {w["nom"]: Vector(w["position"]) for w in maison.points_de_passage(PIECE)}
    app = cp.placement(PIECE, personnage.config()["placements"]["approche"])
    bib = lieu(clip("prendre_manga"))
    nf = round(an.config()["fondus"]["duree"] * fps)
    lgn, etat = [], {"pos": pos["apparition"].copy(), "ang": a07.matrice_apparition().to_euler().z, "clip": None, "f": 0}

    def ajouter(nom, f):
        lgn.append([nom, f, Matrix.Translation(etat["pos"]) @ Matrix.Rotation(etat["ang"], 4, "Z"), None, 0, 1.0])

    def jouer_clip(nom, fois=1):
        for _ in range(fois):
            for f in range(round(clip(nom)["duree"] * fps)):
                ajouter(nom, f)
        etat["clip"] = (nom, round(clip(nom)["duree"] * fps))

    def tourner(but, nom, f, sens=0):
        d = (but - etat["ang"] + math.pi) % (2.0 * math.pi) - math.pi
        if sens and d * sens < 0.0:
            d += sens * 2.0 * math.pi
        n, a0 = max(1, round(abs(math.degrees(d)) / VITESSE_TOUR * fps)), etat["ang"]
        for k in range(1, n + 1):
            u = k / n
            etat["ang"] = a0 + d * u * u * (3.0 - 2.0 * u)
            ajouter(nom, f)

    def marcher(nom, points, repos, arrivee=None):
        """Tourne sur place vers le premier point, fond vers la marche tenue à 0, marche, puis fond depuis la marche tenue. La
        marche est jouée un peu plus vite ou plus lentement (vitesse et cadence ensemble) pour s'arrêter pile au bon instant."""
        tourner(cap(etat["pos"], points[0] - etat["pos"]).to_euler().z, *repos)
        for i in range(nf):
            ajouter(nom, 0)
            lgn[-1][3:] = [repos[0], repos[1], (i + 1) / nf]
        cycle, tenues = clip(nom)["duree"], an.config()["fondus"]["marche_tenue_s"]
        total = sum((b - a).length for a, b in zip([etat["pos"]] + points, points))
        durees = [k * cycle + t for k in range(200) for t in tenues if arrivee is None or t == arrivee]
        n = round(min(durees, key=lambda x: abs(x - total / v)) * fps)
        rythme, k = total / v * fps / n, 0
        print(f"SCENARIO {nom} : {total:.2f} m en {n / fps:.2f} s, cadence × {rythme:.3f}")
        q = list(points)
        for k in range(1, n + 1):
            pas = total / n
            while q and pas > 1e-9:
                d = q[0] - etat["pos"]
                av = min(pas, d.length)
                if d.length > 1e-9:
                    but = cap(etat["pos"], d).to_euler().z
                    etat["pos"] += d.normalized() * av
                pas -= av
                if (q[0] - etat["pos"]).length < 1e-6:
                    q.pop(0)
            e = (but - etat["ang"] + math.pi) % (2.0 * math.pi) - math.pi
            etat["ang"] += max(-math.radians(VITESSE_TOUR / fps), min(math.radians(VITESSE_TOUR / fps), e))
            ajouter(nom, k % round(cycle * fps))
        return nom, n % round(cycle * fps)

    def sortir(de, nom, f):
        """Fin de marche : fondu depuis l'image tenue vers une pose."""
        for i in range(nf):
            ajouter(nom, f)
            lgn[-1][3:] = [de[0], de[1], (i + 1) / nf]
    jouer_clip("attente", 1)
    fin = marcher("marche", [bib.translation.copy()], ("attente", 0))
    sortir(fin, "prendre_manga", 0)
    tourner(bib.to_euler().z, "prendre_manga", 0)
    jouer_clip("prendre_manga")
    port = ("prendre_manga", round(clip("prendre_manga")["duree"] * fps))
    fin = marcher("marche_manga", [pos["apparition"].copy(), pos["fauteuil"].copy(), app.translation.copy()], port,
                  an.config()["fondus"]["arrivee_fauteuil_s"])
    sortir(fin, "asseoir", 0)
    tourner(app.to_euler().z, "asseoir", 0, 1 if an.config()["demi_tour"] == "gauche" else -1)
    for nom in ("asseoir", "lire", "se_lever", "attente"):
        jouer_clip(nom)
    return lgn


def images_videos():
    """{vidéo: [(clip, image, place, clip quitté, image, fondu)]}, une vidéo par clip puis l'enchaînement."""
    res = {}
    for nom in an.clips():
        n, M = round(clip(nom)["duree"] * an.images_s()), lieu(clip(nom)) or matrice_marche()
        suite = [f for _ in range(REPETITIONS.get(nom, 1)) for f in range(n)] + [n]
        res[nom] = [[nom, f, M, None, 0, 1.0] for f in suite]
    res["enchainement"] = scenario()
    return res


def video(part, parts):
    """Rend une image sur `parts` (à partir de `part`) de toutes les vidéos."""
    s = construire()
    arm, objs, _ = importer_anime(OPTIMISE)
    arm.rotation_mode = "XYZ"
    scene, col = bpy.context.scene, outils.collection("APERCU_A08")
    cam = apercu.camera("APERCU_camera", col)
    fond = preparer_salon(scene, col)
    perso = [o for o in objs if "__manga_" not in o.name]
    livre = {e: next(o for o in objs if o.name.endswith("__manga_" + e)) for e in mg.ETATS}
    k = 0
    for nom, lgn in images_videos().items():
        for i, (c, f, M, c0, f0, u) in enumerate(lgn):
            k += 1
            chemin = os.path.join(VIDEOS, "images", nom, f"{i:05d}.png")
            if k % parts != part or os.path.exists(chemin):             # reprise : les images déjà rendues restent
                continue
            p = s["clips"][c][f]
            sq.appliquer(arm, p if c0 is None else meler(s["clips"][c0][f0], p, u))
            arm.matrix_world = M
            apercu.regler_rendu(scene, taille=TAILLE_VIDEO, echantillons=16)
            if nom == "enchainement":
                camera_salon(cam, TAILLE_VIDEO)
            else:
                camera_salon(cam, TAILLE_VIDEO, M @ Vector((0.0, 0.0, 0.6)), maison.camera_piece(PIECE)["ortho_hauteur"] / ZOOM_CLIP)
            e = etat_manga(clip(c), f / an.images_s())
            apercu.rendre(scene, cam, chemin, fond + perso + ([livre[e]] if e else []))


def assembler():
    """Vidéos MP4 (H.264) à partir des images."""
    for nom, lgn in images_videos().items():
        dossier = os.path.join(VIDEOS, "images", nom)
        fics = sorted(f for f in os.listdir(dossier) if f.endswith(".png"))
        if len(fics) != len(lgn):
            erreur(f"vidéo {nom} : {len(fics)} images sur {len(lgn)}")
            return
        outils.nouvelle_scene()
        scene = bpy.context.scene
        ed = scene.sequence_editor_create()
        b = ed.strips.new_image(nom, os.path.join(dossier, fics[0]), 1, 0, fit_method="ORIGINAL")
        for f in fics[1:]:
            b.elements.append(f)
        b.frame_final_duration = len(fics)
        r = scene.render
        r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps = *TAILLE_VIDEO, 100, an.images_s()
        scene.frame_start, scene.frame_end = 0, len(fics) - 1
        scene.view_settings.view_transform = "Standard"
        if hasattr(r.image_settings, "media_type"):
            r.image_settings.media_type = "VIDEO"
        r.image_settings.file_format = "FFMPEG"
        r.ffmpeg.format, r.ffmpeg.codec, r.ffmpeg.constant_rate_factor = "MPEG4", "H264", "HIGH"
        r.filepath = os.path.join(VIDEOS, f"a08_{nom}.mp4")
        bpy.ops.render.render(animation=True)
        print(f"VIDEO a08_{nom}.mp4 : {len(fics)} images, {len(fics) / an.images_s():.1f} s, {os.path.getsize(r.filepath)} octets")


# ====================================================================== principal

def controler(s):
    a07.BASSIN["tete"] = s["repos"].tete["os_bassin"]
    a06.controles(s["nom"], s["pr"], s["pieces"], s["info"], s["cartes"])
    a07.controler_squelette(s)
    a07.controler_poids(s)
    a07.controler_poses(s)
    salon = ca.Salon(PIECE, personnage.config()["placements"]["approche"]["assise"])
    for nom in an.clips():
        controler_clip(nom, s, salon)
    controler_enchainements(s)
    controler_approche(s, salon)
    tri = {e: 2 * len(mg.faces(e)) for e in mg.ETATS}
    print(f"MANGA modèle : fermé {tri['ferme']}, ouvert {tri['ouvert']} triangles, total {sum(tri.values())} / {mg.config()['triangles_max']} · porté par "
          f"{mg.config()['os']}")
    if sum(tri.values()) > mg.config()["triangles_max"]:
        erreur("triangles du manga")


def main():
    debut = time.time()
    print(f"[a08] Blender {bpy.app.version_string} · maison.json version {maison.version()} · étape "
          f"{personnage.details()['etape']} · variante {personnage.config()['variante_retenue']}")
    if "--video" in sys.argv:
        i = sys.argv.index("--video")
        video(int(sys.argv[i + 1]), int(sys.argv[i + 2]))
    elif "--assembler" in sys.argv:
        assembler()
    elif "--relire" in sys.argv:
        s = construire()
        for chemin, nom, lim in ((BRUT, "brut", "repos_brut"), (OPTIMISE, "optimisé", "repos_optimise")):
            a06.relire(chemin, s["pieces"], nom, [f"personnage__manga_{e}" for e in mg.ETATS])
            if not erreurs:
                a07.relire_skin(chemin, s, nom, cp.seuils()[lim])
            if not erreurs:
                relu = relire_animations(chemin, s, nom)
        if not erreurs:
            planches(relu)                                  # la scène garde l'optimisé : c'est lui qu'on rend
    else:
        outils.nouvelle_scene()
        s1 = construire()["signature"]
        outils.nouvelle_scene()
        s = construire()
        s2 = s["signature"]
        print(f"IDEMPOTENCE {s['nom']} : 1re construction {s1} · 2e {s2} -> " + ("identiques" if s1 == s2 else "DIFFÉRENTES"))
        if s1 != s2:
            erreur("construction non idempotente")
        controler(s)
        img = a07.ecrire_cartes(s["cartes"])
        for k, v in extras(s).items():
            s["arm"][k] = v
        som = {}
        objs, _ = personnage.noeuds_finis(s["pieces"], s["col"], img, None, som)
        sq.habiller(s["arm"], objs, s["lot"], som)
        livres = mg.objets(s["col"], s["arm"], s["repos"])
        an.ecrire_actions(s["arm"], s["clips"])
        export.glb(BRUT, [s["arm"]] + list(objs.values()) + list(livres.values()), export_skins=True, export_influence_nb=sq.INFLUENCES,
                   export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_frame_step=1,
                   export_optimize_animation_size=True, export_optimize_animation_keep_anim_armature=True)
        outils.sauvegarder(BLEND)
    if erreurs:
        print(f"[a08] {len(erreurs)} ERREUR(S)")
        raise SystemExit(1)
    print(f"[a08] terminé en {time.time() - debut:.0f} s")


if __name__ == "__main__":
    main()
