"""Squelette, poids et poses du personnage de Kevin's Room (A07 ; réutilisable par A08).

Tout vient des blocs `personnage.squelette` et `personnage.poses` de maison.json (CONVENTIONS §13). Trois parties :

  1. squelette : métarig « Basic Human » de Rigify (fourni avec Blender, aucun téléchargement) posé aux articulations
     du modèle, rig généré, puis armature d'export qui recopie les os de déformation (tête, queue, rouleau) sous une
     racine au sol, avec des noms stables (`os_…`). Six os intermédiaires (hanche, coude, genou) s'y ajoutent : ils
     tournent de la moitié de l'articulation et gardent le volume du pli ;
  2. poids : donnés pièce par pièce, d'après la place du sommet le long de sa chaîne d'os ; 4 influences au plus,
     multiples de 1/255 (la quantification du GLB ne les change donc pas), miroir exact gauche / droite ;
  3. poses : dictionnaires d'angles (degrés) ; transformations des os et des sommets en Python pur, et application à
     une armature Blender, qu'elle vienne du script ou d'un GLB relu.

Angles d'une pose : rotation de l'os par rapport à son parent, autour des axes du PERSONNAGE au repos (Blender : x vers
sa gauche, y vers l'arrière, z vers le haut), appliquées dans l'ordre x, y, z autour de la tête de l'os. Une clé sans
côté (`os_cuisse`) vaut pour les deux côtés, en miroir (x gardé, y et z changés de signe à droite).
"""

import math

from mathutils import Euler, Matrix, Quaternion, Vector

import personnage

PAS_POIDS = 255                 # poids multiples de 1/255 : ceux du GLB optimisé (octets normalisés)
INFLUENCES = 4                  # limite glTF d'un jeu JOINTS_0 / WEIGHTS_0
COTES = ("_L", "_R")
MIROIR = Matrix.Scale(-1.0, 4, (1.0, 0.0, 0.0))


def config():
    return personnage.config()["squelette"]


# ====================================================================== 1. squelette

def _cote(p, cote):
    return p.copy() if cote == "_L" else MIROIR @ p


def articulations(pr):
    """Centres d'articulation (repère Blender, m, côté gauche)."""
    c = config()["points"]
    x = pr.x_jambe
    z = [pr.L + k * pr.C for k in c["colonne"]]
    y_pied = personnage.config()["baskets"]["axe_cheville"] * pr.P
    return {"colonne": [Vector((0.0, 0.0, q)) for q in z] + [Vector((0.0, 0.0, pr.menton)), Vector((0.0, 0.0, pr.H))],
            "clavicule": Vector((c["clavicule_x"] * pr.W, 0.0, pr.epaule.z)), "epaule": pr.epaule.copy(),
            "coude": pr.epaule + pr.dir_bras * (0.5 * pr.B), "poignet": pr.poignet.copy(),
            "bout_main": pr.poignet + pr.dir_bras * pr.main,
            "hanche": Vector((x, 0.0, pr.L + c["hanche"] * pr.C)), "genou": Vector((x, 0.0, pr.genou)),
            "cheville": Vector((x, 0.0, pr.cheville)),
            "plante": Vector((x, y_pied - c["plante"] * pr.P, pr.semelle)),
            "pointe": Vector((x, y_pied - pr.P, pr.semelle)),
            "talon": Vector((x, y_pied, 0.0))}


def activer_rigify():
    import addon_utils
    mod = addon_utils.enable("rigify", default_set=True)
    if mod is None or not addon_utils.check("rigify")[1]:
        raise RuntimeError("Rigify indisponible")
    return ".".join(str(x) for x in addon_utils.module_bl_info(mod).get("version", ())), mod.__file__


