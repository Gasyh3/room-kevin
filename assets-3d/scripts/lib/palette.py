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

# A00 (ajouts) : décor réaliste. Les teintes du mur et du toit sont des MOYENNES visées pour les textures cuites
# (calage par materiaux.teinter, méthode de C09), pas des aplats.
MUR_BLANC_CASSE = "#E3DED6"     # briques peintes teintées (Kévin valide à l'œil)
INTERIEUR_GRIS = "#C8C8C8"      # faces intérieures des murs de la maquette (gris clair neutre)
SABLE_COMPARAISON = "#E8D5A8"   # sable de comparaison (aperçu maison.png), pas une couleur du décor final
SILHOUETTE = "#3A3F4B"          # silhouette d'échelle de 1,75 m (aperçus seulement)
