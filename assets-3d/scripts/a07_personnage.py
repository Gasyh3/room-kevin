"""A07 — personnage à squelette : short à entrejambe corrigé, squelette Rigify, poids par script, poses de contrôle,
export de personnage.glb skinné SANS animation (A08). Depuis A08, module importé par a08_personnage.py ; `main_a07` garde
l'ancien déroulé.

Remplace a06_personnage.py dans la chaîne (ses fonctions de contrôle, de carte et de studio sont importées). Tout vient
du bloc `personnage` de maison.json (`details`, `squelette`, `poses`, `placements`, `controles_poses`) ; code
réutilisable par A08 : lib/squelette.py (squelette, poids, poses) et lib/controles_pose.py (contrôles d'une pose).

Deux passages, lancés par reconstruire.sh :
  1. sans option, après a05_personnage : construit deux fois et compare (IDEMPOTENCE), contrôle le repos, les poids et
     chaque pose, écrit la carte de normales et le GLB brut ;
  2. `-- --relire`, après l'optimisation : relit les deux GLB, applique toutes les poses à LEUR squelette et compare au
     calcul de la source (RELECTURE), puis rend tous les aperçus DEPUIS le GLB optimisé.

Produit (chemins relatifs à assets-3d/) :
  blend/a07_personnage.blend, blend/a07_tmp/          travail (non versionnés)
  blend/textures/personnage/personnage_{normale,hauteur,ilots}.png
  export/brut/personnage.glb                          optimisé par reconstruire.sh -> export/personnage.glb
  apercus/a07/poses.png, articulations.png, short_avant_apres.png, fauteuil_choix.png, salon_debout.png, salon_manga.png

Lancement (voir reconstruire.sh et CONVENTIONS §1), depuis la racine du dépôt :
  "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets-3d/scripts/a07_personnage.py [-- --relire]

Les seules valeurs du script sont celles des aperçus (cadrages, tailles d'image, couleur du manga de test).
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
import a06_personnage as a06  # noqa: E402
import apercu  # noqa: E402
import controles_pose as cp  # noqa: E402
import coupe  # noqa: E402
import export  # noqa: E402
import maison  # noqa: E402
import materiaux  # noqa: E402
import meubles  # noqa: E402
import outils  # noqa: E402
import personnage  # noqa: E402
import squelette as sq  # noqa: E402

PIECE = "salon"
ASSETS = os.path.dirname(ICI)
BLEND = os.path.join(ASSETS, "blend", "a07_personnage.blend")
TMP = os.path.join(ASSETS, "blend", "a07_tmp")
APERCUS = os.path.join(ASSETS, "apercus", "a07")
BRUT, OPTIMISE = a06.BRUT, a06.OPTIMISE
COL_APERCU = "APERCU_A07"

# aperçus : cadrages (m), tailles (px)
TAILLE_POSE, HAUTEUR_POSE = (400, 560), 1.42
TAILLE_GROS = (480, 400)
TAILLE_SHORT = (460, 460)
TAILLE_SALON = a05.TAILLE_APERCU
TAILLE_FAUTEUIL = (560, 316)
TAILLE_MANGA = (960, 540)                                                         # salon_manga : vue entière, gros plans carrés à côté
COULEUR_MANGA = "#E9E2D2"

erreur, erreurs = a06.erreur, a06.erreurs


def mm(x):
    return f"{x * 1000:.2f} mm"


# ====================================================================== construction

def construire():
    nom, pr, pieces, info, c, emp = a06.construire()
    col, col_rig = outils.collection("PERSONNAGE"), outils.collection("RIG")
    version, _ = sq.activer_rigify()
    _, rig = sq.rig_rigify(pr, col_rig)
    arm, _ = sq.armature(rig, col)
    repos, lot = sq.Repos(arm), sq.poids_pieces(pr, pieces)
    h = hashlib.sha256()
    for b in repos.ordre:
        h.update((b + str(repos.parent[b]) + "%.6f,%.6f,%.6f;" % tuple(repos.tete[b]) + "%.6f,%.6f,%.6f;" % tuple(repos.queue[b])).encode())
    for pc, w in lot:
        h.update((pc.nom + str([sorted(x.items()) for x in w])).encode())
    return {"nom": nom, "pr": pr, "pieces": pieces, "info": info, "cartes": c, "signature": (*emp, h.hexdigest()[:16]),
            "arm": arm, "repos": repos, "lot": lot, "col": col, "rigify": version}


def ecrire_cartes(c):
    """Cartes d'A06, plus le masque de l'intérieur des îlots : la hauteur saute d'un îlot à l'autre, ces sauts ne sont
    pas du relief et ne doivent pas compter dans la corrélation."""
    import numpy as np
    img, mg = a06.ecrire_cartes(c), personnage.details()["textures"]["marge_px"]
    m = np.zeros(c["hauteur"].shape)
    for i in c["ilots"]:
        m[i["y"] - mg + 1:i["y"] + i["h"] + mg - 1, i["x"] - mg + 1:i["x"] + i["w"] + mg - 1] = 1.0
    coupe.ecrire_png(os.path.join(a06.CACHE, "personnage_ilots.png"), np.repeat(m[::-1, :, None], 3, 2))
    return img


# ====================================================================== contrôles : squelette, repos, poids

def controler_squelette(s):
    r, n = s["repos"], len(s["repos"].ordre)
    lim = cp.seuils()["os_max"]
    racines = [b for b in r.ordre if r.parent[b] is None]
    ok = n <= lim and racines == ["os_racine"] and r.tete["os_racine"].length < 1e-9
    print(f"SQUELETTE Rigify {s['rigify']} · {n} os / {lim} · racine {racines} à l'origine -> {'OK' if ok else 'ERREUR'}")
    for b in r.ordre:
        print(f"SQUELETTE   {b} (parent {r.parent[b]}) tête ({r.tete[b].x:+.4f} ; {r.tete[b].y:+.4f} ; {r.tete[b].z:.4f}) m")
    if not ok:
        erreur("squelette")


def controler_poids(s):
    """Influences, somme, sommets sans os, symétrie (pièces .L / .R sommet par sommet ; pièces centrales par miroir)."""
    cf = cp.seuils()
    maxi = max(len(w) for _, l in s["lot"] for w in l)
    vides = sum(1 for _, l in s["lot"] for w in l if not w)
    somme = max(abs(sum(w.values()) / sq.PAS_POIDS - 1.0) for _, l in s["lot"] for w in l)
    par = {pc.nom: (pc, l) for pc, l in s["lot"]}
    ech = lambda k: k[:-2] + {"_L": "_R", "_R": "_L"}[k[-2:]] if k[-2:] in ("_L", "_R") else k      # noqa: E731
    sym = 0.0
    for nom, (pc, l) in par.items():
        if nom.endswith(".R"):
            continue
        qc, lq = par[nom[:-2] + ".R"] if nom.endswith(".L") else (pc, l)
        t = KDTree(len(qc.v))
        for i, p in enumerate(qc.v):
            t.insert(p, i)
        t.balance()
        for p, w in zip(pc.v, l):
            m = {ech(k): n for k, n in w.items()}
            q = Vector((-p.x, p.y, p.z))
            cand = [i for _, i, d in t.find_range(q, 1e-5)]
            if not cand:
                if pc.nom.endswith(".L"):
                    erreur(f"symétrie : {nom} sans vis-à-vis")
                continue                                   # sommet d'une pièce centrale sans miroir exact
            sym = max(sym, min(max(abs(m.get(k, 0) - lq[i].get(k, 0)) for k in set(m) | set(lq[i])) for i in cand) / sq.PAS_POIDS)
    ok = maxi <= sq.INFLUENCES and not vides and somme <= cf["somme_poids"] and sym <= 1.0 / sq.PAS_POIDS + 1e-9
    print(f"POIDS {sum(len(l) for _, l in s['lot'])} sommets · influences max {maxi} / {sq.INFLUENCES} · écart de la somme "
          f"à 1 : {somme:.6f} · sans os {vides} · écart gauche / droite max {sym:.4f} -> {'OK' if ok else 'ERREUR'}")
    if not ok:
        erreur("poids")


def sommets_evalues(objs):
    """{nom: [positions monde après skinning]}"""
    dg = bpy.context.evaluated_depsgraph_get()
    res = {}
    for o in objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        res[o.name] = [ev.matrix_world @ v.co for v in me.vertices]
        ev.to_mesh_clear()
    return res


# ====================================================================== contrôles : poses

def placer(posees, m):
    res = []
    for pc in posees:
        q = pc.copie(pc.nom)
        q.v = [m @ p for p in pc.v]
        res.append(q)
    return res


def controler_fauteuil(nom, posees, m):
    cf, cfg = cp.seuils(), personnage.config()["placements"][nom]
    M = cp.placement(PIECE, cfg)
    ass = maison.pose_assise(PIECE, cfg["assise"])
    _, pavs = meubles.parties_monde(PIECE)[cfg["assise"]]
    F = {p["cle"]: p["monde"] for p in pavs}
    monde = placer(posees, M)
    pts = lambda *fam: [p for pc in monde if not fam or pc.famille in fam for p in pc.v]              # noqa: E731
    assise = next(b for k, b in F.items() if k.startswith("coussin_") and "dossier" not in k)
    sur = [p.z - assise[1][2] for p in pts("jambe_short", "poche", "rabat", "sweat", "jambe")
           if all(assise[0][i] <= p[i] <= assise[1][i] for i in (0, 1))]
    bas = min(sur)
    pen = {}
    for k, b in F.items():
        if b is not assise:
            fam = "dossier" if "dossier" in k else "accoudoirs" if "accoudoir" in k else "autres pavés"
            pen[fam] = max(pen.get(fam, 0.0), cp.pire_boite(pts(), b))
    pieds = pts("semelle", "tige", "bout")
    pen["pieds dans l'assise"] = cp.pire_boite(pieds, assise)
    ok = -cf["ecrasement_assise"] <= bas <= cf["ecart_assise"] and max(pen.values()) <= cf["penetration_siege"]
    b = M @ m["os_bassin"] @ Vector(BASSIN["tete"])
    g = maison.vers_gltf(*M.translation)
    print(f"FAUTEUIL {nom} : assise " + (f"écrasée de {mm(-bas)}" if bas < 0 else f"écart {mm(bas)}") + " · pénétration "
          + " · ".join(f"{k} {mm(v)}" for k, v in pen.items()) + f" -> {'OK' if ok else 'ERREUR'}")
    print(f"FAUTEUIL {nom} : décalage depuis le point de l'extra assise : avance {cfg['avance']:+.4f} m, hauteur "
          f"{cfg['hauteur']:+.4f} m · nœud racine glTF ({g[0]:.4f} ; {g[1]:.4f} ; {g[2]:.4f}), rotation y "
          f"{ass['rotation_y_deg']:g}° · bassin (Blender) ({b.x:.3f} ; {b.y:.3f} ; {b.z:.3f}) · dos à "
          f"{min(p.x for p in pts('sweat')) - max(q[1][0] for k, q in F.items() if 'dossier' in k):+.3f} m du dossier · dessous des pieds à "
          f"{min(p.z for p in pieds):.3f} m du sol · pieds {max(p.x for p in pieds) - assise[1][0]:+.3f} m au-delà du bord de l'assise")
    if not ok:
        erreur(f"fauteuil {nom}")


def controler_manga(nom, posees):
    cf, cfg = cp.seuils(), personnage.config()["placements"]["manga"]
    M = cp.placement(PIECE, cfg)
    lieu = cp.point_de_passage(PIECE, cfg)               # A07b : la place vient du point de passage du salon
    pos = lieu["position"][:2]
    monde = placer(posees, M)
    main = [p for pc in monde if pc.nom in ("main.R", "pouce.R") for p in pc.v]
    serie = "bas" if nom == "manga_bas" else "haut"
    tomes = cp.tomes(PIECE)
    zs = sorted({round(b[0][2], 3) for _, _, b in tomes})
    d, bloc, k, b = min(((min(cp.distance_boite(p, b) for p in main), c, k, b) for c, k, b in tomes
                         if round(b[0][2], 3) == zs[0 if serie == "bas" else -1]), key=lambda x: x[0])
    pav = {f"{n}/{p['cle']}": p["monde"] for n, (mb, ps) in meubles.parties_monde(PIECE).items() if mb["type"] != "tapis" for p in ps}
    pire = max(((cp.pire_boite([q for pc in monde for q in pc.v], bb), n) for n, bb in pav.items()), key=lambda x: x[0])
    ds, proche = min((cp.distance_boite(Vector((*pos, 0.0)), ((bb[0][0], bb[0][1], 0.0), (bb[1][0], bb[1][1], 0.0))), n)
                     for n, bb in pav.items())
    pas, libres, relies = meubles.positions_libres(PIECE)
    voisin = min(relies, key=lambda c: math.dist(libres[c], pos))
    dv = math.dist(libres[voisin], pos)
    pen_tome = max(cp.pire_boite(main, bb) for _, _, bb in tomes)
    ok = d <= cf["main_tome"] and ds >= cf["distance_meubles"] - 1e-9 and pire[0] <= cf["penetration_siege"] and dv <= pas
    g = maison.vers_gltf(*M.translation)
    print(f"MANGA {nom} : main à {mm(d)} du tome {bloc} n° {k + 1} (z {b[0][2]:.3f} … {b[1][2]:.3f}) · main dans un tome "
          f"{mm(pen_tome)} · corps dans un meuble {mm(pire[0])} · position (Blender) {tuple(pos)}, glTF ({g[0]:.3f} ; "
          f"{g[1]:.3f} ; {g[2]:.3f}), rotation {lieu['rotation_deg']}° · meuble le plus proche {proche} à {ds:.3f} m · case libre reliée à "
          f"apparition à {dv:.3f} m (pas {pas}) · wp {lieu['nom']}, voisins {', '.join(lieu['voisins'])} -> {'OK' if ok else 'ERREUR'}")
    if not ok:
        erreur(f"manga {nom}")


def matrice_apparition():
    """Place d'A06 : wp apparition, face à la caméra du salon."""
    cam = maison.camera_piece(PIECE)
    vb, _ = maison.vers_camera(cam["azimut_deg"], cam["elevation_deg"])
    wp = next(w for w in maison.points_de_passage(PIECE) if w["nom"] == "apparition")
    return Matrix.Translation((*wp["position"][:2], 0.0)) @ Matrix.Rotation(math.atan2(vb[0], -vb[1]), 4, "Z")


