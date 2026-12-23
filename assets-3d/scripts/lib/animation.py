"""Animations du personnage de Kevin's Room (A08) : clips décrits dans `personnage.animations` de maison.json, calculés
image par image en Python pur, puis écrits en actions Blender pour l'export.

  1. interpolation : cubique monotone (Fritsch et Carlson) sur les quaternions des os et le déplacement du bassin ; elle
     ne dépasse jamais une clé et s'arrête aux extrémités ; périodique pour les boucles ;
  2. jambes : cinématique inverse à deux os (cuisse, tibia) quand un pied doit rester à sa place au sol ;
  3. clips : `cles` (poses de `personnage.poses` à des instants donnés), `ondes` (pose tenue plus oscillations
     périodiques), `marche` (cycle sur place calculé à la vitesse donnée) ;
  4. actions : une piste NLA par clip sur l'armature, toutes les images écrites.

Une image est une pose de lib/squelette.py avec `quats` {os: Quaternion} (axes du personnage au repos) et `bassin`
(déplacement de os_bassin, m). Le nœud racine ne bouge jamais : le bassin porte tout le déplacement.
"""

import math

from mathutils import Euler, Matrix, Quaternion, Vector

import personnage
import squelette as sq

ITERATIONS = 20                 # marche : angle du pied et jambe se répondent, point fixe


def config():
    return personnage.config()["animations"]


def clips():
    return {k: v for k, v in config()["clips"].items() if k != "description"}


def images_s():
    return config()["images_s"]


# ====================================================================== 1. interpolation

def _pentes(ts, vs, periode):
    """Pentes de Fritsch et Carlson : nulles aux extremums locaux et, sans période, aux deux bouts."""
    n = len(ts)
    h = [ts[i + 1] - ts[i] for i in range(n - 1)]
    d = [(vs[i + 1] - vs[i]) / h[i] for i in range(n - 1)]

    def milieu(h0, h1, d0, d1):
        if d0 * d1 <= 0.0:
            return 0.0
        a, b = 2.0 * h1 + h0, h1 + 2.0 * h0
        return (a + b) / (a / d0 + b / d1)
    m = [0.0] + [milieu(h[i - 1], h[i], d[i - 1], d[i]) for i in range(1, n - 1)] + [0.0]
    if periode:
        m[0] = m[-1] = milieu(h[-1], h[0], d[-1], d[0])
    return m


def interpoler(ts, vs, t, periode=False):
    """Valeur en t de la courbe qui passe par (ts, vs) ; vs : listes de même longueur (une composante par place)."""
    if t <= ts[0]:
        return list(vs[0])
    if t >= ts[-1]:
        return list(vs[-1])
    i = max(k for k in range(len(ts) - 1) if ts[k] <= t)
    h = ts[i + 1] - ts[i]
    s = (t - ts[i]) / h
    a, b = (1.0 + 2.0 * s) * (1.0 - s) ** 2, s * (1.0 - s) ** 2
    c, d = s * s * (3.0 - 2.0 * s), s * s * (s - 1.0)
    res = []
    for k in range(len(vs[0])):
        col = [v[k] for v in vs]
        m = _pentes(ts, col, periode)
        res.append(a * col[i] + b * h * m[i] + c * col[i + 1] + d * h * m[i + 1])
    return res


def quats_de(p):
    """{os: Quaternion} d'une pose de squelette.pose(), sans les os intermédiaires."""
    return {k: Euler([math.radians(x) for x in a], "XYZ").to_quaternion() for k, a in p["angles"].items()}


# ====================================================================== 2. jambes

def _angles_deg(q):
    return [math.degrees(x) for x in q.to_euler("XYZ")]


