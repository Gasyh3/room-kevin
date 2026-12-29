"""A12b — le personnage dans le bureau, mesuré sur les maillages des GLB bruts. Python pur (projection : a09_masquage.py).

  1. assis sur la chaise (clip `lire`, posé comme au fauteuil du salon) : part visible de la tête et du buste à la caméra du
     bureau. Référence : leurs pixels visibles quand le personnage est seul (ce qu'il se cache lui-même ne compte pas) ;
  2. clips `asseoir`, `lire`, `se_lever` : profondeur du corps et du manga dans chaque pavé de la chaise (points tous les
     12 mm sur les triangles, pavés à angles vifs : majorant) ;
  3. les mêmes mesures pour les variantes de la chaise (pièces[bureau].variantes_chaise), sur leurs pavés, et le passage qu'elles
     laissent ; la chaise du GLB est mesurée sur son vrai maillage ;
  4. debout aux points `diplomes` et `competences` : regard vers la zone, part de la zone cachée, trajets depuis les autres points.
Seuils : pièces[bureau].controle_assise et masquage_zones, personnage.animations.controles de maison.json.
Écrit controle/a12b_mesures.json (non versionné), lu par a12b_apercus.py.

Usage, depuis la racine du dépôt :  python3 assets-3d/scripts/a12b_controle.py
"""

import json
import math
import multiprocessing
import os

from a09_masquage import BRUT, Glb, Vue, maison, produit, trs

import meubles
import sieges

PIECE = "bureau"
SORTIE = os.path.join(os.path.dirname(BRUT), "..", "controle", "a12b_mesures.json")
CFG = maison._brute(PIECE)["controle_assise"]
G, P = Glb(os.path.join(BRUT, f"{PIECE}.glb")), Glb(os.path.join(BRUT, "personnage.glb"))
RACINE = P.noeuds[P.index["personnage__racine"]]["extras"]
_c = G.noeuds[G.index[f"{PIECE}__camera_cible"]]["extras"]
VUE = Vue(_c["azimut_deg"], _c["elevation_deg"], CFG["pas_m"])
CHAISE = f"{PIECE}__{maison._brute(PIECE)['variantes_chaise']['siege']}"


# ====================================================================== personnage

def _familles():
    """Famille de chaque triangle du corps : `buste` si l'os dominant en est un, sinon le nom de l'os."""
    x = P.noeuds[P.index["personnage__corps"]]
    noms = [P.noeuds[j]["name"] for j in P.g["skins"][x["skin"]]["joints"]]
    res = []
    for p in P.g["meshes"][x["mesh"]]["primitives"]:
        os_ = [noms[j[max(range(4), key=lambda k: w[k])]] for j, w in
               zip(P.lire(p["attributes"]["JOINTS_0"]), P.lire(p["attributes"]["WEIGHTS_0"]))]
        ids = [k[0] for k in P.lire(p["indices"])]
        for k in range(0, len(ids), 3):
            n = sorted(os_[i] for i in ids[k:k + 3])
            n = max(n, key=n.count)
            res.append("buste" if n in CFG["os_buste"] else n)
    return res


FAMILLES = _familles()


def personnage(clip, t, x, y, rotation_deg):
    """{famille: triangles monde (glTF)} ; racine en (x, y) Blender, rotation Blender autour de z (0 = face à −y)."""
    r = math.radians(rotation_deg) / 2
    base = produit(trs({"translation": (x, 0.0, -y)}), trs({"rotation": (0.0, math.sin(r), 0.0, math.cos(r))}))
    po, livres, res = P.poses(clip, t), RACINE["animations"][clip].get("manga", {}), {}
    for i, n in enumerate(P.noeuds):
        nom = n["name"]
        if "mesh" not in n or ("__manga_" in nom and not any(d <= t < f for d, f in [livres.get(nom, (1, 0))])):
            continue
        tr = P.triangles(i, po, base)
        if nom == "personnage__corps":
            for f, q in zip(FAMILLES, tr):
                res.setdefault(f, []).append(q)
        else:
            res.setdefault({"personnage__tete": "tete"}.get(nom, nom.replace("personnage__", "")), []).extend(tr)
    return res