def rig_rigify(pr, col):
    """Métarig Basic Human posé sur les articulations du modèle (os `retires` supprimés, cou en un os, membres en un
    segment), puis rig Rigify généré. Renvoie (métarig, rig), dans `col`, jamais exportés."""
    import bpy
    c, art = config()["rigify"], articulations(pr)
    # membres droits au repos : Rigify a besoin d'un léger pli pour trouver le sens du coude (arrière) et du genou (avant)
    art["coude"].y += c["pli_mini"]
    art["genou"].y -= c["pli_mini"]
    bpy.ops.object.armature_basic_human_metarig_add()
    mr = bpy.context.active_object
    mr.name = "PERSONNAGE_metarig"
    bpy.ops.object.mode_set(mode="EDIT")
    eb = mr.data.edit_bones
    for nm in c["retires"]:
        eb.remove(eb[nm])
    colonne = art["colonne"]
    for nm, a, b in zip(c["colonne"], colonne, colonne[1:]):
        eb[nm].head, eb[nm].tail = a, b
    eb[c["colonne"][-1]].parent = eb[c["colonne"][-2]]             # tête sur le cou, à la place de l'os de cou retiré
    eb[c["colonne"][-1]].use_connect = True
    for s, cote in ((".L", "_L"), (".R", "_R")):
        for nm, a, b in c["membres"]:
            eb[nm + s].head, eb[nm + s].tail = _cote(art[a], cote), _cote(art[b], cote)
        t, d = _cote(art["talon"], cote), Vector((c["talon_demi_largeur"] * pr.P, 0.0, 0.0))
        eb["heel.02" + s].head, eb["heel.02" + s].tail = (t - d, t + d) if cote == "_L" else (t + d, t - d)
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in mr.pose.bones:
        if pb.rigify_type in ("limbs.arm", "limbs.leg"):
            pb.rigify_parameters.segments = 1
            pb.rigify_parameters.rotation_axis = "x"
    bpy.ops.pose.rigify_generate()
    rig = bpy.context.active_object
    rig.name = "PERSONNAGE_rig"
    for o in (mr, rig):
        for k in list(o.users_collection):
            k.objects.unlink(o)
        col.objects.link(o)
    return mr, rig


def _os_def(rig):
    """{nom DEF: (tête, queue, rouleau, parent DEF)} : le parent est le premier os de déformation en remontant la
    hiérarchie du rig (un os ORG-x compte pour DEF-x)."""
    import bpy
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    noms = {b.name for b in eb if b.use_deform}
    res = {}
    for b in eb:
        if not b.use_deform:
            continue
        p, parent = b.parent, None
        while p is not None and parent is None:
            org = "DEF-" + p.name[4:] if p.name.startswith("ORG-") else p.name
            parent = org if org in noms and org != b.name else None
            p = p.parent
        res[b.name] = (tuple(round(v, 6) for v in b.head), tuple(round(v, 6) for v in b.tail), round(b.roll, 6), parent)
    bpy.ops.object.mode_set(mode="OBJECT")
    return res


def noms_os():
    """{nom DEF de Rigify: nom exporté}, dans l'ordre de maison.json, les deux côtés."""
    res = {}
    for d, nom in config()["noms"].items():
        if d.endswith("."):
            res[d + "L"], res[d + "R"] = nom + "_L", nom + "_R"
        else:
            res[d] = nom
    return res


def intermediaires():
    """{os intermédiaire: os dont il prend la moitié de la rotation}, les deux côtés."""
    return {k + c: v + c for k, v in config()["intermediaires"].items() if k != "description" for c in COTES}


def armature(rig, col, nom="personnage__racine"):
    """Armature d'export : `os_racine` au sol, copies des os DEF du rig, os intermédiaires. L'objet armature EST le
    nœud racine du personnage."""
    import bpy
    defs, noms, moities = _os_def(rig), noms_os(), intermediaires()
    if set(defs) != set(noms):
        raise RuntimeError(f"os DEF de Rigify inattendus : {sorted(set(defs) ^ set(noms))}")
    ad = bpy.data.armatures.new(nom)
    arm = bpy.data.objects.new(nom, ad)
    col.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ad.edit_bones
    r = eb.new("os_racine")
    r.head, r.tail = (0.0, 0.0, 0.0), (0.0, 0.0, config()["points"]["racine_longueur"])
    for d, nm in noms.items():
        h, t, roll, _ = defs[d]
        b = eb.new(nm)
        b.head, b.tail, b.roll = h, t, roll
    for d, nm in noms.items():
        eb[nm].parent = eb[noms[defs[d][3]]] if defs[d][3] else r
    for nm, suit in moities.items():
        s = eb[suit]
        b = eb.new(nm)
        b.head, b.tail, b.roll = s.head, s.head + (s.tail - s.head) * 0.5, s.roll
        b.parent = s.parent
    for b in eb:
        b.use_connect, b.use_deform = False, True
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm, defs