def jambe(repos, base, cote, cheville, pied, lacet):
    """Quaternions {os: q} de la jambe `cote` ("_L", "_R") : la tête de os_pied va en `cheville` et le pied prend la
    rotation `pied` (Quaternion), dans le repère du personnage. base : matrice de os_bassin ; lacet : angle z de la
    cuisse (deg). Renvoie aussi l'écart (m) quand la cible est hors de portée."""
    h, g, c = (repos.tete[n + cote] for n in ("os_cuisse", "os_tibia", "os_pied"))
    a, b = (g - h).length, (c - g).length
    d = base.inverted() @ Vector(cheville) - h
    manque = max(0.0, d.length - (a + b))
    r = min(d.length, a + b)
    genou = math.acos(max(-1.0, min(1.0, (r * r - a * a - b * b) / (2.0 * a * b))))
    u = Matrix.Rotation(math.radians(-lacet), 3, "Z") @ d.normalized() * r
    # jambe repliée dans le plan de la cuisse : v = (0, vy, vz), genou vers l'avant
    vy, vz = b * math.sin(genou), -a - b * math.cos(genou)
    z1 = -math.sqrt(max(0.0, r * r - u.y * u.y))
    alpha = math.atan2(z1, u.y) - math.atan2(vz, vy)
    beta = math.atan2(-u.x, -u.z)
    cuisse = Euler((alpha, beta, math.radians(lacet)), "XYZ").to_quaternion()
    tibia = Euler((genou, 0.0, 0.0), "XYZ").to_quaternion()
    haut = base.to_quaternion() @ cuisse @ tibia
    return {"os_cuisse" + cote: cuisse, "os_tibia" + cote: tibia, "os_pied" + cote: haut.inverted() @ pied}, manque


class Appuis:
    """Place des deux pieds au sol dans une pose de référence ; `poser()` y ramène les jambes quand le bassin bouge."""

    def __init__(self, repos, p):
        self.repos = repos
        m = sq.transformations(repos, p)
        self.lacet = {c: p["angles"]["os_cuisse" + c][2] for c in sq.COTES}
        self.rot = {c: m["os_pied" + c].to_quaternion() for c in sq.COTES}
        self.cheville = {c: m["os_pied" + c] @ repos.tete["os_pied" + c] for c in sq.COTES}
        self.plante = {c: m["os_pied" + c] @ repos.tete["os_orteils" + c] for c in sq.COTES}

    def poser(self, p, talon=0.0):
        """Remplace les jambes de l'image p ; talon : talons levés de cet angle (deg), orteils à plat."""
        base = sq.transformations(self.repos, p)["os_bassin"]
        manque = 0.0
        for c in sq.COTES:
            leve = Quaternion((1.0, 0.0, 0.0), math.radians(talon))
            leve = self.rot[c] @ leve
            t = leve @ self.rot[c].inverted()
            cible = self.plante[c] + t @ (self.cheville[c] - self.plante[c])
            q, e = jambe(self.repos, base, c, cible, leve, self.lacet[c])
            q["os_orteils" + c] = Quaternion((1.0, 0.0, 0.0), math.radians(-talon))
            p["quats"].update(q)
            manque = max(manque, e)
        return manque


# ====================================================================== 3. clips

def _image(quats, bassin):
    return {"angles": {}, "quats": quats, "bassin": tuple(bassin)}


def _cle(cle):
    """Pose complète d'une clé : poses nommées, puis `angles` (clé sans côté = les deux, en miroir) et `bassin`."""
    p = sq.pose(*cle["poses"])
    for communs in (True, False):
        for os, a in cle.get("angles", {}).items():
            if os.endswith(sq.COTES) == communs:
                continue
            if os in sq.noms_os().values():
                p["angles"][os] = tuple(a)
            else:
                p["angles"][os + "_L"], p["angles"][os + "_R"] = tuple(a), (a[0], -a[1], -a[2])
    if "bassin" in cle:
        p["bassin"] = tuple(cle["bassin"])
    return p


