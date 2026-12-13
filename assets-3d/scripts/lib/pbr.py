"""Traitements d'images PBR en numpy (C09) : conversions de couleur, réduction, teinte, contrôles.

Utilisé par scripts/c09_test.py (fabrication des textures) et scripts/c09_verifier.py (contrôle des GLB).
Ne dépend que de numpy et de bpy (lecture / écriture des pixels d'une image Blender).

Conventions :
  - tableaux (h, w, c) en float64, ligne 0 = BAS de l'image (ordre de Blender, v croissant vers le haut) ;
  - une image « couleur » Blender en octets (sRGB) expose des pixels ENCODÉS sRGB : on décode avant tout calcul
    de moyenne ou de réduction (moyenne en lumière linéaire, comme le fait le GPU avec une texture sRGB) ;
  - normales : OpenGL (vert = +V, vers le haut de l'image), attendu par glTF.
"""

import numpy as np

# ------------------------------------------------------------------ pixels <-> numpy


def lire_pixels(img):
    """Pixels d'une image Blender en tableau (h, w, 4), float64, ligne 0 en bas."""
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(h, w, 4).astype(np.float64)


def ecrire_pixels(img, px):
    """Écrit un tableau (h, w, 3 ou 4) dans une image Blender de même taille (alpha = 1 si absent)."""
    h, w = px.shape[:2]
    if tuple(img.size) != (w, h):
        raise ValueError(f"taille {tuple(img.size)} ≠ {(w, h)}")
    out = np.ones((h, w, 4), dtype=np.float32)
    out[:, :, :px.shape[2]] = np.clip(px[:, :, :4], 0.0, 1.0)
    img.pixels.foreach_set(out.ravel())
    img.update()


# ------------------------------------------------------------------ couleurs

def srgb_vers_lineaire(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lineaire_vers_srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def hex_vers_srgb(hex_couleur):
    h = hex_couleur.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def srgb_vers_hex(c):
    c = np.clip(np.round(np.asarray(c) * 255), 0, 255).astype(int)
    return "#" + "".join(f"{v:02X}" for v in c)


# OKLab (Björn Ottosson, 2020) : espace perceptif où la clarté L et la chrominance (a, b) sont séparées.
_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                [0.2119034982, 0.6806995451, 0.1073969566],
                [0.0883024619, 0.2817188376, 0.6299787005]])
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660]])
_M1_INV = np.linalg.inv(_M1)
_M2_INV = np.linalg.inv(_M2)


def lineaire_vers_oklab(rgb):
    lms = np.asarray(rgb) @ _M1.T
    return np.cbrt(lms) @ _M2.T


def oklab_vers_lineaire(lab):
    lms = (np.asarray(lab) @ _M2_INV.T) ** 3
    return lms @ _M1_INV.T


def luminance(rgb_lineaire):
    return np.asarray(rgb_lineaire) @ np.array([0.2126, 0.7152, 0.0722])


def moyenne_couleur(srgb):
    """Couleur moyenne d'une image sRGB (h, w, 3) : moyenne en lumière linéaire (ce que donne le dernier niveau
    de mipmap d'une texture sRGB) et, pour information, moyenne directe des valeurs encodées."""
    lin = srgb_vers_lineaire(srgb[:, :, :3]).reshape(-1, 3).mean(0)
    return srgb_vers_hex(lineaire_vers_srgb(lin)), srgb_vers_hex(srgb[:, :, :3].reshape(-1, 3).mean(0))


# ------------------------------------------------------------------ réduction 2× (textures répétables)