class Repos:
    """Repos du squelette en Python pur : os dans l'ordre des parents, têtes et parents."""

    def __init__(self, arm):
        self.ordre, self.tete, self.parent = [], {}, {}
        self.queue = {}

        def suivre(b):
            self.ordre.append(b.name)
            self.tete[b.name] = b.head_local.copy()
            self.queue[b.name] = b.tail_local.copy()
            self.parent[b.name] = b.parent.name if b.parent else None
            for e in sorted(b.children, key=lambda x: x.name):
                suivre(e)
        for b in arm.data.bones:
            if b.parent is None:
                suivre(b)


# ====================================================================== 2. poids

def _lisse(x, a, b):
    s = min(1.0, max(0.0, (x - a) / (b - a)))
    return s * s * (3.0 - 2.0 * s)


def _chaine(s, noms, joints, demi):
    """Fondus successifs le long d'une chaîne d'os : s = place, joints[i] = passage de noms[i] à noms[i + 1]."""
    k = [_lisse(s, j - d, j + d) for j, d in zip(joints, demi)]
    w, reste = {}, 1.0
    for i, nm in enumerate(noms):
        part = reste * (1.0 - k[i]) if i < len(k) else reste
        w[nm] = w.get(nm, 0.0) + part
        reste -= part
    return w


def _pli(s, demi, avant, milieu, apres):
    """Articulation à os intermédiaire : avant -> milieu (demi-rotation) sur [-demi, 0], milieu -> après sur [0, demi]."""
    if s <= 0:
        k = _lisse(s, -demi, 0.0)
        return {avant: 1.0 - k, milieu: k}
    k = _lisse(s, 0.0, demi)
    return {milieu: 1.0 - k, apres: k}


def _arrondir(w):
    """4 influences au plus, multiples de 1/255, somme exactement 1 ; ordre stable (poids décroissant, puis nom)."""
    t = sorted(((v, k) for k, v in w.items() if v > 0.0), key=lambda x: (-round(x[0], 9), x[1]))[:INFLUENCES]
    total = sum(v for v, _ in t)
    q = [[k, int(math.floor(v / total * PAS_POIDS + 0.5))] for v, k in t]
    q[0][1] += PAS_POIDS - sum(n for _, n in q)
    return {k: n for k, n in q if n > 0}