def silhouette(arg):
    """{pixel: (profondeur, famille)} du personnage seul."""
    res = {}
    for f, tr in personnage(*arg).items():
        for q, z in VUE.profondeurs(tr).items():
            if z > res.get(q, (-math.inf,))[0]:
                res[q] = (z, f)
    return res


def points_assis(arg):
    """Points du personnage dans le repère du siège (origine : point d'assise, regard −y), sans doublon à 4 mm près."""
    clip, t, recul = arg
    pas, res = CFG["pas_points_m"], {}
    for f, tr in personnage(clip, t, 0.0, -recul, 0.0).items():
        for a, b, c in tr:
            n = max(1, math.ceil(max(math.dist(a, b), math.dist(a, c), math.dist(b, c)) / pas))
            for i in range(n + 1):
                for j in range(n + 1 - i):
                    x, z, y = (a[k] + i / n * (b[k] - a[k]) + j / n * (c[k] - a[k]) for k in range(3))
                    if abs(x) < 0.4 and abs(y) < 0.4:
                        res.setdefault((clip, f, round(x * 250), round(y * 250), round(z * 250)), (x, -y, z, t))
    return res


# ====================================================================== chaise

def triangles_paves(m, ps):
    r = math.radians(m["rotation_deg"])
    c, s, (px, py), res = math.cos(r), math.sin(r), m["position"], []
    for p in ps:
        (x0, y0, z0), (x1, y1, z1) = p["boite"]
        v = [(px + c * x - s * y, z, -(py + s * x + c * y)) for x, y, z in
             ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
        for i, j, k, n in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5)):
            res += [(v[i], v[j], v[k]), (v[i], v[k], v[n])]
    return res


def visibles(silhouettes, chaise, reste):
    """Au pire des images : part visible de la tête, du buste et des deux ensemble."""
    res = {"tete": 1.0, "buste": 1.0, "ensemble": 1.0}
    for s in silhouettes:
        n = {"tete": [0, 0], "buste": [0, 0]}
        for q, (z, f) in s.items():
            if f in n:
                n[f][1] += 1
                n[f][0] += max(chaise.get(q, -math.inf), reste.get(q, -math.inf)) <= z
        n["ensemble"] = [sum(v) for v in zip(*n.values())]
        res = {k: min(res[k], n[k][0] / n[k][1]) for k in res}
    return res


def traversees(md, ps, points):
    """{(pavé, famille): (profondeur, clip, t)} du personnage dans les pavés de la chaise."""
    d, res = (md["dossier_ep"] + md["coussin_dossier_ep"]) / 2, {}
    for p in ps:
        (x0, y0, z0), (x1, y1, z1) = p["boite"]
        y0, y1 = y0 + d, y1 + d                      # repère du siège -> origine au point d'assise
        for clip, f, x, y, z, t in points:
            if x0 < x < x1 and y0 < y < y1 and z0 < z < z1:
                e = min(x - x0, x1 - x, y - y0, y1 - y, z - z0, z1 - z)
                if e > res.get((p["cle"], f), (0.0,))[0]:
                    res[(p["cle"], f)] = (e, clip, t)
    return res


def passage(m):
    """Plus petite distance du siège, même de biais, aux branches du bureau et au caisson (obstacles au nord et à l'ouest)."""
    r, (l, p, _) = math.radians(m["rotation_deg"]), m["dimensions"]
    coins = [(m["position"][0] + math.cos(r) * x - math.sin(r) * y, m["position"][1] + math.sin(r) * x + math.cos(r) * y)
             for x in (-l / 2, l / 2) for y in (-p / 2, p / 2)]
    obs = [e for n, e in meubles.obstacles(PIECE).items() if n != m["nom"]]
    cotes = [(coins[a], coins[b]) for a, b in ((0, 1), (1, 3), (3, 2), (2, 0))]
    return min(meubles._distance_segment_rect(a, b, e) for a, b in cotes for e in obs)


# ====================================================================== contrôles

