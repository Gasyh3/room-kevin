# Source — `eau_ocean`

| Champ | Valeur |
|---|---|
| Fichier rangé | `eau_ocean_2k.blend` |
| Nom d'origine | `ocean-water-with-waves-and-foam_2K_8d7e6014-4973-4a87-9b10-58433fd1c549.blend` |
| Emplacement d'origine | `assets-3d/new-resources/ocean/ocean-water-with-waves-and-foam_2K_8d7e6014-4973-4a87-9b10-58433fd1c549.blend` |
| Taille | 8 319 954 o |
| SHA-256 (identique avant et après le déplacement) | `f8f253d4d6300b53a330c8e92cb5edb12547bc4814d95ecd52d9d2e40f07779e` |
| Matériau (nom dans le fichier) | Ocean water with waves and foam |
| Enregistré avec | Blender 3.4 |
| Source | BlendKit probable (propriété `blenderkit`) |
| Adresse | non relevé |
| Auteur | non relevé (l'`asset_data` du fichier décrit un autre asset, « Stone ») |
| Licence | **Royalty Free** (confirmé par Kévin le 2026-12-13) |
| asset_base_id (référence) | d144e644-3e5d-48c0-a336-0da27d14c9df (propriété `blenderkit`) |
| id de version | b1457d44-f7e5-4c04-a1c8-edad1af9c7df |
| Date d'ajout | 2026-12-13 (déposé par Kévin, rangé en C08) |

## Description

« Realistic ocean water with waves and foam, PBR material uses subsurface scattering and a displacement channel ». Échelle déclarée : 1 m par répétition.

## Renommage

- `ocean-water-with-waves-and-foam_2K_8d7e6014-4973-4a87-9b10-58433fd1c549.blend` → `eau_ocean_2k.blend` (déplacé par `mv`, contenu inchangé).

## Images

Toutes les images sont **empaquetées** dans le `.blend` (chemins internes `//textures_2k\…`, absents du disque, ce qui est normal). Elles n'ont donc pas été renommées ni extraites : le `.blend` d'origine n'est pas modifié. Nom à utiliser si C09 les extrait (convention `<nom_court>_<résolution>_<carte>`) :

| Nom dans le .blend | Caractéristiques | Carte | Nom prévu à l'extraction |
|---|---|---|---|
| `ocean diffuse.jpg` | 2100², JPEG, sRGB | basecolor | `eau_ocean_2k_basecolor.jpg` |
| `normal map.jpg` | 2100², JPEG, Non-Color, normale OpenGL probable (corrélation faible) | normal_gl | `eau_ocean_2k_normal_gl.jpg` |
| `ocean rough.jpg` | 2100², JPEG, Non-Color | roughness | `eau_ocean_2k_roughness.jpg` |
| `ocean bump.jpg` | 2100², JPEG, Non-Color (bump) | height | `eau_ocean_2k_height.jpg` |
| `ocean height.jpg` | 2100², JPEG, Non-Color (déplacement) | height (2e) | `eau_ocean_2k_height_vagues.jpg` |
| `ocean height big.jpg` | 2100², JPEG, Non-Color (déplacement grandes vagues) | height (3e) | `eau_ocean_2k_height_houle.jpg` |
| `ocean specular.jpg` | 2100², JPEG, Non-Color | specular (hors liste) | `eau_ocean_2k_specular.jpg` |

## Remarques

- **Incohérence** : la propriété `asset_data` décrit un autre asset (« Stone », James Middleton, asset_base_id adb0e07d-df6b-44e6-9a71-3a2aba4515dc, Royalty Free) : ce n'est PAS la licence de l'océan.
- Résolution 2100 px (non puissance de deux) : à redimensionner en 1024 ou 2048 avant KTX2.