def decalage_assise(piece="salon"):
    """Place de la pose assise retenue vue du point d'approche : déplacement du bassin (axes du personnage, m).
    A09 : calculé avec le siège au `repere_assise` de maison.json, pas à sa place du moment : l'arrondi en 32 bits dépend de la
    place, et les clips doivent rester identiques au bit près quand le siège bouge dans la pièce."""
    import controles_pose as cp
    pl = personnage.config()["placements"]
    ici = config()["repere_assise"]
    m = cp.placement(piece, pl["approche"], ici).inverted() @ cp.placement(piece, pl[config()["assise"]], ici)
    return m.translation.copy()


def _clip_cles(c, repos):
    """Clip `cles`. Bassin d'une clé : `bassin` (m) ; ou `assise` (m) : décalage depuis la place assise retenue.
    `appui` [t0, t1] : pieds tenus au sol (place de la pose `pieds`), `talon` (deg) lu sur les clés."""
    n = round(c["duree"] * images_s())
    ts, lots, bas, tal = [], [], [], []
    for cle in c["cles"]:
        p = _cle(cle)
        ts.append(cle["t"])
        lots.append(quats_de(p))
        b = Vector(p["bassin"])
        if "assise" in cle:
            b = decalage_assise() + Vector(cle["assise"])
        bas.append(list(b))
        tal.append([cle.get("talon", 0.0)])
    appuis = [(a["t"], Appuis(repos, sq.pose(*a["pieds"])), a.get("bassin")) for a in c.get("appuis", [])]
    for (t0, t1), ap, dec in appuis:
        if dec is not None:
            for k in ap.plante:
                ap.plante[k] += Vector(dec)
                ap.cheville[k] += Vector(dec)
        for i, t in enumerate(ts):                         # clés de la phase d'appui : jambes calculées
            if t0 <= t <= t1:
                p = _image(lots[i], bas[i])
                ap.poser(p, tal[i][0])
    os_ = sorted({k for l in lots for k in l})
    lignes = []
    for k in os_:
        l = [q.get(k, Quaternion()) for q in lots]
        for i in range(1, len(l)):
            if l[i].dot(l[i - 1]) < 0.0:
                l[i] = -l[i]
        lignes.append([list(q) for q in l])
    images, manque = [], 0.0
    for f in range(n + 1):
        t = f / images_s()
        q = {k: Quaternion(interpoler(ts, l, t)).normalized() for k, l in zip(os_, lignes)}
        p = _image(q, interpoler(ts, bas, t))
        for (t0, t1), ap, _ in appuis:
            if t0 <= t <= t1:
                manque = max(manque, ap.poser(p, interpoler(ts, tal, t)[0]))
        images.append(p)
    return images, manque


def _clip_ondes(c, repos):
    """Clip `ondes` : pose tenue, plus des rotations sinusoïdales [os, axe, amplitude deg, cycles, phase (tours)] et un
    déplacement du bassin [axe, amplitude m, cycles, phase]. Toutes partent de 0 : sin(2π(c·u + φ)) − sin(2πφ)."""
    n = round(c["duree"] * images_s())
    base = _cle(c)
    b0 = decalage_assise() if c.get("assise") else Vector(base["bassin"])
    q0 = quats_de(base)
    ap = Appuis(repos, base) if c.get("appui") else None
    onde = lambda u, k, ph: math.sin(2.0 * math.pi * (k * u + ph)) - math.sin(2.0 * math.pi * ph)      # noqa: E731
    images, manque = [], 0.0
    for f in range(n + 1):
        u = (f % n) / n
        q = {k: v.copy() for k, v in q0.items()}
        for nom, axe, amp, k, ph in c["ondes"]:
            v = Vector([float(i == "xyz".index(axe)) for i in range(3)])
            q[nom] = Quaternion(v, math.radians(amp * onde(u, k, ph))) @ q.get(nom, Quaternion())
        b = b0.copy()
        for axe, amp, k, ph in c.get("ondes_bassin", []):
            b["xyz".index(axe)] += amp * onde(u, k, ph)
        p = _image(q, b)
        if ap:
            manque = max(manque, ap.poser(p))
        images.append(p)
    return images, manque