def controler_assis(pool, reste, chaise_glb):
    recul, lim, ok = sieges.recul(), maison.donnees()["personnage"]["animations"]["controles"], True
    clips, n = RACINE["animations"], CFG["images"]
    instants = [k * clips[CFG["clip"]]["duree_s"] / n for k in range(n)]
    vs = [(v, *sieges.variante(PIECE, v)) for v in sieges.variantes(PIECE)]
    args = []
    for _, m, md, _ in vs:
        f, pt = sieges.assise(m, md)
        args += [(CFG["clip"], t, pt[0] + recul * f[0], pt[1] + recul * f[1], m["rotation_deg"]) for t in instants]
    sil = pool.map_async(silhouette, args, chunksize=1)
    pts = {}
    for o in pool.imap_unordered(points_assis, [(c, min(k * CFG["pas_temps_s"], clips[c]["duree_s"] - 1e-3), recul) for c in CFG["clips"]
                                                for k in range(round(clips[c]["duree_s"] / CFG["pas_temps_s"]) + 1)]):
        for k, v in o.items():
            if k not in pts or v < pts[k]:           # ordre des processus sans effet
                pts[k] = v
    pts = [(k[0], k[1], *v) for k, v in sorted(pts.items())]
    sil, mesures = sil.get(), {}
    print(f"ASSISE personnage : {len(pts)} points sur {', '.join(CFG['clips'])} (une pose toutes les {CFG['pas_temps_s']:g} s), racine à "
          f"{recul:.3f} m du point d'assise ; visibilité au pire de {n} images de `{CFG['clip']}`, pixels de {CFG['pas_m'] * 1000:g} mm")
    for i, (v, m, md, ps) in enumerate(vs):
        images = sil[i * n:(i + 1) * n]
        vu = visibles(images, VUE.profondeurs(triangles_paves(m, ps)), reste)
        tr, d = traversees(md, ps, pts), passage(m)
        dedans = {k: x for k, x in tr.items() if k[0] != "assise"}
        ecrase = max((x[0] for k, x in tr.items() if k[0] == "assise"), default=0.0)
        pire = max(dedans.items(), key=lambda x: x[1][0], default=(("aucun pavé", ""), (0.0, "", 0.0)))
        mesures[v["cle"]] = {"tete_pct": 100 * vu["tete"], "buste_pct": 100 * vu["buste"], "ensemble_pct": 100 * vu["ensemble"],
                             "traverse_mm": 1000 * pire[1][0], "ecrasement_mm": 1000 * ecrase, "passage_m": d}
        bon = min(vu["tete"], vu["buste"]) >= CFG["min_visible"] and pire[1][0] <= lim["meubles"] and 0 < ecrase <= lim["ecrasement_assise"] \
            and d >= maison.style_meubles()["passage_min"] - 1e-6
        print(f"ASSISE variante {v['cle']} (pavés) : tête {100 * vu['tete']:.1f} %, buste {100 * vu['buste']:.1f} %, ensemble {100 * vu['ensemble']:.1f} % visibles · "
              f"pénétration {1000 * pire[1][0]:.1f} mm ({' / '.join(pire[0])}{', ' + pire[1][1] if pire[1][1] else ''}) · assise écrasée de {1000 * ecrase:.1f} mm · "
              f"passage {d:.3f} m -> {'OK' if bon else 'REFUSÉE'}{' · RETENUE' if v.get('retenue') else ''}")
        for k, x in sorted(dedans.items(), key=lambda x: -x[1][0])[:6]:
            print(f"ASSISE   {v['cle']} : {k[1]} dans {k[0]} de {1000 * x[0]:.1f} mm ({x[1]} à {x[2]:.1f} s)")
        if v.get("retenue"):
            if v.get("meuble") or v.get("modele"):
                raise SystemExit("ERREUR la variante retenue ne doit rien remplacer")
            vg = visibles(images, chaise_glb, reste)
            bon &= min(vg["tete"], vg["buste"]) >= CFG["min_visible"]
            mesures["glb"] = {k + "_pct": 100 * x for k, x in vg.items()}
            print(f"ASSISE chaise du GLB (maillage exporté) : tête {100 * vg['tete']:.1f} %, buste {100 * vg['buste']:.1f} %, ensemble {100 * vg['ensemble']:.1f} % "
                  f"visibles (au moins {100 * CFG['min_visible']:g} %) -> {'OK' if bon else 'ERREUR'}")
            ok &= bon
    return mesures, ok


def chemin(wps, a, b):
    """Suite de points la plus courte (en nombre de pas) de a à b."""
    files = [[a]]
    for c in files:
        if c[-1] == b:
            return c
        files += [c + [v] for v in wps[c[-1]]["voisins"] if v not in c]
    raise SystemExit(f"ERREUR aucun trajet de {a} à {b}")