def controler_poses(s):
    cf, rep, w = cp.seuils(), [pc for pc, _ in s["lot"]], [x for _, x in s["lot"]]
    ep = [Vector((x * s["pr"].epaule.x, 0.0, s["pr"].epaule.z)) for x in (1, -1)]
    cfm = personnage.config()["manga_test"]
    att = cp.attache_manga(s["repos"], cfm)
    for nom, comb in [("repos", [])] + list(cf["combinaisons"].items()):
        m = sq.transformations(s["repos"], sq.pose(*comb))
        po = sq.poser_pieces(s["lot"], m)
        pen = cp.penetrations(rep, po, ep)
        vis, cache = [p for p in pen if p[3]], [p for p in pen if not p[3]]
        pv = vis[0][0] if vis else 0.0
        nb, total, _ = cp.dos_visibles(po)
        ret, ret_vus = cp.retournees(rep, po, m, w)
        sec = cp.sections(rep, po)
        ver = [cp.verres(po, s["info"], m["os_tete"], az) for az in (0.0, 45.0, -45.0)]
        ok = {"pénétration": pv <= cf["penetration_visible"], "envers": nb <= cf["envers_max"] * total and not ret_vus,
              "sections": max(sec.values()) <= cf["section_perte"], "verres": nom == "lecture" or min(ver) >= cf["verres"]}
        print(f"POSE {nom} ({' + '.join(comb) or 'pose A'}) : pénétration visible {mm(pv)}, cachée "
              f"{mm(cache[0][0] if cache else 0.0)} · envers vus {nb} rayons / {total} · triangles retournés {ret}, dont visibles "
              f"{len(ret_vus)} · perte de section " + " ".join(f"{k} {v:.0%}" for k, v in sec.items())
              + f" · verres face {ver[0]:.0%} 3/4 {ver[1]:.0%} {ver[2]:.0%} -> "
              + ("OK" if all(ok.values()) else "ERREUR " + ", ".join(k for k, v in ok.items() if not v)))
        for d, a, b, v, dec, p in pen:
            if d >= 1e-3:
                print(f"PENETRATION {nom} :   {a} dans {b} {mm(d)} · {'visible' if v else 'caché'}"
                      f"{' · emboîtées' if dec else ''} en ({p.x:+.3f} ; {p.y:+.3f} ; {p.z:.3f})")
        if not all(ok.values()):
            erreur(f"pose {nom}")
        if nom in ("assis_bord", "assis_allonge"):
            controler_fauteuil(nom, po, m)
        if nom.startswith("manga"):
            controler_manga(nom, po)
        if nom == "debout":
            bras = [matrice_apparition() @ p for pc in po if pc.famille in ("manche", "main", "pouce") for p in pc.v]
            _, can = meubles.parties_monde(PIECE)["canape"]
            print(f"SALON debout au wp apparition : bras à {min(cp.distance_boite(p, q['monde']) for p in bras for q in can):.3f} m du canapé")
        if "lecture" in comb:
            blocs = cp.manga_ouvert(cfm, att, m)
            mains = {c: [p for pc in po if pc.nom in ("main." + c, "pouce." + c) for p in pc.v] for c in "LR"}
            d = {c: min(personnage.BVHTree.FromPolygons([tuple(p) for p in q], cp.FACES_BLOC).find_nearest(p)[3] for q in blocs for p in l)
                 for c, l in mains.items()}
            dedans = {c: max(profondeur_bloc(q, p) for q in blocs for p in l) for c, l in mains.items()}
            print(f"MANGA {nom} : manga de test porté par {cfm['os']} · distance main gauche {mm(d['L'])}, main droite {mm(d['R'])} · "
                  f"doigts dans le livre L {mm(dedans['L'])} R {mm(dedans['R'])}")