def _clip_marche(c, repos, semelles):
    """Clip `marche` : cycle sur place. Le pied d'appui recule à `vitesse` ; il pose le talon, passe à plat, puis
    décolle le talon (angles `pied` : [part du cycle, angle deg], positif = pointe en l'air), et l'autre partie du cycle
    le ramène devant. Le pied le plus bas touche toujours le sol en appui. Droite = gauche décalée d'un demi-cycle."""
    n, v = round(c["duree"] * images_s()), c["vitesse"]
    part = c["part_appui"]
    course = v * c["duree"] * part                       # recul du pied pendant l'appui
    base, bras_a, bras_b = _cle(c), quats_de(sq.pose(*c["bras_avant"])), quats_de(sq.pose(*c["bras_arriere"]))
    q0 = quats_de(base)
    ecart = c["ecart_pieds"]
    ts = [x[0] for x in c["pied"]]
    ang = [[x[1]] for x in c["pied"]]
    tv, hv = [x[0] for x in c["leve"]], [[x[1]] for x in c["leve"]]
    ta, av = [x[0] for x in c["avance"]], [[x[1]] for x in c["avance"]]

    def pied(u, cote, phi):
        """(cheville, rotation, angle des orteils) à la phase u (0 : pose du talon), pied penché de phi degrés."""
        s = 1.0 if cote == "_L" else -1.0
        cou, pl = repos.tete["os_pied" + cote], repos.tete["os_orteils" + cote]
        r = Matrix.Rotation(math.radians(-phi), 3, "X")
        orteils = max(-c["orteils_max"], min(0.0, phi))    # talon levé : orteils à plat, pli limité
        lz = Matrix.Rotation(math.radians(s * c["ouverture"]), 3, "Z")
        pivot = Vector((cou.x, c["talon_y"], 0.0)) if phi > 0.0 else Vector((cou.x, pl.y, c["pivot_z"]))
        if u <= part:
            y = -0.5 * course + course * u / part        # appui : recule à vitesse constante (−y = devant)
            haut = 0.0
        else:
            w = (u - part) / (1.0 - part)
            y = 0.5 * course - course * interpoler(ta, av, w)[0]
            haut = interpoler(tv, hv, w)[0]
        y += c["centre_y"]
        ro = Matrix.Rotation(math.radians(orteils), 3, "X")
        axe = Vector((cou.x, cou.y, 0.0))

        def pose(p, k):                                  # point du pied au repos -> pied tourné autour du pivot
            q = pl + ro @ (p - pl)
            q = p * (1.0 - k) + q * k
            return lz @ (r @ (q - pivot) + pivot - axe) + axe          # l'ouverture tourne toujours autour de la cheville
        bas = min(pose(p, k).z for p, k in semelles[cote])
        decal = Vector((s * ecart - cou.x, y, haut - bas))
        return pose(cou, 0.0) + decal, (lz @ r).to_quaternion(), orteils
    images, manque = [], 0.0
    for f in range(n + 1):
        u = (f % n) / n + c["phase"]
        a = 2.0 * math.pi * u
        q = {k: w.copy() for k, w in q0.items()}
        for nom, axe, amp, k, ph in c["ondes"]:
            ax = Vector([float(i == "xyz".index(axe)) for i in range(3)])
            q[nom] = Quaternion(ax, math.radians(amp * math.sin(k * a + 2.0 * math.pi * ph))) @ q.get(nom, Quaternion())
        for cote, dec in (("_L", 0.5), ("_R", 0.0)):       # le bras va devant quand le pied opposé est devant
            if cote in c.get("bras_tenus", []):
                continue
            k = 0.5 + 0.5 * math.cos(a + 2.0 * math.pi * (dec + c["bras_phase"]))
            for os in ("os_bras", "os_avant_bras", "os_main"):
                q[os + cote] = bras_b[os + cote].slerp(bras_a[os + cote], k)
        b = Vector(base["bassin"])
        for axe, amp, k, ph in c["ondes_bassin"]:
            b["xyz".index(axe)] += amp * math.sin(k * a + 2.0 * math.pi * ph)
        p = _image(q, b)
        m = sq.transformations(repos, p)["os_bassin"]
        for cote, dec in (("_L", 0.0), ("_R", 0.5)):
            w = (u + dec) % 1.0
            phi = interpoler(ts, ang, w, True)[0]
            for _ in range(ITERATIONS):                    # la cheville ne dépasse pas `cheville_max` : le pied suit le tibia
                cible, rot, ort = pied(w, cote, phi)
                j, e = jambe(repos, m, cote, cible, rot, (1.0 if cote == "_L" else -1.0) * c["ouverture"])
                x = math.degrees(j["os_pied" + cote].to_euler("XYZ").x)
                trop = x - max(-c["cheville_max"], min(c["cheville_max"], x))
                phi += trop
            j["os_orteils" + cote] = Euler((math.radians(ort), 0.0, 0.0), "XYZ").to_quaternion()
            q.update(j)
            manque = max(manque, e)
        images.append(p)
    return images, manque


