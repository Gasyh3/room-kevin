# Journal des assets 3D — Kevin's Room

Une entrée par étape : date, résumé, commande Blender, triangles, poids, écarts, leçons.

## 2026-12-13 — C08 Analyse et rangement des nouveaux matériaux

**Résumé.** Les 9 `.blend` déposés par Kévin dans `assets-3d/new-resources/` (et non à la racine du dépôt) sont tous
des matériaux (aucun objet) : toit en tuiles, mur en briques peintes (procédural), écorce, feuillage de conifère,
herbe et sable (procéduraux), océan, ciel de jour et ciel de nuit (procéduraux). Inventaire (taille, SHA-256, nœuds,
images empaquetées, métadonnées BlendKit) et évaluation temps réel dans `docs/rapports/C08.md`. Rangés par `mv` dans
`sources/materiaux/<rôle>_<description>/`, renommés, un `SOURCE.md` chacun ; `sources/LICENCES.md` réécrit ;
`.gitignore` : sources ignorées sauf `SOURCE.md` et `LICENCES.md`, `new-resources/` ignoré.

**Recommandation** (Kévin décide) : toit `toit_tuiles_terre_cuite` (réaliste, Royalty Free, images 2K, raccord
propre, normale OpenGL) ; mur `mur_briques_peintes` (réaliste, procédural à cuire, **licence à confirmer**).

**Commande Blender** (lecture seule, aucun `.blend` réenregistré ; SHA-256 inchangés) :

```bash
"/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 <fichier.blend> --python <script>
```