def profondeur_bloc(q, p):
    """Profondeur du point p dans un pavé quelconque (8 sommets dans l'ordre de manga_ouvert), 0 dehors."""
    axes = [q[1] - q[0], q[2] - q[0], q[4] - q[0]]
    t = [(p - q[0]).dot(a) / a.length for a in axes]
    return max(0.0, min(min(x, a.length - x) for x, a in zip(t, axes)))


BASSIN = {}


# ====================================================================== relecture

def relire_skin(chemin, s, etiquette, lim_repos):
    """Applique repos et poses au squelette du GLB relu (la scène contient déjà ce GLB) ; chaque sommet est comparé au même
    sommet calculé par la source (correspondance établie au repos, par nœud et par position)."""
    arm = bpy.data.objects["personnage__racine"]
    objs = [o for o in bpy.data.objects if o.name.startswith("personnage__") and o.type == "MESH" and "__manga_" not in o.name]
    if set(b.name for b in arm.data.bones) != set(s["repos"].ordre):
        erreur(f"relecture {etiquette} : os {sorted(b.name for b in arm.data.bones)}")
        return
    parents = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
    if parents != s["repos"].parent:
        erreur(f"relecture {etiquette} : hiérarchie des os différente")
    groupes = {f"personnage__{k}": {pc.nom for pc in l} for k, l in personnage.groupes(s["pieces"]).items()}
    cf = cp.seuils()
    sq.appliquer(arm, sq.pose())
    lus = sommets_evalues(objs)
    corr, repos = {}, 0.0
    for o in objs:
        src = [(i, j, p) for i, (pc, _) in enumerate(s["lot"]) if pc.nom in groupes[o.name] for j, p in enumerate(pc.v)]
        t = KDTree(len(src))
        for k, (_, _, p) in enumerate(src):
            t.insert(p, k)
        t.balance()
        lst = []
        for p in lus[o.name]:
            d = t.find(p)[2]
            repos = max(repos, d)
            lst.append([src[k][:2] for _, k, _ in t.find_range(p, d + 2e-5)])     # sommets superposés : tous candidats
        corr[o.name] = lst
    res = []
    for nom, comb in cf["combinaisons"].items():
        p = sq.pose(*comb)
        sq.appliquer(arm, p)
        lus = sommets_evalues(objs)
        po = sq.poser_pieces(s["lot"], sq.transformations(s["repos"], p))
        res.append((max(min((v - po[i].v[j]).length for i, j in c) for n, l in corr.items() for v, c in zip(lus[n], l)), nom))
    sq.appliquer(arm, sq.pose())
    ok = repos <= lim_repos and max(res)[0] <= cf["ecart_relecture"]
    print(f"RELECTURE {etiquette} squelette : {len(parents)} os, mêmes noms et parents · repos {repos * 1000:.4f} mm / "
          f"{lim_repos * 1000:g} mm · poses " + " · ".join(f"{n} {e * 1000:.4f} mm" for e, n in res)
          + f" / {cf['ecart_relecture'] * 1000:g} mm -> {'OK' if ok else 'ERREUR'}")
    if not ok:
        erreur(f"relecture du squelette {etiquette}")


