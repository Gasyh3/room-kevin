# Licences des sources 3D

Registre de tous les matériaux sources du projet. Les fichiers sources (`.blend`, textures d'origine) ne sont
**pas** suivis par Git (dépôt public) : seuls ce fichier et les `SOURCE.md` de chaque dossier le sont. Le détail
(SHA-256, images, renommages, incohérences) est dans le `SOURCE.md` du dossier.

Référence principale : l'**asset_base_id** BlendKit (identifiant de l'asset, qui correspond à l'adresse publique ;
convention confirmée par Kévin le 2026-12-13). L'id de version est celui du fichier téléchargé.

**Licences : les 9 matériaux de C08 sont Royalty Free, confirmé par Kévin le 2026-12-13** (mise à jour C09).
« non relevé » : l'information n'est pas dans le fichier (ou n'y est pas cohérente avec le matériau) ; rien n'a
été cherché sur le web.

## Matériaux rangés dans `sources/materiaux/` (C08)

| Dossier | Nom d'origine (matériau) | Source | Adresse | Auteur | Licence | asset_base_id | Date |
|---|---|---|---|---|---|---|---|
| `toit_tuiles_terre_cuite/` | Roof | BlendKit | API : `https://www.blenderkit.com/api/v1/assets/f477a2a4-b2bb-4104-a091-ed0a2057edf1/` (lue dans le fichier) | Nikhil G krishnan | **Royalty Free** (confirmé par Kévin le 2026-12-13) ; aussi lue dans le fichier | `62f4670d-1866-4437-96a6-d19ec1121ed0` | 2026-12-13 |
| `mur_briques_peintes/` | Proceural Painted Brick Wall | BlendKit probable | non relevé | non relevé | **Royalty Free** (confirmé par Kévin le 2026-12-13) | `384678ce-fd4c-4854-9ad5-2f82d5ccef44` | 2026-12-13 |
| `ecorce_arbre/` | Realistic tree bark | BlendKit | API : `https://www.blenderkit.com/api/v1/assets/3cdc6078-9a71-4a92-8715-82b869966ef1/` (lue dans le fichier) | Steffen | **Royalty Free** (confirmé par Kévin le 2026-12-13) ; aussi lue dans le fichier | `f642ebff-1eda-4c28-8a69-6b811e39fc5c` (voir SOURCE.md : propriété `blenderkit` incohérente) | 2026-12-13 |
| `feuillage_conifere/` | Conifer Tree Green | BlendKit probable | non relevé | non relevé | **Royalty Free** (confirmé par Kévin le 2026-12-13) | `ecc7e944-5681-42d8-9876-ca79f989903a` | 2026-12-13 |
| `sol_herbe/` | Procedural Grass | BlendKit probable | non relevé | Dr. Hacker (lu dans le fichier) | **Royalty Free** (confirmé par Kévin le 2026-12-13) | `5b9e35dc-d8e7-4e16-a038-b48d5b8a925f` | 2026-12-13 |
| `sol_sable/` | Stylized Sand | non relevé (aucune métadonnée) | non relevé | non relevé | **Royalty Free** (confirmé par Kévin le 2026-12-13) | non relevé | 2026-12-13 |
| `eau_ocean/` | Ocean water with waves and foam | BlendKit probable | non relevé | non relevé | **Royalty Free** (confirmé par Kévin le 2026-12-13) (la licence lue dans le fichier appartient à un autre asset, « Stone ») | `d144e644-3e5d-48c0-a336-0da27d14c9df` | 2026-12-13 |
| `ciel_jour_nuages/` | Procedural Sky | BlendKit probable | non relevé | non relevé | **Royalty Free** (confirmé par Kévin le 2026-12-13) | `fc205047-9b98-43ef-8e02-49d494fe8c91` | 2026-12-13 |
| `ciel_nuit_nebuleuse/` | Nebula Galaxy Material | BlendKit probable | non relevé | non relevé | **Royalty Free** (confirmé par Kévin le 2026-12-13) | `e383cbd4-a0c5-4836-81e7-65001a84a487` | 2026-12-13 |

## Matériaux procéduraux maison (A01, A02)

Aucune source téléchargée, aucun fichier dans `sources/materiaux/` : le matériau est entièrement calculé par le
code du dépôt (même licence que le dépôt).

| Nom | Origine | Code | Réglages | Date |
|---|---|---|---|---|
| `sol_lames` | **procédural maison** (numpy : calepinage des lames, bruits périodiques filtrés en fréquence, joints, normale tirée de la hauteur) | `scripts/lib/materiaux.py` (`_fabriquer_lames`) | `maison.json` (`style_coupe.sol`) et `materiaux.REGLAGES["sol_lames"]` | 2026-12-14 |
| `bois_meuble` (A02) | **procédural maison** (numpy : fil, veines et taches en bruits périodiques, teinte calée en OKLab ; carte exportée : couleur seule, rugosité constante) | `scripts/lib/materiaux.py` (`_fabriquer_bois`) | `maison.json` (`style_meubles.materiaux.bois_meuble`) et `materiaux.REGLAGES["bois_meuble"]` | 2026-12-15 |
| `tissu` (A02) | **procédural maison** (numpy : chiné, fils de chaîne et de trame, nuages, bouclettes en relief ; normale tirée de la hauteur ; teinte #5F7A55 depuis la suite d'A02b) | `scripts/lib/materiaux.py` (`_fabriquer_tissu`) | `maison.json` (`style_meubles.materiaux.tissu`) et `materiaux.REGLAGES["tissu"]` | 2026-12-15 |
| `tapis_salon` (A02) | **procédural maison** (numpy : bord, filet, treillis de losanges, laine chinée, abrash, poils en relief, normale tirée de la hauteur ; image unique couvrant le tapis, sans répétition ; couleurs sauge et crème depuis A02b) | `scripts/lib/materiaux.py` (`_fabriquer_tapis`, `reglage_tapis`) | `maison.json` (`style_meubles.materiaux.tapis`, `salon.meubles.tapis`) | 2026-12-15 |
| `MAT_livre_*` (A02) | couleurs unies, **sans texture** (blocs de livres de la bibliothèque) | `scripts/a02_salon.py` | `maison.json` (`style_meubles.materiaux.livres`) | 2026-12-15 |

## Variantes teintées (A00c)

Même source, même cuisson, aucune nouvelle licence : seule la teinte change (`materiaux.REGLAGES`, `variante_de`).

| Nom | Source | Teinte | Date |
|---|---|---|---|
| `mur_briques_exterieur` | `mur_briques_peintes/` (ligne ci-dessus, Royalty Free), cuisson de `mur_briques` | #B9DCF9 (`maison.json`, `exterieur.mur`) | 2026-12-15 |

## Sources C04 (plus utilisées)

Déplacées en C08 (accord de Kévin) dans `sources/materiaux/` ; `scripts/c04_test.py` les lit encore, seulement
pour reproduire C04. Statut (décision de Kévin, 2026-12-13) : `mur_bardeau_bois_c04` **retiré le 2026-12-13, plus
utilisé** ; `toit_ardoise_rouge_c04` **remplacé par `toit_tuiles_terre_cuite`**. Rien n'est supprimé.

| Dossier | Nom d'origine (matériau) | Source | Adresse | Auteur | Licence | asset_base_id | Date |
|---|---|---|---|---|---|---|---|
| `toit_ardoise_rouge_c04/` (ex-`toit_violet.blend`, d'origine `red-stylized-slate-roof_2K_d9f3724e-….blend`) | Red stylized slate roof (description : « Stylized slate roof cartoon style ») | BlendKit | non relevé (absente du fichier) | **Anna C** (confirmé par Kévin ; absent du fichier) | **Royalty Free** (confirmé par Kévin ; absent du fichier) | `ad2c1630-94fb-4a1a-897c-eb82de54aef4` | 2026-12-13 |
| `mur_bardeau_bois_c04/` (ex-`mur_bois_blanc.blend`, d'origine `stylized-wooden-shingles_1K_393a0466-….blend`) | Stylized Wooden Shingles (images `White_New_Graph_*`) | BlendKit | API : `https://www.blenderkit.com/api/v1/assets/02ec431c-9d13-4cfc-a776-a581edb03884/` (lue dans le fichier) | **CAN OF TEXTURES** selon Kévin ; le fichier indique **Mateo Morris** (écart signalé) | **Royalty Free** (confirmé par Kévin et lu dans le fichier) | `a73887fc-08e6-4918-8870-3d5b23d41b9c` | 2026-12-13 |

Remarques C04 (reprises du registre précédent) :
- Le toit C04 contient un toit **rouge** ; le violet était obtenu par script en C04, fichier source non modifié.
- Le mur C04 est un **bardeau** (shingles) gris clair, pas des planches.
- Les deux reposent sur des textures image empaquetées (pas de procédural). Leurs normales sont au format
  **DirectX** (vérifié en C08) : le mur l'inverse dans son shader, le toit non.
- Kévin nomme le mur « White wood » ; le nom dans le fichier est « Stylized Wooden Shingles ».