def controler_debout(pool, prof, extras):
    """Points de même nom qu'une zone de clic : regard, masquage de chaque zone, trajets."""
    ok, res, clip, n = True, {}, CFG["clip_debout"], CFG["images"]
    wps = {w["nom"]: w for w in maison.points_de_passage(PIECE)}
    zones = {e["cible"]: i for i, e in extras.items() if e.get("cliquable")}
    obs, r_min = meubles.obstacles(PIECE), maison.style_meubles()["rayon_personnage"]
    lim = maison._brute(PIECE)["masquage_zones"]["max_avec_personnage"]
    for nom in sorted(set(zones) & set(wps)):
        w = wps[nom]
        x, y, _ = w["position"]
        r = math.radians(w["rotation_deg"])
        pts = [p for t in G.triangles(zones[nom]) for p in t]
        cx, cz = ((min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in (0, 2))
        ecart = abs((math.degrees(r - math.atan2(cx - x, -(-cz - y))) + 180) % 360 - 180)
        duree = RACINE["animations"][clip]["duree_s"]
        corps = {}
        for s in pool.map(silhouette, [(clip, k * duree / n, x, y, w["rotation_deg"]) for k in range(n)]):
            for q, (z, _) in s.items():
                corps[q] = max(z, corps.get(q, -math.inf))
        parts = {}
        for cible in sorted(zones):
            siens = {}
            for i, pr in prof.items():
                if extras[i].get("zone_clic") == cible:
                    for q, z in pr.items():
                        siens[q] = max(z, siens.get(q, -math.inf))
            parts[cible] = sum(1 for q, z in siens.items() if corps.get(q, -math.inf) > z) / len(siens)
        bon = max(parts.values()) <= lim and ecart <= CFG["ecart_regard_deg"]
        ok &= bon
        res[nom] = {"caches_pct": {k: 100 * v for k, v in parts.items()}, "ecart_regard_deg": ecart}
        print(f"MASQUAGE debout à {nom} ({x:+.3f} ; {y:+.3f}) : regard à {ecart:.1f}° du milieu de la zone · zones cachées par le personnage "
              + " · ".join(f"{k} {100 * v:.2f} %" for k, v in parts.items()) + f" (au plus {100 * lim:g} %) -> {'OK' if bon else 'ERREUR'}")
        for a in sorted(set(wps) - {nom}):
            c = chemin(wps, a, nom)
            seg = [(wps[p]["position"], wps[q]["position"]) for p, q in zip(c, c[1:])]
            d, qui = min((meubles._distance_segment_rect(p, q, e), k) for p, q in seg for k, e in obs.items())
            bon = d >= r_min - 1e-6
            ok &= bon
            print(f"PORTEE trajet {' → '.join(c)} : {sum(math.dist(p, q) for p, q in seg):.2f} m, au plus près à {d:.3f} m de {qui} "
                  f"(au moins {r_min:g} m) -> {'OK' if bon else 'ERREUR'}")
    if len(res) < 2:
        raise SystemExit("ERREUR points debout diplomes et competences attendus")
    return res, ok


def _profondeurs(i):
    return i, VUE.profondeurs(G.triangles(i))


def main():
    extras = {i: x.get("extras") or {} for i, x in enumerate(G.noeuds)}
    ids = [i for i, x in enumerate(G.noeuds) if "mesh" in x and not extras[i].get("cliquable") and not extras[i].get("vitre")]
    with multiprocessing.get_context("fork").Pool(min(8, os.cpu_count() or 1)) as pool:
        prof = dict(pool.imap_unordered(_profondeurs, ids))
        reste = {}
        for i in ids:
            if G.noeuds[i]["name"] != CHAISE:
                for q, z in prof[i].items():
                    if z > reste.get(q, -math.inf):
                        reste[q] = z
        mesures, ok = controler_assis(pool, reste, prof[G.index[CHAISE]])
        debout, bon = controler_debout(pool, prof, extras)
    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump({"variantes": mesures, "debout": debout}, f, ensure_ascii=False, indent=1, sort_keys=True)
    if not (ok and bon):
        raise SystemExit("ERREUR personnage dans le bureau")


if __name__ == "__main__":
    main()
