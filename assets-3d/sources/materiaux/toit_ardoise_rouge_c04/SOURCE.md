# Source — `toit_ardoise_rouge_c04`

> **Statut : remplacé par `toit_tuiles_terre_cuite`** (décision de Kévin, 2026-12-13, C09).
> Fichier conservé : encore lu par `scripts/c04_test.py`, seulement pour reproduire C04.

| Champ | Valeur |
|---|---|
| Fichier rangé | `toit_ardoise_rouge_c04_2k.blend` |
| Nom d'origine | `red-stylized-slate-roof_2K_d9f3724e-….blend` (nom complet non conservé en C04) |
| Emplacements successifs | dépôt de Kévin → `assets-3d/sources/toit_violet.blend` (C04) → ici (C08) |
| Taille | 20 164 186 o |
| SHA-256 (identique à C04 et après le déplacement) | `07309af0dde876f98530d16c2cfc6302ca1b53b39db472a307bcec645c9a7f6e` |
| Matériau (nom dans le fichier) | Red stylized slate roof (description : « Stylized slate roof cartoon style ») |
| Enregistré avec | Blender 3.4 |
| Source | BlendKit (propriété `blenderkit` du matériau) |
| Adresse | non relevé (absente du fichier) |
| Auteur | **Anna C** (confirmé par Kévin le 2026-12-13 ; absent du fichier) |
| Licence | **Royalty Free** (confirmée par Kévin le 2026-12-13 ; absente du fichier) |
| asset_base_id (référence) | `ad2c1630-94fb-4a1a-897c-eb82de54aef4` |
| id de version | `472d8fee-b303-43b9-baae-ac0e360556f7` |
| Date d'ajout | 2026-12-13 (C04) ; rangé ici en C08 |

## Renommage

- `red-stylized-slate-roof_2K_d9f3724e-….blend` → `toit_violet.blend` (C04) → `toit_ardoise_rouge_c04_2k.blend` (C08, `mv`, contenu inchangé).
- Le nom « violet » désignait le rôle en C04 (recoloration par script) ; le fichier contient un toit **rouge**.

## Images

Empaquetées dans le `.blend` (chemins internes `//textures_2k\…`, absents du disque : normal). Non extraites ni renommées.

| Nom dans le .blend | Caractéristiques | Carte | Nom prévu à l'extraction |
|---|---|---|---|
| `stylized_roof_2_basecolor.tga` | 2048², TGA, sRGB | basecolor | `toit_ardoise_rouge_c04_2k_basecolor.tga` |
| `stylized_roof_2_normal.tga` | 2048², TGA, Non-Color, **normale DirectX** (vérifiée en C08) | normal_dx | `toit_ardoise_rouge_c04_2k_normal_dx.tga` |
| `stylized_roof_2_roughness.tga` | 2048², TGA, Non-Color | roughness | `toit_ardoise_rouge_c04_2k_roughness.tga` |
| `stylized_roof_2_ambientocclusion.tga` | 2048², TGA, sRGB | ao | `toit_ardoise_rouge_c04_2k_ao.tga` |
| `stylized_roof_2_height.tga` | 2048², TGA, Non-Color | height | `toit_ardoise_rouge_c04_2k_height.tga` |
| `stylized_roof_2_metallic.tga` | 2048², TGA, Non-Color (noir uni) | metallic | `toit_ardoise_rouge_c04_2k_metallic.tga` |

## Remarques

- Style « cartoon » : contraire à la décision d'un décor réaliste.
- La normale DirectX est branchée telle quelle sur le nœud Normal Map (vert inversé dans le rendu C04).
- « Shader to RGB » dans la couleur (Eevee seulement) : C04 cuit directement la texture de couleur.
