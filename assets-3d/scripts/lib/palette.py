"""Palette PROVISOIRE de Kevin's Room (C04). Valeurs hex sRGB, converties en linéaire pour Blender."""

BOIS_BLANC = "#F3EEE4"
BOIS_BLANC_OMBRE = "#D9D0C1"
TOIT_VIOLET = "#6E4A9E"
TOIT_VIOLET_SOMBRE = "#4B3170"
SOL_SABLE = "#EED9A6"
ENCRE = "#141414"


def _srgb_vers_lineaire(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_vers_srgb(hex_couleur):
    h = hex_couleur.lstrip("#")
    if len(h) != 6:
        raise ValueError(f"Couleur hex invalide : {hex_couleur!r}")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def hex_vers_lineaire(hex_couleur, alpha=1.0):
    """'#RRGGBB' (sRGB) -> (r, g, b, a) linéaire pour Blender (repris de school_gestion)."""
    r, g, b = hex_vers_srgb(hex_couleur)
    return (_srgb_vers_lineaire(r), _srgb_vers_lineaire(g), _srgb_vers_lineaire(b), alpha)