**Triangles / poids** : sans objet (aucune géométrie, pas de cuisson, pas d'export).

**Écarts**
- Sources C04 d'abord laissées en place (`scripts/c04_test.py` les lisait à la racine de `sources/`), puis déplacées
  avec l'accord de Kévin : `toit_violet.blend` → `materiaux/toit_ardoise_rouge_c04/toit_ardoise_rouge_c04_2k.blend`,
  `mur_bois_blanc.blend` → `materiaux/mur_bardeau_bois_c04/mur_bardeau_bois_c04_1k.blend` (SHA-256 inchangés) ;
  seuls les deux chemins `fichier` du dictionnaire `BLENDKIT` de `scripts/c04_test.py` ont changé. `c04.sh` non modifié.
- Images empaquetées : pas de fichiers image à renommer ; noms prévus pour une extraction future dans les `SOURCE.md`.
- Auteur du mur C04 : « Mateo Morris » dans le fichier, « CAN OF TEXTURES » selon la consigne. Écart signalé.

**Leçons**
1. Les métadonnées BlendKit peuvent appartenir à un autre asset : `asset_data` de l'océan = « Stone » ;
   `blenderkit` de l'écorce = « Wood ». Recouper nom, description et images avant de retenir une licence.
2. Normales : les nouvelles textures sont OpenGL ; les deux matériaux C04 étaient DirectX (le toit C04 n'était pas inversé).
3. L'indicateur numérique de raccord se trompe quand un joint tombe sur le bord (toit) : contrôler à l'œil sur une
   mosaïque 2 × 2 en pleine résolution.

## 2026-12-13 — C04 Test BlendKit, rendu manga et contours (test de faisabilité)

**Résumé.** Les deux matériaux BlendKit déposés par Kévin sont rangés dans `sources/` (renommés, contenu
inchangé, images empaquetées dans les `.blend`). `scripts/c04_test.py` construit un morceau de maison (sol 3 × 3 m,
mur en planches à clin 2 × 0,15 × 2,5 m, toit à deux pans à 35°) en deux variantes de même géométrie :
A = couleur BlendKit cuite en 1024 px, B = aplats de la palette ; occlusion ambiante cuite à part (1024 px,
`occlusionTexture`) pour les deux ; contour « encre » par coque inversée (`MAT_encre`) dans les GLB.
`c04.sh` enchaîne Blender, `gltf-transform optimize` (meshopt + quantification + WebP) et la vérification par
réimport. Page jetable `labs/c04/` (Vite + R3F, matériau toon, 3 ambiances, contour coque / post-traitement).

**Sources BlendKit** (référence : asset_base_id, qui correspond à l'adresse publique ; id de version entre
parenthèses, lu dans la propriété `blenderkit` du matériau ; ids confirmés par Kévin le 2026-12-13) :
- mur `sources/mur_bois_blanc.blend`, « Stylized Wooden Shingles » : **a73887fc-08e6-4918-8870-3d5b23d41b9c**
  (version 02ec431c-9d13-4cfc-a776-a581edb03884), Royalty Free, Mateo Morris ;
- toit `sources/toit_violet.blend`, « Red stylized slate roof » : **ad2c1630-94fb-4a1a-897c-eb82de54aef4**
  (version 472d8fee-b303-43b9-baae-ac0e360556f7), licence et auteur à confirmer par Kévin.

**Commande Blender** (depuis la racine du dépôt, reprise des projets frères) :

```bash
"/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 --python assets-3d/scripts/c04_test.py
```

Chaîne complète : `bash assets-3d/c04.sh --zero` (33 s de Blender, 45 s en tout).

**Triangles** (coque comprise, identiques pour A et B) : 648 = sol 88 + mur 424 + toit 136. La coque compte pour
90 triangles (26 + 26 + 38 faces encre).

**Poids**

| GLB | brut (Blender, PNG) | optimisé (meshopt, WebP) | textures |
|---|---|---|---|
| `export/c04_A.glb` | 2 186 592 o | **144 712 o** | 2 couleurs (48,4 + 51,0 Ko) + 3 AO (12,6 + 3,1 + 6,1 Ko) |
| `export/c04_B.glb` | 665 648 o | **45 004 o** | 3 AO (12,6 + 3,1 + 6,1 Ko) |

Mémoire graphique estimée par `inspect` : 5,59 Mo par texture 1024² (A : 28 Mo, B : 17 Mo).

**Reproductibilité.** Deux exécutions de `c04.sh` (la première avec `--zero`) : SHA-256 identiques pour les 4 GLB
(bruts et optimisés). Cuisson Cycles sur CPU, graine 0.

**Écarts à la consigne**
- Le mur BlendKit est un bardeau (shingles) gris, pas des planches, et le toit BlendKit est rouge. Variante A :
  luminance remappée par script (mur → bois blanc, toit → violet) ; rangs du bardeau alignés sur les planches
  (répétition 2,8125 m = 9 rangs = 9 × 31,25 cm). Sources non modifiées.
- Toit de 2,2 m (2 m + débord de 0,1 m à chaque pignon) pour avoir un débord sur les quatre côtés.
- Coque : 2,5 cm au lieu de 1,5 cm (1,5 cm ≈ 2 px dans la vue de test, trop fin pour une « encre épaisse »).
- Coque du mur calculée sur un substitut sans ressauts (voir leçons).
- Images des sources : chemins relatifs `//textures_1k\…` / `//textures_2k\…` qui n'existent pas sur le disque,
  mais images empaquetées dans le fichier : rien n'est lu hors du dépôt, donc rien n'a été copié ni repointé.

**Leçons (pièges rencontrés et réglés)**
1. Après un passage en mode Édition, une référence Python à une couche UV n'est plus valide (lecture d'UV
   aberrantes, −2 … 1) : la relire par son nom.
2. Smart UV Project : angle limite 15° (à 60°, les chanfreins de 45° étaient projetés avec la face voisine :
   22 % d'écart d'échelle).
3. Bevel `harden_normals` + Solidify « normales retournées » : les normales personnalisées de la surface d'origine
   sont retournées aussi, l'objet est éclairé à l'envers. Pas de normales personnalisées ; contrôle des normales de
   coin dans `controler_coque`.
4. La coque fermée porte ombre sur l'objet qu'elle entoure (rendu Eevee sans soleil) :
   `use_backface_culling_shadow` sur `MAT_encre` ; côté Three.js, `castShadow = false` sur la coque.
5. Aux angles rentrants (ressauts des planches), la coque décalée vers l'extérieur se replie et ressort en
   pointillés noirs : coque calculée sur un substitut simplifié (pavé biseauté) puis fusionnée.
6. Le toit BlendKit utilise « Shader to RGB » (Eevee seulement, non pris en charge par Cycles) dans sa couleur :
   la cuisson prend directement la texture de couleur.
7. `MeshToonMaterial` lit son dégradé en (n·l) × 0,5 + 0,5 : la moitié basse doit valoir 0, sinon les lampes
   éclairent les faces de dos (LED de nuit visibles sur le dessus du toit).
8. Contour post-traitement : un Sobel sur la profondeur noircit les plans vus en rasant (pan arrière du toit) ;
   laplacien de la profondeur, avec un écart d'échantillonnage en pixels ENTIERS (la profondeur est lue au plus
   proche ; avec 1,5 px le laplacien ne s'annule plus).
9. L'AO cuite (`aoMap`) n'agit dans three que sur la lumière ambiante.
10. L'exporteur écrit `KHR_materials_specular` (facteur 0) parce que « Specular IOR Level » vaut 0 : sans effet
    avec le matériau toon.

**Questions ouvertes** : voir `docs/rapports/C04.md` (licence et auteur du toit, choix A/B, choix du contour).
