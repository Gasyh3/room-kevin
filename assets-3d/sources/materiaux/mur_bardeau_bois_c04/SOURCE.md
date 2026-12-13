# Source — `mur_bardeau_bois_c04`

> **Statut : retiré le 2026-12-13, plus utilisé** (décision de Kévin, C09 ; le mur du projet est `mur_briques_peintes`).
> Fichier conservé : encore lu par `scripts/c04_test.py`, seulement pour reproduire C04.

| Champ | Valeur |
|---|---|
| Fichier rangé | `mur_bardeau_bois_c04_1k.blend` |
| Nom d'origine | `stylized-wooden-shingles_1K_393a0466-….blend` (nom complet non conservé en C04) |
| Emplacements successifs | dépôt de Kévin → `assets-3d/sources/mur_bois_blanc.blend` (C04) → ici (C08) |
| Taille | 789 013 o |
| SHA-256 (identique à C04 et après le déplacement) | `e88d13e7bc7061f86bab63b51a544b96099bd31b3626a2f8306f3e1e26add6bb` |
| Matériau (nom dans le fichier) | Stylized Wooden Shingles |
| Enregistré avec | Blender 3.6 |
| Source | BlendKit (propriétés `blenderkit` et `asset_data` du matériau) |
| Adresse | API : `https://www.blenderkit.com/api/v1/assets/02ec431c-9d13-4cfc-a776-a581edb03884/` (lue dans le fichier) |
| Auteur | **écart** : « CAN OF TEXTURES » selon Kévin (nom « White wood ») ; **Mateo Morris** dans le fichier (`asset_data.author`) |
| Licence | **Royalty Free** (confirmée par Kévin le 2026-12-13 et lue dans le fichier) |
| asset_base_id (référence) | `a73887fc-08e6-4918-8870-3d5b23d41b9c` |
| id de version | `02ec431c-9d13-4cfc-a776-a581edb03884` (versionNumber 1) |
| Date d'ajout | 2026-12-13 (C04) ; rangé ici en C08 |

## Renommage

- `stylized-wooden-shingles_1K_393a0466-….blend` → `mur_bois_blanc.blend` (C04) → `mur_bardeau_bois_c04_1k.blend` (C08, `mv`, contenu inchangé).
- C'est un **bardeau** gris clair, pas des planches ; le « bois blanc » venait d'une recoloration par script en C04.

## Images

Empaquetées dans le `.blend` (chemins internes `//textures_1k\…`, absents du disque : normal). Non extraites ni renommées.

| Nom dans le .blend | Caractéristiques | Carte | Nom prévu à l'extraction |
|---|---|---|---|
| `White_New_Graph_Base_Color.jpg` | 1024², JPEG, sRGB | basecolor | `mur_bardeau_bois_c04_1k_basecolor.jpg` |
| `White_New_Graph_Normal.jpg` | 1024², JPEG, Non-Color, **normale DirectX** (inversée dans le shader) | normal_dx | `mur_bardeau_bois_c04_1k_normal_dx.jpg` |
| `White_New_Graph_Roughness.jpg` | 1024², JPEG, Non-Color | roughness | `mur_bardeau_bois_c04_1k_roughness.jpg` |
| `White_New_Graph_Height.jpg` | 1024², JPEG, Non-Color | height | `mur_bardeau_bois_c04_1k_height.jpg` |
| `White_New_Graph_Metallic.jpg` | 1024², JPEG, Non-Color (noir uni) | metallic | `mur_bardeau_bois_c04_1k_metallic.jpg` |

## Remarques

- Style stylisé (« handpainted, cartoon ») : contraire à la décision d'un décor réaliste.
- Raccord horizontal de la couleur à surveiller (indicateur 2,2 ; propre ≈ 1).
