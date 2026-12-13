# Source — `ecorce_arbre`

| Champ | Valeur |
|---|---|
| Fichier rangé | `ecorce_arbre_2k.blend` |
| Nom d'origine | `realistic-tree-bark_2K_b92d1939-488c-425d-ba48-3ea087fc794e.blend` |
| Emplacement d'origine | `assets-3d/new-resources/tree/realistic-tree-bark_2K_b92d1939-488c-425d-ba48-3ea087fc794e.blend` |
| Taille | 11 244 017 o |
| SHA-256 (identique avant et après le déplacement) | `b21d61092c60dab1f3fe0bd2cc593458e5f8250bdd51d5956ad6d666e56e9fc8` |
| Matériau (nom dans le fichier) | Realistic tree bark |
| Enregistré avec | Blender 5.1 |
| Source | BlendKit (propriété `asset_data` du matériau) |
| Adresse | https://www.blenderkit.com/api/v1/assets/3cdc6078-9a71-4a92-8715-82b869966ef1/ (adresse d'API lue dans le fichier, par id de version) |
| Auteur | Steffen (`asset_data.author.fullName`, id auteur 40946) |
| Licence | **Royalty Free** (confirmé par Kévin le 2026-12-13) ; également lue dans le fichier (`royalty_free`, `asset_data.license` et étiquettes) |
| asset_base_id (référence) | f642ebff-1eda-4c28-8a69-6b811e39fc5c |
| id de version | 3cdc6078-9a71-4a92-8715-82b869966ef1 (versionNumber 1) |
| Date d'ajout | 2026-12-13 (déposé par Kévin, rangé en C08) |

## Description

« Realistic brown tree bark, PBR material with a displacement channel ». Créé le 2026-08-17.

## Renommage

- `realistic-tree-bark_2K_b92d1939-488c-425d-ba48-3ea087fc794e.blend` → `ecorce_arbre_2k.blend` (déplacé par `mv`, contenu inchangé).

## Images

Toutes les images sont **empaquetées** dans le `.blend` (chemins internes `//textures_2k\…`, absents du disque, ce qui est normal). Elles n'ont donc pas été renommées ni extraites : le `.blend` d'origine n'est pas modifié. Nom à utiliser si C09 les extrait (convention `<nom_court>_<résolution>_<carte>`) :

| Nom dans le .blend | Caractéristiques | Carte | Nom prévu à l'extraction |
|---|---|---|---|
| `bark diff.jpg` | 2048², JPEG, sRGB | basecolor | `ecorce_arbre_2k_basecolor.jpg` |
| `normal.jpg (bloc `normal.jpg.016`)` | 2048², JPEG, Non-Color, normale OpenGL (vérifiée) | normal_gl | `ecorce_arbre_2k_normal_gl.jpg` |
| `bark rough.jpg` | 2048², JPEG, Non-Color (passe par une rampe de couleur) | roughness | `ecorce_arbre_2k_roughness.jpg` |
| `bark bump.jpg` | 2048², JPEG, Non-Color (bump et déplacement) | height | `ecorce_arbre_2k_height.jpg` |
| `bark spec.jpg` | 2048², JPEG, Non-Color (Specular IOR Level) | specular (hors liste ; inutile pour le projet) | `ecorce_arbre_2k_specular.jpg` |

## Remarques

- **Incohérence** : la propriété `blenderkit` décrit un autre asset (« Wood », asset_base_id b76294bf-f7bd-4c45-bd15-f1978394bae6, id 5389030c-…, textures 3600 px) : reste d'un autre téléversement de l'auteur. La référence retenue est `asset_data` (nom, auteur et licence cohérents avec le fichier).