# ====================================================================== aperçus

def objet_manga(s, col):
    cfg = personnage.config()["manga_test"]
    me = bpy.data.meshes.new("APERCU_manga")
    o = bpy.data.objects.new("APERCU_manga", me)
    col.objects.link(o)
    v = [p for q in cp.manga_ouvert(cfg, cp.attache_manga(s["repos"], cfg), {cfg["os"]: Matrix.Identity(4)}) for p in q]
    me.from_pydata([tuple(p) for p in v], [], cp.FACES_BLOC + [tuple(i + 8 for i in f) for f in cp.FACES_BLOC])
    me.materials.append(materiaux.pbr_materiau("APERCU_MAT_manga", couleur=COULEUR_MANGA, rugosite=0.9))
    me.materials[0].use_backface_culling = False
    return o


def poser(s, arm, manga, comb, M=None):
    """Pose le personnage relu et le manga de test ; renvoie les objets à montrer en plus."""
    p = sq.pose(*comb)
    sq.appliquer(arm, p)
    arm.rotation_mode = "XYZ"
    arm.matrix_world = M or Matrix.Identity(4)
    manga.matrix_world = (M or Matrix.Identity(4)) @ sq.transformations(s["repos"], p)[personnage.config()["manga_test"]["os"]]
    bpy.context.view_layer.update()
    return [manga] if "lecture" in comb else []


