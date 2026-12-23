# Source — `toit_tuiles_terre_cuite`

| Champ | Valeur |
|---|---|
| Fichier rangé | `toit_tuiles_terre_cuite_2k.blend` |
| Nom d'origine | `roof_2K_a32705c2-bb3a-4e2f-a21a-f9cf12759ecd.blend` |
| Emplacement d'origine | `assets-3d/new-resources/roof/roof_2K_a32705c2-bb3a-4e2f-a21a-f9cf12759ecd.blend` |
| Taille | 2 144 324 o |
| SHA-256 (identique avant et après le déplacement) | `359ddb05fc260a17c027bd3bef0df1d312435fbe9cb48bbaa463b8602e9854a4` |
| Matériau (nom dans le fichier) | Roof |
| Enregistré avec | Blender 5.2 |
| Source | BlendKit (propriété `asset_data` du matériau) |
| Adresse | https://www.blenderkit.com/api/v1/assets/f477a2a4-b2bb-4104-a091-ed0a2057edf1/ (adresse d'API lue dans le fichier, par id de version) |
| Auteur | Nikhil G krishnan (`asset_data.author.fullName`, id auteur 689644) |
| Licence | **Royalty Free** (confirmé par Kévin le 2026-12-13) ; également lue dans le fichier (`royalty_free`, `asset_data.license` et étiquettes de l'asset) |
| asset_base_id (référence) | 62f4670d-1866-4437-96a6-d19ec1121ed0 |
| id de version | f477a2a4-b2bb-4104-a091-ed0a2057edf1 (versionNumber 1) |
| Date d'ajout | 2026-12-13 (déposé par Kévin, rangé en C08) |

## Description

« Realistic roof tile PBR material with detailed tile patterns, natural surface variation, subtle roughness, and weathered imperfections. » Créé le 2026-10-04 sur BlendKit.

## Renommage

- `roof_2K_a32705c2-bb3a-4e2f-a21a-f9cf12759ecd.blend` → `toit_tuiles_terre_cuite_2k.blend` (déplacé par `mv`, contenu inchangé).

## Images

Toutes les images sont **empaquetées** dans le `.blend` (chemins internes `//textures_2k\…`, absents du disque, ce qui est normal). Elles n'ont donc pas été renommées ni extraites : le `.blend` d'origine n'est pas modifié. Nom à utiliser si C09 les extrait (convention `<nom_court>_<résolution>_<carte>`) :

| Nom dans le .blend | Caractéristiques | Carte | Nom prévu à l'extraction |
|---|---|---|---|
| `roof_BaseColor.jpg` | 2048², JPEG, sRGB | basecolor | `toit_tuiles_terre_cuite_2k_basecolor.jpg` |
| `roof_Normal.jpg` | 2048², JPEG, Non-Color, normale OpenGL (vérifiée) | normal_gl | `toit_tuiles_terre_cuite_2k_normal_gl.jpg` |
| `roof_Roughness.jpg` | 2048², JPEG, Non-Color | roughness | `toit_tuiles_terre_cuite_2k_roughness.jpg` |
| `roof_Displacement.jpg` | 2048², JPEG, Non-Color | height | `toit_tuiles_terre_cuite_2k_height.jpg` |

## Remarques

- Pas de propriété `blenderkit` (seulement `asset_data`).
- Le suffixe du nom de fichier (`a32705c2-…`) n'est ni l'asset_base_id ni l'id de version (même cas qu'en C04).
