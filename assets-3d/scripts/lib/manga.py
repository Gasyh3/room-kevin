"""Manga tenu par le personnage (A08) : deux petits maillages rigides, fermé et ouvert, portés par le même os. Dimensions
d'un tome du salon (`style_petits_objets.modeles.mangas.tome`), couleur de sa série, aplats seulement ; le reste vient de
`personnage.manga` et `personnage.manga_test` de maison.json (place dans la main pendant la lecture).

Repère du livre : x en travers, y vers le haut des pages, z vers le lecteur, origine au milieu du dos. Le livre fermé
occupe la place de la moitié droite du livre ouvert : la couverture tenue ne bouge pas quand on passe de l'un à l'autre.
"""

import math

from mathutils import Matrix, Vector

import controles_pose as cp
import maison
import personnage
import petits_objets

ETATS = ("ferme", "ouvert")


def config():
    return personnage.config()["manga"]


def tome():
    """(épaisseur, profondeur, hauteur) d'un tome du salon."""
    return petits_objets.style()["modeles"]["mangas"]["tome"]


def couleurs():
    """{matériau: {couleur, rugosite}} : couverture à la couleur de la série prise, pages du salon."""
    c = config()
    m = next(o for o in maison.piece(c["piece"])["petits_objets"] if o["nom"] == "mangas")
    case = next(k for k in m["cases"] if k["case"] == c["serie"]["case"])
    r = c["rugosite"]
    return {"manga_couverture": {"couleur": case["series"][c["serie"]["rang"]]["couleur"], "rugosite": r},
            "manga_pages": {"couleur": m["couleurs_annexes"]["pages"], "rugosite": r},
            "manga_encre": {"couleur": c["encre"], "rugosite": r}}


def attache(repos_sq):
    """Matrice du livre dans le repère de repos du personnage, liée à l'os qui le porte. Place d'A07 à peine corrigée : le
    bas du livre entrait de 14 mm dans les poignets des manches."""
    c = config()
    return cp.attache_manga(repos_sq, {**personnage.config()["manga_test"], **{k: c[k] for k in ("os", "centre", "bascule_deg")}})


def _moitie(s):
    return Matrix.Rotation(math.radians(-s * (180.0 - personnage.config()["manga_test"]["ouverture_deg"]) / 2.0), 4, "Y")


def _cote_tenu():
    return -1.0 if config()["os"].endswith("_R") else 1.0


def blocs(etat, m):
    """Volumes de contrôle dans le repère de la matrice m (os posé @ attache) : listes de 8 sommets (cp.FACES_BLOC)."""
    e, prof, h = tome()
    cotes, ep = ((1.0, -1.0), e / 2.0) if etat == "ouvert" else ((_cote_tenu(),), e)
    return [[m @ _moitie(s) @ Vector((s * x, y, z)) for z in (0.0, ep) for y in (-h / 2.0, h / 2.0) for x in (0.0, prof)]
            for s in cotes]


def faces(etat):
    """[(4 points dans le repère du livre, matériau)] : cartons, dos, pages en retrait, cases dessinées."""
    c, (e, prof, h) = config(), tome()
    k, r = c["carton"], c["retrait_pages"]
    res = []

    def pave(mat, s, x, y, z, cotes):
        """Faces `cotes` d'un pavé (x mesuré depuis le dos, du côté s), normales vers l'extérieur."""
        q = {"-x": ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)), "+x": ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)),
             "-y": ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)), "+y": ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)),
             "-z": ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)), "+z": ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))}
        for cle in cotes:
            pts = [Vector((s * x[a], y[b], z[d])) for a, b, d in q[cle]]
            res.append(([_moitie(s) @ p for p in (pts if s > 0 else reversed(pts))], mat))
    toutes, ht, hp = ("-x", "+x", "-y", "+y", "-z", "+z"), (-h / 2, h / 2), (-h / 2 + r, h / 2 - r)
    bande = c["bandeau"]
    if etat == "ferme":
        s = _cote_tenu()
        pave("manga_couverture", s, (0.0, prof), ht, (0.0, k), toutes)
        pave("manga_couverture", s, (0.0, prof), ht, (e - k, e), toutes)
        pave("manga_couverture", s, (0.0, k), ht, (k, e - k), ("-x",))
        pave("manga_pages", s, (k, prof - r), hp, (k, e - k), ("+x", "-y", "+y"))
        for z, cote in ((-c["relief"], "-z"), (e + c["relief"], "+z")):
            pave("manga_pages", s, [prof * b for b in bande["x"]], [h * b for b in bande["y"]], (z, z), (cote,))
        return res
    for s in (1.0, -1.0):
        pave("manga_couverture", s, (0.0, prof), ht, (0.0, k), toutes)
        pave("manga_pages", s, (0.0, prof - r), hp, (k, e / 2.0), ("+x", "-y", "+y", "+z"))
        z = e / 2.0 + c["relief"]
        for x0, x1, y0, y1 in c["cases"]["gauche" if s > 0 else "droite"]:
            pave("manga_encre", s, (prof * x0, prof * x1), (h * y0, h * y1), (z, z), ("+z",))
    return res


def objets(col, arm, repos_sq):
    """{état: objet} : maillages dans le repère de repos du personnage, enfants de l'os qui tient le livre."""
    import bpy
    att, os_ = attache(repos_sq), config()["os"]
    mats = {k: personnage.materiau_fini(f"MAT_personnage_{k}", v) for k, v in couleurs().items()}
    res = {}
    for etat in ETATS:
        nom, fs = f"personnage__manga_{etat}", faces(etat)
        me = bpy.data.meshes.new(nom)
        me.from_pydata([tuple(att @ p) for f, _ in fs for p in f], [], [tuple(range(4 * i, 4 * i + 4)) for i in range(len(fs))])
        noms = list(dict.fromkeys(m for _, m in fs))
        for k in noms:
            me.materials.append(mats[k])
        me.polygons.foreach_set("material_index", [noms.index(m) for _, m in fs])
        me.update()
        o = bpy.data.objects.new(nom, me)
        o["manga"] = etat
        o["visible_au_depart"] = False
        col.objects.link(o)
        b = arm.data.bones[os_]
        o.parent, o.parent_type, o.parent_bone = arm, "BONE", os_
        o.matrix_parent_inverse = (b.matrix_local @ Matrix.Translation((0.0, b.length, 0.0))).inverted()
        res[etat] = o
    return res