def semelles(lot):
    """{côté: [(sommet au repos, part des orteils)]} des semelles, pour poser le pied au sol."""
    return {"_" + pc.nom[-1]: [(p, w.get("os_orteils_" + pc.nom[-1], 0) / sq.PAS_POIDS) for p, w in zip(pc.v, ws)]
            for pc, ws in lot if pc.famille == "semelle"}


def calculer(nom, repos, lot):
    """Images (poses) du clip `nom`, de 0 à durée × images_s compris, et portée manquante des jambes (m)."""
    c = dict(clips()[nom])
    if "comme" in c:                                       # variante d'un autre clip
        c = {**clips()[c["comme"]], **c}
    return {"cles": _clip_cles, "ondes": _clip_ondes}[c["type"]](c, repos) if c["type"] != "marche" \
        else _clip_marche(c, repos, semelles(lot))


# ====================================================================== 4. actions Blender

def ecrire_actions(arm, tous):
    """Une action et une piste NLA par clip ({nom: images}) ; chaque image est une clé, en linéaire. Les courbes sont écrites
    d'un bloc, armature sans animation : posée clé à clé, la première image serait réévaluée avec les clips précédents."""
    import bpy
    bpy.context.scene.render.fps = images_s()
    actions = {}
    for nom, images in tous.items():
        val, avant = {}, {}
        for p in images:
            sq.appliquer(arm, p)
            for pb in arm.pose.bones:
                q = pb.rotation_quaternion.copy()
                if pb.name in avant and q.dot(avant[pb.name]) < 0.0:
                    q.negate()
                avant[pb.name] = q
                val.setdefault((pb.path_from_id("rotation_quaternion"), 4), []).append(tuple(q))
                if pb.name == "os_bassin":
                    val.setdefault((pb.path_from_id("location"), 3), []).append(tuple(pb.location))
        actions[nom] = val
    sq.appliquer(arm, sq.pose())
    ad = arm.animation_data_create()
    for nom, val in actions.items():
        act = bpy.data.actions.new(nom)
        ad.action = act
        for (chemin, n), l in val.items():
            for k in range(n):
                fc = act.fcurve_ensure_for_datablock(arm, chemin, index=k)
                fc.keyframe_points.add(len(l))
                fc.keyframe_points.foreach_set("co", [x for f, v in enumerate(l) for x in (float(f), v[k])])
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
                fc.update()
        fente = ad.action_slot
        ad.action = None
        piste = ad.nla_tracks.new()
        piste.name = nom
        bande = piste.strips.new(nom, 0, act)
        bande.name = nom
        bande.action_slot = fente
    sq.appliquer(arm, sq.pose())