class Poids:
    """Poids d'un sommet selon sa pièce (tableau pièces -> os d'A06 §3.9)."""

    def __init__(self, pr):
        self.pr, self.c, self.a = pr, config()["poids"], articulations(pr)

    def colonne(self, p):
        c, z = self.c["colonne"], [q.z for q in self.a["colonne"]]
        noms = ["os_bassin", "os_colonne_1", "os_colonne_2", "os_poitrine"]
        return _chaine(p.z, noms, z[1:4], [c["demi"]] * 3)

    def cou(self, p):
        c, z = self.c["cou"], [q.z for q in self.a["colonne"]]
        return _chaine(p.z, ["os_poitrine", "os_cou", "os_tete"], [z[4] + c["decale"], z[5] + c["decale_tete"]],
                       [c["demi"], c["demi_tete"]])

    def sweat(self, p):
        w, c = self.colonne(p), self.c["sweat"]
        # encolure : suit un peu le cou, comme le col
        k = c["encolure"] * _lisse(p.z, self.pr.z_col - c["encolure_h"], self.pr.z_col)
        w = {n: v * (1.0 - k) for n, v in w.items()}
        w["os_cou"] = k
        # épaule : le tissu autour de la manche suit la clavicule
        d = (Vector((abs(p.x), p.y, p.z)) - self.a["epaule"]).length
        k = c["epaule"] * (1.0 - _lisse(d, c["epaule_r"][0], c["epaule_r"][1]))
        if k > 0.0:
            w = {n: v * (1.0 - k) for n, v in w.items()}
            w["os_epaule" + ("_L" if p.x > 0 else "_R")] = k
        return w

    def col(self, p):
        k = self.c["sweat"]["encolure"]
        return {"os_poitrine": 1.0 - k, "os_cou": k}

    def manche(self, p):
        c, s = self.c["poignet"], (p - self.a["epaule"]).dot(self.pr.dir_bras)
        w = _pli(s - 0.5 * self.pr.B, self.c["coude"], "os_bras_L", "os_coude_L", "os_avant_bras_L")
        # le bord-côte suit la main en partie : il s'ouvre du côté du pli au lieu d'être traversé
        k = c["part"] * _lisse(s, self.pr.B - c["longueur"], self.pr.B)
        if k > 0.0:
            w = {n: v * (1.0 - k) for n, v in w.items()}
            w["os_main_L"] = k
        return w

    def jambe(self, p):
        if p.z < 0.5 * (self.pr.genou + self.pr.cheville):
            return self.chaussette(p)
        return _pli(self.pr.genou - p.z, self.c["genou"], "os_cuisse_L", "os_genou_L", "os_tibia_L")

    def chaussette(self, p):
        c = self.c["cheville"]
        k = _lisse(self.pr.cheville + c["dessus"] - p.z, -c["demi"], c["demi"])
        return {"os_tibia_L": 1.0 - k, "os_pied_L": k}

    def pied(self, p):
        c, y = self.c["orteils"], self.a["plante"].y
        k = _lisse(y - p.y, -c["demi"], c["demi"])
        return {"os_pied_L": 1.0 - k, "os_orteils_L": k}

    def short(self, p):
        if abs(p.x) < 1e-6:
            return {"os_bassin": 1.0}                 # couture commune aux deux côtés : un seul sommet, un seul poids
        c, h = self.c["hanche"], self.a["hanche"]
        k = min(1.0, max(0.0, p.x / c["largeur"]))
        pli = h.z + c["pente"][0] + (c["pente"][1] - c["pente"][0]) * k
        pli -= c["devant"] * min(1.0, max(0.0, -p.y / c["profondeur"]))      # l'aine est plus basse que la fesse
        s = pli - p.z
        w = _pli(s, c["demi"], "os_bassin", "os_hanche_L", "os_cuisse_L")
        # la couture du milieu suit le bassin ; l'effet s'éteint vers le dehors et sous l'entrejambe
        g = 1.0 - (1.0 - _lisse(p.x, 0.0, c["milieu"])) * _lisse(p.z, c["entrejambe"][0], c["entrejambe"][1])
        r = {n: v * g for n, v in w.items()}
        r["os_bassin"] = r.get("os_bassin", 0.0) + 1.0 - g
        return r

    def de(self, pc, p):
        """Poids {os: n} (n / 255) du sommet p (repos) de la pièce pc ; calcul à gauche, miroir à droite."""
        droite = pc.nom.endswith(".R")
        q = MIROIR @ p if droite else p
        f = {"sweat": self.sweat, "col": self.col, "cou": self.cou, "manche": self.manche, "jambe": self.jambe,
             "chaussette": self.chaussette, "jambe_short": self.short}.get(pc.famille)
        if f is None:
            if pc.famille in ("poche", "rabat"):
                w = {"os_cuisse_L": 1.0}
            elif pc.famille in ("tige", "semelle", "bout", "languette", "lacet", "oeillet"):
                w = self.pied(q)
            else:
                raise ValueError(f"poids : pièce {pc.nom} sans règle")
        else:
            w = f(q)
        w = _arrondir(w)
        if droite:
            w = {(k[:-2] + "_R" if k.endswith("_L") else k): n for k, n in w.items()}
        return w


def attaches():
    """{groupe rigide de details.noeuds: os qui le porte}."""
    return {k: v for k, v in config()["attaches"].items() if k != "description"}


def poids_pieces(pr, pieces):
    """[(pièce, [{os: n}, …])] ; les pièces des groupes rigides sont à 255 sur leur os (contrôles en Python pur ; dans
    le GLB, ce sont des nœuds enfants de l'os, sans poids)."""
    p = Poids(pr)
    rig = {id(pc): att for cle, att in attaches().items() for pc in personnage.groupes(pieces)[cle]}
    return [(pc, [{rig[id(pc)]: PAS_POIDS}] * len(pc.v) if id(pc) in rig else [p.de(pc, v) for v in pc.v]) for pc in pieces]


# ====================================================================== 3. poses

def _nettoyer(d):
    return {k: v for k, v in d.items() if k != "description"}


def poses():
    return _nettoyer(personnage.config()["poses"])