def reduire_2x(px, mode):
    """Réduction par moyenne 2 × 2 (exacte et sans couture : chaque pixel d'arrivée couvre 4 pixels de départ,
    la répétition est conservée). mode : 'srgb' (moyenne en linéaire), 'lineaire', 'normale' (renormalisée)."""
    h, w, c = px.shape
    if h % 2 or w % 2:
        raise ValueError("taille impaire")
    if mode == "srgb":
        lin = srgb_vers_lineaire(px[:, :, :3]).reshape(h // 2, 2, w // 2, 2, 3).mean((1, 3))
        return lineaire_vers_srgb(lin)
    if mode == "lineaire":
        return px[:, :, :3].reshape(h // 2, 2, w // 2, 2, 3).mean((1, 3))
    if mode == "normale":
        n = (px[:, :, :3] * 2.0 - 1.0).reshape(h // 2, 2, w // 2, 2, 3).mean((1, 3))
        n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
        return n * 0.5 + 0.5
    raise ValueError(mode)


# ------------------------------------------------------------------ teinte (toit violet)

def _teinter(lab, ref, cible):
    """Clarté multipliée (contrastes relatifs conservés), chrominance moyenne remplacée et écarts de chrominance
    tournés de l'écart de teinte puis mis à l'échelle de la chroma (une tuile « plus jaune » devient « plus
    bleue », une tuile plus saturée reste plus saturée)."""
    L, ab = lab[:, 0], lab[:, 1:]
    L_ref, ab_ref = ref[0], ref[1:]
    L_c, ab_c = cible[0], cible[1:]
    angle = np.arctan2(ab_c[1], ab_c[0]) - np.arctan2(ab_ref[1], ab_ref[0])
    rot = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    echelle = np.linalg.norm(ab_c) / max(np.linalg.norm(ab_ref), 1e-6)
    ab_n = ab_c + ((ab - ab_ref) @ rot.T) * echelle
    return np.column_stack([L * (L_c / L_ref), ab_n])


def teinter_vers(srgb, cible_hex, iterations=8):
    """Teinte une image de couleur (sRGB encodé, (h, w, 3)) pour que sa couleur moyenne (en linéaire) soit
    `cible_hex`, en gardant les variations d'une tuile à l'autre et le contraste des joints.

    La teinte est réglée par points fixes : la moyenne du résultat (après écrêtage au gamut sRGB) est comparée à
    la cible dans OKLab et la consigne corrigée de l'écart, jusqu'à convergence.
    Renvoie (image sRGB, informations)."""
    h, w, _ = srgb.shape
    lin = srgb_vers_lineaire(srgb[:, :, :3]).reshape(-1, 3)
    lab = lineaire_vers_oklab(lin)
    ref = lab.mean(0)
    cible = lineaire_vers_oklab(srgb_vers_lineaire(hex_vers_srgb(cible_hex)))
    consigne = cible.copy()
    for _ in range(iterations):
        out_lin = np.clip(oklab_vers_lineaire(_teinter(lab, ref, consigne)), 0.0, 1.0)
        moy = lineaire_vers_oklab(out_lin.mean(0))
        consigne = consigne + (cible - moy)
    out_lin_brut = oklab_vers_lineaire(_teinter(lab, ref, consigne))
    ecretes = float(((out_lin_brut < 0) | (out_lin_brut > 1)).any(axis=1).mean())
    out_lin = np.clip(out_lin_brut, 0.0, 1.0)
    out = lineaire_vers_srgb(out_lin).reshape(h, w, 3)
    lab_out = lineaire_vers_oklab(out_lin)
    infos = {
        "ecart_oklab": float(np.linalg.norm(lineaire_vers_oklab(out_lin.mean(0)) - cible)),
        "pixels_ecretes": ecretes,
        # Conservation du détail : corrélation des clartés et rapport des écarts-types (contraste relatif)
        "correlation_clarte": float(np.corrcoef(lab[:, 0], lab_out[:, 0])[0, 1]),
        "contraste_relatif_avant": float(lab[:, 0].std() / lab[:, 0].mean()),
        "contraste_relatif_apres": float(lab_out[:, 0].std() / lab_out[:, 0].mean()),
        "ecart_chroma_avant": float(np.linalg.norm(lab[:, 1:] - lab[:, 1:].mean(0), axis=1).mean()),
        "ecart_chroma_apres": float(np.linalg.norm(lab_out[:, 1:] - lab_out[:, 1:].mean(0), axis=1).mean()),
    }
    return out, infos


def contraste_joints(srgb, hauteur, part=0.10):
    """Rapport de luminance joints / tuiles : joints = les `part` pixels les plus bas de la carte de hauteur,
    tuiles = les `part` plus hauts. Comparé avant / après la teinte, il dit si les joints restent marqués."""
    y = luminance(srgb_vers_lineaire(srgb[:, :, :3])).ravel()
    hh = hauteur[:, :, 0].ravel()
    bas, haut = np.quantile(hh, part), np.quantile(hh, 1 - part)
    return float(y[hh <= bas].mean() / y[hh >= haut].mean())


# ------------------------------------------------------------------ contrôles

def indice_raccord(px, centile=99):
    """Raccord d'une texture répétable, par axe : écart moyen entre la dernière et la première colonne (la couture),
    divisé par le `centile`-ième centile des écarts entre colonnes voisines à l'intérieur (idem en lignes).

    ≤ 1 : la couture n'est pas plus marquée que les joints intérieurs ; ≫ 1 : couture.
    (L'indice de C08, rapporté à l'écart MOYEN, se trompe quand un joint tombe sur le bord : la couture passe
    alors dans un joint, naturellement plus contrasté que la moyenne. Constaté en C08 sur le toit, en C09 sur le mur.)"""
    p = px[:, :, :3]
    cols = np.abs(np.diff(p, axis=1)).mean(axis=(0, 2))
    lignes = np.abs(np.diff(p, axis=0)).mean(axis=(1, 2))
    couture_x = np.abs(p[:, 0] - p[:, -1]).mean()
    couture_y = np.abs(p[0, :] - p[-1, :]).mean()
    return (float(couture_x / max(np.percentile(cols, centile), 1e-9)),
            float(couture_y / max(np.percentile(lignes, centile), 1e-9)))


def ecart_couture(px):
    """Écart moyen à la couture (dernière / première colonne, dernière / première ligne), en niveaux sur 255."""
    p = px[:, :, :3] if px.ndim == 3 else px[:, :, None]
    return (float(np.abs(p[:, 0] - p[:, -1]).mean() * 255), float(np.abs(p[0, :] - p[-1, :]).mean() * 255))


def convention_normale(normale, hauteur):
    """Corrélations entre la normale et la pente de la carte de hauteur (méthode de C08).
    Pour une surface de hauteur h(u, v), la normale vaut (−∂h/∂u, −∂h/∂v, 1) : en OpenGL, R suit −∂h/∂u et G suit
    −∂h/∂v (v vers le haut = vers la ligne suivante dans l'ordre de Blender) ; en DirectX, G suit +∂h/∂v.
    Renvoie (corr R, corr G, 'OpenGL' | 'DirectX' | 'indéterminé'). Différences centrées, avec répétition."""
    hh = hauteur[:, :, 0]
    dhdu = (np.roll(hh, -1, axis=1) - np.roll(hh, 1, axis=1)) / 2
    dhdv = (np.roll(hh, -1, axis=0) - np.roll(hh, 1, axis=0)) / 2
    r = normale[:, :, 0] - 0.5
    g = normale[:, :, 1] - 0.5
    cr = float(np.corrcoef(r.ravel(), -dhdu.ravel())[0, 1])
    cg = float(np.corrcoef(g.ravel(), -dhdv.ravel())[0, 1])
    if cr > 0.3 and cg > 0.3:
        conv = "OpenGL"
    elif cr > 0.3 and cg < -0.3:
        conv = "DirectX"
    else:
        conv = "indéterminé"
    return cr, cg, conv