def grille(images, colonnes, sep=8):
    import numpy as np
    h, w = max(i.shape[0] for i in images), max(i.shape[1] for i in images)
    n = -(-len(images) // colonnes)
    out = np.ones((n * h + (n - 1) * sep, colonnes * w + (colonnes - 1) * sep, 3))
    for k, i in enumerate(images):
        y, x = (k // colonnes) * (h + sep), (k % colonnes) * (w + sep)
        out[y:y + i.shape[0], x:x + i.shape[1]] = i
    return out


def apercus_studio(scene, col, cam, s, arm, perso, manga):
    comb = cp.seuils()["combinaisons"]
    pr = s["pr"]
    st = a06.studio(scene, col)

    def vue(noms, az, cible, haut, taille, el=8.0, sol=True):
        ex = poser(s, arm, manga, noms)
        return a06.vue(scene, cam, perso + ex + (st if sol else st[1:]), az, cible, haut, taille, el)
    mi = (0.0, 0.0, pr.H / 2 - 0.005)
    ims = [vue(comb[n], az, mi, HAUTEUR_POSE, TAILLE_POSE, sol=not n.startswith("assis")) for n, az in
           (("debout", 35), ("lecture", 35), ("assis_bord", 40), ("assis_allonge", 40), ("manga_bas", -40), ("manga_haut", -40),
            ("pas", 40), ("pas", 90))]
    coupe.ecrire_png(os.path.join(APERCUS, "poses.png"), grille(ims, 4))

    def pt(noms, os_, decal=(0.0, 0.0, 0.0)):
        m = sq.transformations(s["repos"], sq.pose(*noms))
        return tuple(m[os_] @ s["repos"].tete[os_] + Vector(decal))
    b, a = comb["assis_bord"], comb["assis_allonge"]
    ims = [vue(["assis_bord"], 25, pt(b, "os_bassin", (0.0, -0.12, 0.0)), 0.42, TAILLE_GROS, 12.0, False),
           vue(["assis_allonge"], 35, pt(a, "os_bassin", (0.0, -0.14, 0.0)), 0.42, TAILLE_GROS, 20.0, False),
           vue(["assis_bord"], 70, pt(b, "os_tibia_L"), 0.30, TAILLE_GROS, 5.0, False),
           vue(comb["lecture"], 60, pt(comb["lecture"], "os_avant_bras_L"), 0.34, TAILLE_GROS, 10.0),
           vue(comb["manga_haut"], -30, pt(comb["manga_haut"], "os_bras_R"), 0.40, TAILLE_GROS, 5.0),
           vue(comb["pas"], 100, pt(comb["pas"], "os_pied_R", (0.0, 0.0, -0.02)), 0.30, TAILLE_GROS, 8.0)]
    coupe.ecrire_png(os.path.join(APERCUS, "articulations.png"), grille(ims, 3))

    # short : modèle d'A06 reconstruit depuis les valeurs figées (pose A), même cadrage
    personnage.figer("figees_avant_a07")
    _, p6, _ = personnage.construire_pieces(s["nom"])
    c6 = personnage.cartes(p6)
    emp = personnage.empreinte(p6)
    png = os.path.join(TMP, "a06_normale.png")
    coupe.ecrire_png(png, c6["normale"][::-1])
    img = bpy.data.images.load(png)
    img.colorspace_settings.name = "Non-Color"
    col6 = outils.collection("AVANT_A06")
    objs6, _ = personnage.noeuds_finis(p6, col6, img, outils.empty("AVANT_racine", col6))
    personnage.figer(None)
    avant = list(objs6.values())
    print(f"APERCU short_avant_apres.png : modèle d'A06 {emp[0]} (valeurs figées), modèle d'A07 {s['signature'][0]}")
    cible = (0.0, 0.0, pr.L + 0.01)
    ims = []
    for az, el in ((0.0, 0.0), (35.0, 0.0)):
        ex = poser(s, arm, manga, [])
        ims += [a06.vue(scene, cam, o + st, az, cible, 0.44, TAILLE_SHORT, el) for o in (avant, perso + ex)]
    a05.coller(os.path.join(APERCUS, "short_avant_apres.png"), ims)
    for o in avant:
        o.hide_render = True
    scene.view_settings.exposure = 0.0


def apercus_salon(scene, col, cam, s, arm, perso, manga):
    import numpy as np
    comb, pl = cp.seuils()["combinaisons"], personnage.config()["placements"]
    salon = a05.importer_salon()
    apercu.regler_rendu(scene, taille=TAILLE_SALON)
    apercu.monde(scene)
    cam_c = maison.camera_piece(PIECE)
    facteurs = maison.led_intensite(PIECE)
    lampes = coupe.lampes_led({"vides": [o for o in salon if "__lumiere_led_" in o.name]}, col)
    led = next(o for o in salon if o.name.endswith("__led"))
    for m in led.data.materials:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                n.inputs["Emission Strength"].default_value *= facteurs["jour"]
    for lo in lampes:
        lo.data.energy *= facteurs["jour"]
    visibles = [o for o in salon if o.type == "MESH" and "__zone_clic" not in o.name] + lampes + [apercu.soleil("APERCU_soleil_iso", col)]

    def rendre(noms, M, cible=None, zoom=1.0, taille=TAILLE_SALON):
        ex = poser(s, arm, manga, noms, M)
        apercu.regler_rendu(scene, taille=taille)
        coupe.camera_de(cam, cam_c, taille)
        bpy.context.view_layer.update()
        if cible is not None:                             # même direction, recentrée et rapprochée
            r = cam.matrix_world.to_3x3()
            d = r.transposed() @ (Vector(cible) - cam.matrix_world.translation)
            cam.location = cam.location + r @ Vector((d.x, d.y, 0.0))
            cam.data.ortho_scale /= zoom
            bpy.context.view_layer.update()
        ch = os.path.join(TMP, "salon.png")
        apercu.rendre(scene, cam, ch, visibles + perso + ex)
        return a05.lire01(ch)
    demi = TAILLE_FAUTEUIL
    ims = []
    for n in ("assis_bord", "assis_allonge"):
        M = cp.placement(PIECE, pl[n])
        ims.append((rendre(comb[n], M, taille=demi), rendre(comb[n], M, M.translation + Vector((0.0, 0.0, 0.72)), 4.2, demi)))
    coupe.ecrire_png(os.path.join(APERCUS, "fauteuil_choix.png"), grille([ims[0][0], ims[1][0], ims[0][1], ims[1][1]], 2))
    coupe.ecrire_png(os.path.join(APERCUS, "salon_debout.png"), rendre(comb["debout"], matrice_apparition()))
    M = cp.placement(PIECE, pl["manga"])
    grand = rendre(comb["manga_haut"], M, taille=TAILLE_MANGA)
    t = (TAILLE_MANGA[1] // 2, TAILLE_MANGA[1] // 2)
    pres = [rendre(comb[n], M, M.translation + Vector((-0.15, 0.0, 0.72)), 4.0, t) for n in ("manga_bas", "manga_haut")]
    a05.coller(os.path.join(APERCUS, "salon_manga.png"), [grand, np.concatenate(pres, 0)])


def relecture_et_apercus():
    s = construire()
    cf = cp.seuils()
    for chemin, nom, lim in ((BRUT, "brut", cf["repos_brut"]), (OPTIMISE, "optimisé", cf["repos_optimise"])):
        a06.relire(chemin, s["pieces"], nom)              # scène vide ; elle garde l'optimisé, celui qu'on rend
        if erreurs:
            return
        relire_skin(chemin, s, nom, lim)
    if erreurs:
        return
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(APERCUS, exist_ok=True)
    a06.TMP = TMP
    scene = bpy.context.scene
    arm = bpy.data.objects["personnage__racine"]
    perso = [o for o in bpy.data.objects if o.name.startswith("personnage__") and o.type == "MESH"]
    col = outils.collection(COL_APERCU)
    cam = apercu.camera("APERCU_camera", col)
    manga = objet_manga(s, col)
    apercus_studio(scene, col, cam, s, arm, perso, manga)
    apercus_salon(scene, col, cam, s, arm, perso, manga)
    for f in os.listdir(TMP):
        os.remove(os.path.join(TMP, f))
    os.rmdir(TMP)


# ====================================================================== principal

def main():
    # A08 : même usage que a06_personnage.py, remplacé par a07_personnage.py
    print("ERREUR a07_personnage.py est retiré de la chaîne depuis A08 (module importé par a08_personnage.py) : "
          "lancer a08_personnage.py")
    raise SystemExit(1)


def main_a07():
    print(f"[a07] Blender {bpy.app.version_string} · maison.json version {maison.version()} · étape "
          f"{personnage.details()['etape']} · variante {personnage.config()['variante_retenue']}")
    if "--relire" in sys.argv:
        relecture_et_apercus()
    else:
        outils.nouvelle_scene()
        s1 = construire()["signature"]
        outils.nouvelle_scene()
        s = construire()
        s2 = s["signature"]
        print(f"IDEMPOTENCE {s['nom']} : 1re construction {s1[0]} ({s1[1]} sommets, {s1[2]} triangles, UV et normales {s1[3]}, "
              f"squelette et poids {s1[4]}) · 2e {s2[0]} ({s2[1]} sommets, {s2[2]} triangles, UV et normales {s2[3]}, squelette et "
              f"poids {s2[4]}) -> " + ("identiques" if s1 == s2 else "DIFFÉRENTES"))
        if s1 != s2:
            erreur("construction non idempotente")
        BASSIN["tete"] = s["repos"].tete["os_bassin"]
        a06.controles(s["nom"], s["pr"], s["pieces"], s["info"], s["cartes"])
        controler_squelette(s)
        controler_poids(s)
        controler_poses(s)
        img = ecrire_cartes(s["cartes"])
        for k, v in {"personnage": True, "variante": s["nom"], "etape": personnage.details()["etape"],
                     "maison_version": maison.version(), "hauteur_m": s["pr"].H}.items():
            s["arm"][k] = v
        som = {}
        objs, _ = personnage.noeuds_finis(s["pieces"], s["col"], img, None, som)
        sq.habiller(s["arm"], objs, s["lot"], som)
        export.glb(BRUT, [s["arm"]] + list(objs.values()), export_skins=True, export_influence_nb=sq.INFLUENCES)
        outils.sauvegarder(BLEND)
    if erreurs:
        print(f"[a07] {len(erreurs)} ERREUR(S)")
        raise SystemExit(1)
    print("[a07] terminé")


if __name__ == "__main__":
    main()