def pose(*noms):
    """Pose composée : chaque nom, dans l'ordre, remplace les os qu'il décrit (et `hérite` d'une autre pose).
    Renvoie {"angles": {os: (x, y, z) en degrés}, "bassin": déplacement (m), ...}, côtés développés."""
    tout, res = poses(), {"angles": {}, "bassin": (0.0, 0.0, 0.0)}
    connus = set(noms_os().values())

    def ajouter(nom):
        d = tout[nom]
        for h in d.get("herite", []):
            ajouter(h)
        for communs in (True, False):                       # les clés d'un seul côté passent après les clés communes
            for os, a in d["angles"].items():
                if (os + "_L" in connus) != communs:
                    continue
                if communs:
                    res["angles"][os + "_L"] = tuple(a)
                    res["angles"][os + "_R"] = (a[0], -a[1], -a[2])
                elif os in connus:
                    res["angles"][os] = tuple(a)
                else:
                    raise ValueError(f"pose {nom} : os inconnu {os}")
        if "bassin" in d:
            res["bassin"] = tuple(d["bassin"])
    for n in noms:
        ajouter(n)
    return res


def rotations(p):
    """{os: Matrix 3 × 3} dans les axes du personnage au repos, os intermédiaires compris (moitié de l'articulation)."""
    r = {k: Euler([math.radians(x) for x in a], "XYZ").to_quaternion() for k, a in p["angles"].items()}
    r.update(p.get("quats", {}))                          # A08 : images d'animation (lib/animation.py)
    for k, suit in intermediaires().items():
        if suit in r:
            r[k] = Quaternion().slerp(r[suit], 0.5)
    return {k: q.to_matrix() for k, q in r.items()}


def transformations(repos, p):
    """{os: Matrix 4 × 4} repos -> pose, dans le repère du personnage (les matrices de skinning)."""
    r, m = rotations(p), {}
    for nm in repos.ordre:
        h = repos.tete[nm]
        t = Matrix.Translation(h) @ r[nm].to_4x4() @ Matrix.Translation(-h) if nm in r else Matrix.Identity(4)
        if nm == "os_bassin":
            t = Matrix.Translation(Vector(p["bassin"])) @ t
        par = repos.parent[nm]
        m[nm] = m[par] @ t if par else t
    return m


def poser_points(points, poids, m):
    """Skinning linéaire : [Vector] posés. poids : [{os: n / 255}]."""
    res = []
    for v, w in zip(points, poids):
        q = Vector((0.0, 0.0, 0.0))
        for os, n in w.items():
            q += (m[os] @ v) * n
        res.append(q / PAS_POIDS)
    return res


def poser_pieces(lot, m):
    """Copies posées des pièces (mêmes faces) : lot = poids_pieces()."""
    res = []
    for pc, w in lot:
        q = pc.copie(pc.nom)
        q.v = poser_points(pc.v, w, m)
        res.append(q)
    return res


def appliquer(arm, p):
    """Pose une armature Blender (celle du script ou celle d'un GLB relu : ses axes d'os peuvent différer). La
    rotation est donnée dans les axes du personnage : base⁻¹ · R · base."""
    import bpy
    r = rotations(p)
    for pb in arm.pose.bones:
        b = pb.bone.matrix_local.to_3x3().normalized()
        pb.rotation_mode = "QUATERNION"
        pb.scale = (1.0, 1.0, 1.0)
        pb.location = b.inverted() @ Vector(p["bassin"]) if pb.name == "os_bassin" else (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (b.inverted() @ r[pb.name] @ b).to_quaternion() if pb.name in r else (1.0, 0.0, 0.0, 0.0)
    bpy.context.view_layer.update()


def habiller(arm, objs, lot, sommets):
    """Skin de personnage__corps (groupes de sommets, modificateur Armature) ; tête et mains : enfants de leur os,
    à leur place de repos. lot : poids_pieces() ; sommets : rempli par personnage.noeuds_finis()."""
    par_nom = {pc.nom: w for pc, w in lot}
    corps = objs["corps"]
    for b in arm.data.bones:
        corps.vertex_groups.new(name=b.name)
    vus = set()
    for (nom, i), s in sommets["corps"]:
        if s in vus:
            continue
        vus.add(s)
        for os, n in sorted(par_nom[nom][i].items()):
            corps.vertex_groups[os].add([s], n / PAS_POIDS, "REPLACE")
    corps.parent = arm
    corps.modifiers.new("Armature", "ARMATURE").object = arm
    for cle, os in attaches().items():
        o, b = objs[cle], arm.data.bones[os]
        o.parent, o.parent_type, o.parent_bone = arm, "BONE", os
        # Blender place l'enfant à la queue de l'os : on annule ce décalage pour garder la place de repos
        o.matrix_parent_inverse = (b.matrix_local @ Matrix.Translation((0.0, b.length, 0.0))).inverted()
    return corps
