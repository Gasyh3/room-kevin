# Conventions — assets 3D de Kevin's Room

Règles de tous les assets 3D du projet, posées en A00 (2026-12-14). Elles s'appliquent à chaque script `aXX`
et à l'application (§12). Toute exception est écrite ici et dans `JOURNAL.md`. Les valeurs « à valider à l'œil »
sont signalées ; Kévin tranche.

## §1 Exécution

Blender **5.3** pour Windows, appelé depuis WSL, sans interface, depuis la **racine du dépôt** (les chemins passés
à Blender sont relatifs ; il voit le dépôt par `\\wsl.localhost\...`) :

```bash
"/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 --python assets-3d/scripts/a00_test.py
```

- `--factory-startup` : aucun réglage ni add-on de l'utilisateur ; **aucun add-on** n'est utilisé (les sources
  BlendKit sont lues par `bpy.data.libraries.load`).
- `--python-exit-code 1` : une exception Python fait échouer la commande. Les scripts affichent `ERREUR …` et
  s'arrêtent au premier écart (`outils.erreur`).
- Variable `BLENDER` pour un autre emplacement. Versions vérifiées en A00 : Blender 5.3.0 (hash 02f0899d78e3),
  `@gltf-transform/cli` 4.5.1 (par `npx`, version toujours explicite), node v22.23.5. `ktx` (KTX-Software) absent.

Chaîne complète (scripts dans l'ordre, optimisation, vérification, aperçus, SHA-256) :

```bash
bash assets-3d/reconstruire.sh --zero   # repart de rien (supprime les produits aXX, pas ceux de C04 / C09)
bash assets-3d/reconstruire.sh          # reconstruit ; textures répétables lues dans le cache si valides
```

`c04.sh` et `c09.sh` restent à part : ce sont les tests de cadrage, rejoués pour contrôle (mêmes SHA-256).

**Règles des scripts.** Idempotents : chacun repart d'une scène vide, vide puis reconstruit **ses propres**
collections (`outils.vider_collection`). Aléatoire à graine fixe (`outils.graine`). Cuissons Cycles sur CPU,
graine 0, débruitage coupé. **Rien ne se modifie à la main dans un `.blend`** : un `.blend` est un produit,
jamais une source.

## §2 Arborescence et versionnement

```
assets-3d/
  CONVENTIONS.md  JOURNAL.md  maison.json  reconstruire.sh   versionnés
  c04.sh  c09.sh                                              tests de cadrage (versionnés)
  scripts/a00_test.py …                                       un script par étape (versionnés)
  scripts/lib/                                                bibliothèque commune (versionnée)
    outils.py  maison.py  materiaux.py  cuisson.py  pbr.py  palette.py
    export.py  apercu.py  verification.py  optimiser.sh  optimiser.mjs
  export/<pièce>.glb                                          GLB optimisés (versionnés, lus par l'application)
  apercus/aXX/*.png                                           aperçus (versionnés, ≤ 600 Ko, sans métadonnée)
  export/brut/                                                GLB bruts de Blender (ignorés, régénérables)
  blend/                                                      .blend, cache des textures, AO (ignorés)
  controle/                                                   journaux, textures décodées (ignorés)
  sources/materiaux/<matériau>/                               sources BlendKit (ignorées sauf SOURCE.md)
  new-resources/                                              dépôt de Kévin (ignoré)
```

Le dépôt est **public** : aucun `.blend` ni texture d'origine n'est suivi (`assets-3d/.gitignore`). Les textures
cuites, régénérables, vivent dans `blend/textures/` (ignoré) et n'existent dans le dépôt qu'à l'intérieur des GLB.
Licences : `sources/LICENCES.md` et un `SOURCE.md` par matériau.

Bibliothèque (`scripts/lib/`) :

| Module | Rôle |
|---|---|
| `outils.py` | scène vide, collections (`collection`, `vider_collection`), `boite` (chanfrein optionnel), `empty` (extras), `fusionner`, `appliquer_modificateurs`, `triangles`, `compter_triangles(objets, budget)` (ERREUR au-delà), `erreur`, `sauvegarder` |
| `maison.py` | lecture de `maison.json` : `pieces()`, `piece(nom)`, `murs(nom)`, `ouvertures()`, `escalier()`, `tremie()`, `toit()` ; seule source des dimensions de la maison |
| `materiaux.py` | sources sans add-on, textures répétables cuites (méthode C09), teinte vers une moyenne cible, cache, matériaux PBR (`pbr_materiau`, `avec_ao`) |
| `cuisson.py` | Cycles, UV répétées (`uv_repetees`) et uniques (`uv_uniques`), AO par objet (`ao_objets`, multi-matériaux) |
| `pbr.py` | numpy : couleurs, OKLab, teinte, réduction 2×, raccords, convention des normales |
| `palette.py` | couleurs du projet (hex sRGB) |
| `export.py` | `glb(chemin, objets)` : export brut, une racine |
| `apercu.py` | rendu Eevee sans métadonnée, caméras ortho iso / dessus, cadrage automatique |
| `verification.py` | contrôle d'un GLB optimisé (§10) |
| `optimiser.sh` / `optimiser.mjs` | optimisation (§9) |

`c04_test.py` et `c09_test.py` gardent leur propre code (recopié et paramétré dans `lib/`, pas déplacé) : leurs
GLB restent identiques au bit près. Seul ajout dans `c04_test.py` : les métadonnées PNG coupées (§8).

## §3 Unités, axes, origine commune, conversion

- **1 unité = 1 m.** Blender : X vers l'**est**, Y vers le **nord**, Z vers le **haut**.
- **Origine commune** de toute la maison : centre de l'emprise (X = 0, Y = 0), **sol fini du rez-de-chaussée**
  (Z = 0). Tous les objets de structure sont modélisés **en coordonnées de la maison**, transformation identité :
  chaque GLB de pièce se pose à l'origine de la scène, sans déplacement. L'île (phase 3) sera posée **sous** la
  maison.
- Export glTF **+Y up** : glTF `x = X`, `y = Z`, `z = −Y`. Le nord (+Y Blender) est donc −z glTF / Three.js ;
  l'est reste +x ; le haut est +y.
- Empties orientés (lumières spot / zone, ancres, slots) : l'axe **−Y local** de Blender devient **+Z local** glTF
  = direction du regard ou de l'émission.
- Origine des objets : au sol, au centre de la base, sauf `__anim_*` (origine = pivot de l'animation).

## §4 Plan des deux niveaux

**Source unique : `assets-3d/maison.json`** (version 1), lu par `lib/maison.py`. Aucune dimension de la maison
n'est écrite dans un script. Résumé (valeurs à valider à l'œil par Kévin sur `apercus/a00/`) :

| Élément | Valeur |
|---|---|
| Emprise | 10 × 7 m : X −5 → +5, Y −3,5 → +3,5 |
| Niveaux | RDC sol Z = 0 ; étage sol Z = 3,0 ; hauteur sous plafond 2,8 m ; dalle 0,2 m |
| Murs | **extérieurs seulement**, 0,2 m ; chaque tronçon appartient à la seule zone qu'il borde. **Aucun mur intérieur** : chaque niveau est un plateau ouvert (décision de Kévin, 2026-12-14) |
| Zones | les « pièces » de `maison.json` sont des **zones** : emprise, niveau, couleur de sol, `camera_cible`, points de passage, lumières ; une zone = un GLB |
| RDC (zones) | salon X −5 → +1 (6 × 7) ; bureau X +1 → +5, Y −3,5 → +0,5 (4 × 4) ; escalier X +1 → +5, Y +0,5 → +3,5 (4 × 3) |
| Étage (zones) | chambre au-dessus du salon (6 × 7) ; palier au-dessus de l'escalier (4 × 3, trémie et garde-corps) ; réserve au-dessus du bureau (4 × 4, usage en phase 2) |
| Escalier | volée droite, 15 contremarches de 20 cm, 14 girons de 23,5 cm (2h + g = 0,635 m), largeur 0,9 m, de X = 1,05 à 4,34, Y 2,35 → 3,25, montée vers l'est, arrivée dans l'axe (0,46 m devant le mur est) |
| Trémie | X 1,70 → 4,34, Y 2,35 → 3,3 (échappée 2,05 m au bord ouest) |
| Garde-corps | proposition à valider à l'œil : volume plein de 1,0 m × 0,05 m, côtés **ouest et sud** de la trémie (nord : mur extérieur ; est : arrivée de la volée, ouverte) ; zone **palier** (dans `palier__statique`) |
| Toit | deux pans à 35°, faîtage selon X à Z ≈ 8,25 m, débord 0,3 m (égouts et pignons), épaisseur 0,12 m, posé sur Z = 5,8 |
| Ouvertures | murs extérieurs seulement : `porte_entree` (sud) et `fenetre_salon` (ouest), trous rectangulaires sans menuiserie |

**Règle des angles** (`maison.murs`) : une zone ne reçoit que les tronçons de murs extérieurs qu'elle borde
(0 à 4). Les tronçons nord et sud font toute la longueur de la zone et prennent les coins ; les tronçons est et
ouest vont entre eux (ou jusqu'à la limite de la zone s'il n'y en a pas). Chaque tronçon appartient à une seule
zone : aucun mur en double, aucun trou entre deux zones, façade continue. Hauteur : du dessous de la dalle (RDC :
Z = −0,2) au sol du niveau suivant (il couvre le chant de la dalle). Sol (dalle) et plafond d'une zone : entre
les faces intérieures des murs extérieurs et la **limite exacte** de la zone voisine ; plafond : surface à une
face tournée vers le bas. Les sols et plafonds de deux zones voisines se touchent sans chevauchement ni jour
(pas de z-fighting) : `maison.controle_plan()` le vérifie sur le plan, `a00_test.raccords()` sur la géométrie
construite (lignes `PLAN` et `RACCORDS` du journal).

**Rez-de-chaussée** (1 caractère ≈ 0,25 m ; `.` = limite de zone, sans mur) :

```
          X=-5                    X=+1             X=+5
 Y=+3.5    +-----------------------+-----------------+
           |                       .=|=|=|=|=|=|=>   |   volée droite, 15 contremarches, monte vers +X (est),
           |                       .   ESCALIER 4x3  |   départ X = 1.05 (5 cm après la limite du salon)
           |                       .                 |
           |                       . . . . . . . . . |   Y=+0.5
  fenêtre  ]       SALON 6 x 7     .                 |
  salon    ]       (A01)           .   BUREAU 4x4    |
  (ouest,  ]                       .                 |
  allège   |                       .                 |
  0.9 m)   |                       .                 |
 Y=-3.5    +-------[ entrée ]------+-----------------+
                   X -2.5..-1.5                           ^  caméra intérieure : au SUD-EST (+X, -Y), au-dessus,
                                                         /   regarde vers le nord-ouest
```

**Étage** :

```
          X=-5                    X=+1             X=+5
 Y=+3.5    +-----------------------+-----------------+
           |                       .  |##########x   |   ### trémie X 1.70..4.34, Y 2.35..3.3 ; x = arrivée
           |                       .  +----------    |   de la volée (dans l'axe, 0,46 m devant le mur est)
           |                       .   PALIER 4x3    |   | et - : garde-corps 1,0 m, côtés ouest et sud
           |                       . . . . . . . . . |   Y=+0.5
           |      CHAMBRE 6 x 7    .                 |
           |      (About me)       .  RESERVE 4x4    |   usage choisi en phase 2
           |                       .  (phase 2)      |
           |                       .                 |
 Y=-3.5    +-----------------------+-----------------+
                                                          ^  caméra au sud-est
                                                         /
```

**Caméra intérieure** : isométrique vraie (rotation Blender 54,736° / 0 / 45°), au sud-est. Direction vers la
caméra : (1, −1, 1)/√3 dans Blender, **(1, 1, 1)/√3 en glTF**. Tronçons de murs extérieurs **nord et ouest**
d'une zone : murs de fond, toujours visibles, fusionnés dans `__statique`. Tronçons **sud et est** : nœuds séparés
`__mur_sud`, `__mur_est`, masquables. Une zone sans tronçon d'un côté n'a pas le nœud correspondant.

## §5 Nommage et contrat 3D ↔ application

L'application lit les **noms** et les **extras** glTF (`export_extras=True`) ; elle ne devine rien.

- **Une collection par pièce**, en majuscules : `PIECE_SALON`, `PIECE_BUREAU`, `PIECE_ESCALIER`,
  `PIECE_CHAMBRE`, `PIECE_PALIER`, `PIECE_RESERVE`, `PIECE_TOIT` (et `PIECE_TEST` en A00). Collections de travail :
  `MAQUETTE`, `APERCU_<étape>`, `OUTILS_<étape>`, `CUISSON_*` (jamais exportées).
- **Un GLB par pièce** : `export/<pièce>.glb` — `salon`, `bureau`, `escalier`, `chambre`, `palier`, `reserve`,
  `toit` (l'extérieur viendra en phase 3). En A00 : seulement `piece_test.glb`.
- Tous les nœuds s'appellent `<pièce>__<rôle>` (snake_case, sans accent, uniques) :

| Nœud | Type | Extras | Règle |
|---|---|---|---|
| `<pièce>__racine` | empty, **seule racine** | `piece`, `niveau` (0 ou 1 ; toit : 2), `maison_version` (= `maison.json` › `version`), `emprise` (`{x: [x0, x1], y: [y0, y1]}`, mètres, repère Blender) ; `type` facultatif | à l'origine, identité ; parent de tout le reste |
| `<pièce>__statique` | maillage | — | structure **fusionnée** : sol et plafond de la zone, tronçons de murs extérieurs **nord et ouest** qui la bordent (une zone qui n'en touche aucun n'en a pas), garde-corps et marches s'il y en a |
| `<pièce>__mur_<côté>` | maillage | `masquable` = true, `cote` | tronçon de mur extérieur **sud ou est** qui borde la zone : un nœud par côté, absent si la zone ne touche pas ce côté |
| `<pièce>__camera_cible` | empty | `vers_camera` (glTF), `cadrage_m`, `vue` | point visé par la vue intérieure ; `cadrage_m` = hauteur conseillée du cadre orthographique |
| `<pièce>__wp_<nom>` | empty | `wp` = `<nom>`, `voisins` (liste de `wp`), `zone_voisine` ou `ouverture` facultatives | points de passage du personnage, au sol ; au moins l'entrée de la zone (côté de la zone voisine d'où l'on vient). L'escalier : `wp_bas`, `wp_haut` |
| `<pièce>__lumiere_<nom>` | empty | `type` (`point` / `spot` / `zone`), `couleur` (#RRGGBB), `puissance`, `unite` (`cd`), `portee_m`, `ombres` | **l'application crée la lumière** ; spot et zone éclairent selon +Z local glTF |
| `<pièce>__zone_clic[_<nom>]` | maillage simple, **sans matériau** | `cliquable` = true, `cible` | volume de clic d'un hobby ; jamais dessiné, jamais cuit |
| `<pièce>__ancre_<nom>` | empty | `ancre` = `<nom>` | point d'accroche (texte, enseigne KEVIN HOUSE, étiquette) ; **aucun texte 3D modélisé** ; +Z local glTF = sens de lecture |
| `<pièce>__slot_NN` | empty | `pose` | emplacement du personnage (assis, debout…) ; +Z local glTF = regard |
| `<pièce>__anim_<nom>` | maillage, **sans enfant** | `anim` (`rotation` / `translation`), `axe_gltf`, `amplitude_deg` ou `amplitude_m`, `pivot` (texte) | origine = pivot de l'animation ; échelle 1 ; positions en float32 (§9) ; origine contrôlée avant / après optimisation |

**Partage de la structure entre zones** : chaque tronçon de mur extérieur appartient à une seule zone (règle des
angles, §4) ; sols et plafonds s'arrêtent à la limite exacte de la zone voisine. Aucun mur en double, aucun trou,
aucun chevauchement.

Matériaux : `MAT_<matériau>` ; avec l'AO d'un objet : `MAT_<matériau>__<rôle de l'objet>`. Images :
`<matériau>_<carte>` (`mur_briques_couleur`…), AO : `<pièce>_<rôle>_ao`.

**Structure** : arêtes vives (`maison.json` › `murs.chanfrein_structure` = 0) : un chanfrein creuserait une
rainure sur la façade à chaque limite entre deux GLB de zone. Chanfrein léger (1 à 2 cm) pour les objets et le
toit.

## §6 Matériaux et cuisson PBR

Décor **réaliste** : Principled BSDF standard exporté en PBR glTF métal / rugosité. **Jamais** de
`KHR_materials_unlit`, de toon ni de contour. Seul le personnage sera stylisé (plus tard).

**Méthode de C09** (`docs/rapports/C09.md` §4, code dans `lib/materiaux.py` et `lib/cuisson.py`) :

- **Textures répétables à densité fixe** sur TEXCOORD_0 (couche UV `REPETE`) : **1024 px pour 3 m, soit
  341,3 px/m**, pour les murs, sols et toits. Projection plane par face, verticale du monde projetée dans la face
  (briques et tuiles horizontales partout), même densité sur toutes les faces.
- Cartes : couleur de base (sRGB), **normale tangente OpenGL** (+X +Y +Z, vert vers le haut), rugosité (canal G),
  métal 0 en constante. Hauteur et masque de mortier servent aux contrôles, jamais exportés.
- **AO cuite propre à chaque objet** sur TEXCOORD_1 (couche `AO`, Smart UV 15°, 1024 px), Cycles, plancher 0,4,
  flou 2 px. Matériaux opaques de remplacement pendant la cuisson ; les zones de clic et tout ce qui n'est pas la
  pièce sont masqués. **L'AO reste séparée de la couleur** (`occlusionTexture` → `aoMap`).
- **Jamais de lumière directionnelle ni d'ombre portée cuite** : soleil, ombres et lampes sont en temps réel.
- L'exporteur de Blender **regroupe AO (R, TEXCOORD_1) et rugosité (G, TEXCOORD_0)** dans une image « ORM » par
  matériau texturé : accepté (une image de plus par objet en briques).
- Matériau procédural : rendu périodique (bruits 4D sur un tore plat, nombre entier de motifs par répétition).

**Matériaux du décor** (`materiaux.REGLAGES`, sources dans `sources/materiaux/`, licences dans `LICENCES.md`) :

| Nom | Source | Cuisson | Teinte (moyenne visée, mesurée) |
|---|---|---|---|
| `mur_briques` | `mur_briques_peintes` (procédural) | 3 passes Cycles ; briques ≈ 22,1 × 6,5 cm, joint ≈ 1,0 cm, 13 × 40 par répétition de 3 m, joints en creux | **#E3DED6** blanc cassé (source #CCC0B1) — **à valider à l'œil** |
| `toit_tuiles` | `toit_tuiles_terre_cuite` (images 2K) | réduction 2K → 1K exacte | **#6E4A9E** violet (source #DD7048) |

**Teinte** (`materiaux.teinter`, `pbr.teinter_vers`) : en OKLab, clarté multipliée (contrastes relatifs gardés),
écarts de chroma tournés et mis à l'échelle, calage itératif sur la **moyenne linéaire** (= dernier niveau de
mipmap du GPU). Contrôles bloquants : corrélation des clartés ≥ 0,98, contraste des joints à ± 0,05, ≤ 1 % de
pixels écrêtés.

**Cache** : `blend/textures/<matériau>/` (PNG finaux + `cle.txt`). Clé = SHA-256 de la source, des réglages, du
code de `materiaux.py`, `pbr.py`, `cuisson.py` et de la version de Blender ; toute modification relance la
cuisson (≈ 4 min pour le mur). Les images sont toujours relues depuis le PNG du cache : l'export est identique,
qu'on ait cuit ou lu.

## §7 Budgets (provisoires, revus quand KTX2 sera testé)

| Quoi | Budget | A00 (`piece_test`) |
|---|---|---|
| Structure d'une zone (statique + murs masquables) | ≤ 3 000 triangles | 36 |
| GLB d'une zone (optimisé) | ≤ 1,5 Mo | 248 972 o |
| Mémoire graphique des textures d'une pièce | **calculée et notée**, cible ≤ 64 Mo en WebP | 44,7 Mo (8 images 1024²) |
| Objets | fixés à leur étape | — |

Mémoire graphique estimée : WebP et PNG sont décompressés en RGBA8 : 1024² × 4 o × 4/3 (mipmaps) = **5,59 Mo
par image**. Une pièce en briques coûte : couleur + normale du mur, une ORM par mur en briques, une AO par autre
objet. En KTX2 (estimation C09) : ≈ 0,7 Mo (ETC1S) à 1,4 Mo (UASTC) par image.

## §8 Aperçus

- `apercus/<étape>/*.png`, rendus Eevee par `lib/apercu.py`, 1280 × 800, PNG RGB 8 bits, **≤ 600 Ko**
  (ERREUR au-delà).
- **Aucune métadonnée variable** : tous les `render.use_stamp*` coupés (sinon Date et RenderTime changent le
  SHA-256 à chaque rendu, constaté en C09). Corrigé aussi dans `c04_test.py` en A00 (rendu fait après l'export :
  GLB inchangés).
- Vue AgX (comme l'application), fond = ciel, éclairage d'ambiance neutre séparé, soleil du sud-est.
- Ombres des aperçus : seules les faces avant projettent une ombre (`use_backface_culling_shadow`, l'équivalent
  de `shadowSide = FrontSide` recommandé à l'application, §12).
- Caméra isométrique au sud-est (celle de l'application) ou de dessus (plans : coupe horizontale à 1,5 m au-dessus
  du sol du niveau, matière coupée en gris foncé), cadrage automatique.
- Les aperçus sont **ouverts et décrits** dans le rapport de chaque étape.

## §9 Export, optimisation, compression

**Export brut** (`lib/export.py`, réglages de C09) : `export/brut/<pièce>.glb`, une seule racine, +Y up, extras,
modificateurs appliqués, ni caméra ni lumière, normales et UV, pas de tangentes (three les calcule), pas de
couleurs de sommet, pas d'animation.

**Optimisation** (`lib/optimiser.sh`, appelé par `reconstruire.sh`) :

1. `npx --yes @gltf-transform/cli@4.5.1 optimize <brut> <étape1> --compress false --texture-compress webp
   --texture-size 1024 --flatten false --join false --instance false --palette false --simplify false
   --prune false --resample false` : dédoublonnage, soudure, **textures WebP** ; nœuds, noms, matériaux et
   **empties** gardés (sans `--prune false`, les points de passage et les lumières seraient supprimés) ;
2. `npx --yes -p @gltf-transform/cli@4.5.1 node assets-3d/scripts/lib/optimiser.mjs <étape1> <sortie>` :
   exactement `meshopt({ level: "high" })` (reorder, quantification POSITION 14 bits, NORMAL 8 bits…,
   `EXT_meshopt_compression`), **sauf les `__anim_*` : positions gardées en float32, translation, rotation et
   échelle du nœud rétablies**. Repris du projet frère « Maternelle 3D ».

Pourquoi (leçon des autres projets) : `quantize()` ramène chaque maillage dans [−1, 1] autour du centre de sa
boîte et reporte ce centre et l'échelle dans la translation et l'échelle du nœud. En A00, `piece_test__anim_test`
aurait reçu T (1,90 ; 0,45 ; −0,385), S 0,45 au lieu de T (1,65 ; 0 ; −0,40), S 1 : son pivot n'aurait plus été sa
charnière. **Conséquence pour l'application : ne jamais réécrire la position ni l'échelle des nœuds maillés
quantifiés** (§12).

**Compression des textures** : **WebP aujourd'hui** (petit fichier, mais décompressé en RGBA8 dans le GPU).
**KTX2 plus tard** : la branche existe dans `optimiser.sh --ktx2` (ETC1S pour la couleur, UASTC niveau 2 + RDO +
zstd pour normale, ORM et AO), **désactivée et jamais lancée** (non testée). Pour l'activer :

1. installer **KTX-Software ≥ 4.4.0** (commande `ktx` ; gltf-transform 4.5.1 n'utilise plus `toktx`) dans WSL
   (paquet `.deb` des versions publiées par Khronos) et vérifier `ktx --version` ;
2. mettre `OPTION_TEXTURES="--ktx2"` dans `reconstruire.sh`, relancer, adapter `verification.py`
   (`EXT_texture_webp` → `KHR_texture_basisu`) et revoir le budget de mémoire (§7) ;
3. côté application : `KTX2Loader` avec le transcodeur Basis **servi en local** (§12).

## §10 Vérification par réimport

`lib/verification.py`, lancé par `reconstruire.sh` sur chaque GLB optimisé (attentes par pièce dans le tableau
`ATTENTES` de `reconstruire.sh`). ERREUR et code 1 à la moindre violation :

1. **contrat** (§5) : une scène, une racine `<pièce>__racine`, extras égaux à `maison.json` (version, niveau,
   emprise) ; noms préfixés, uniques, snake_case, rôles connus ; `__statique` unique ; murs masquables attendus
   avec `masquable` ; `__camera_cible` ; nombre minimal de `__wp_*` (voisins existants), de `__lumiere_*` (type,
   couleur, puissance), de `__zone_clic*` (`cliquable`) et de `__anim_*` (sans enfant, POSITION float32,
   échelle 1, **origine identique au brut à 1 mm**) ; ancres et slots sans maillage ;
2. **extensions** : meshopt, quantification, WebP requis ; ni `KHR_materials_unlit`, ni lumière glTF, ni caméra ;
3. **matériaux** : PBR métal / rugosité, métal 0, textures WebP, occlusion sur TEXCOORD_1 (attribut présent) ;
4. **textures décodées** (Blender lit le WebP) : taille, mémoire graphique, couleur moyenne des couleurs de base,
   **convention des normales** : corrélation des canaux R et G de la normale décodée avec −∂h/∂u et −∂h/∂v de la
   carte de hauteur du cache ; OpenGL si les deux sont positives (> 0,3), DirectX donnerait G négatif ;
5. **budgets** : triangles de la structure, taille du fichier, mémoire graphique ;
6. **réimport** du brut et de l'optimisé dans des scènes vides : mêmes objets, mêmes triangles, boîtes englobantes
   monde à 1 mm, origines des `__anim_*` à 1 mm.

Puis `gltf-transform inspect` (journal `controle/journaux/inspect_<pièce>.md`).

## §11 Journal

`assets-3d/JOURNAL.md` : une entrée **en haut** par étape — date, résumé, commande, triangles, poids, mémoire
graphique, écarts, leçons. Le détail et les preuves vont dans `docs/rapports/<étape>.md`.

## §12 Contraintes pour l'application (P02 et suivantes)

**Rendu**
- `outputColorSpace = SRGBColorSpace` ; **tone mapping AgX** donné explicitement (R3F impose ACES sinon :
  `gl={{ toneMapping: AgXToneMapping, outputColorSpace: SRGBColorSpace }}`), exposition 1,0.
- **Ombres temps réel** : `shadows="soft"` (PCF doux), soleil directionnel `castShadow`, carte 2048, bias
  −0,0003, normalBias 0,015 (valeurs de `labs/c09`), caméra d'ombre ajustée à la maison (≈ ± 8 m).
- Recommandé : `material.shadowSide = THREE.FrontSide` sur la structure, pour que le **plafond** (surface à une
  face tournée vers le bas, dans `__statique`) ne masque pas le soleil en vue en coupe. Sans cela, l'intérieur
  coupé est dans l'ombre du plafond (question ouverte, rapport A00).
- **Quelques lumières temps réel** seulement : celles des empties `__lumiere_*` (`PointLight`, `SpotLight`,
  `RectAreaLight` selon `type` ; `color` = `couleur`, `intensity` = `puissance` en candela, `distance` =
  `portee_m`, `decay` = 2, `castShadow` = `ombres`), plus le soleil et l'hémisphérique de l'ambiance.
- **AO cuite** : `GLTFLoader` la pose en `aoMap` (canal UV 1, `texture.channel = 1`) ; la garder **séparée** de
  la couleur, `aoMapIntensity` = 1. Dans three, l'AO n'atténue que la lumière indirecte (hémisphérique,
  environnement) : elle se voit peu sous un soleil fort, c'est accepté.
- Le toit violet vire à l'indigo de nuit : accepté.

**Chargement**
- **Décodeur meshopt** obligatoire : `GLTFLoader.setMeshoptDecoder(MeshoptDecoder)` (three
  `examples/jsm/libs/meshopt_decoder.module.js`) ; avec drei, `useGLTF(url, false, true)`.
- **CSP** : `script-src 'self' 'wasm-unsafe-eval'` (décodeur meshopt en WebAssembly ; transcodeur Basis plus
  tard) ; `worker-src 'self' blob:` le jour du KTX2.
- **KTX2, le jour venu** : `KTX2Loader.setTranscoderPath("/basis/")` avec les fichiers du transcodeur **copiés
  en local** depuis `node_modules/three/examples/jsm/libs/basis/` (aucun CDN), `detectSupport(renderer)`.

**Scène**
- Chaque GLB de pièce est posé **tel quel à l'origine** : **ne transformer aucune pièce** (position, rotation,
  échelle de la racine = identité ; toutes les pièces partagent l'origine de la maison). Ne jamais réécrire la
  position ni l'échelle des nœuds maillés (corrections de quantification, §9).
- Lire les **extras** dans `object.userData` (GLTFLoader) et les **noms** (`<pièce>__<rôle>`, inchangés par
  la normalisation de three : ni espace, ni point, ni deux-points).
- `maison.json` est la carte des zones : niveaux, emprises, caméra, escalier, trémie (P02 le lit tel quel).
- **Vue en coupe** (vue intérieure d'une zone R de niveau n) : masquer **tous les GLB de niveau > n et le toit**
  (en vue du rez-de-chaussée, tout l'étage est masqué) ; masquer les nœuds `userData.masquable === true` de
  **toutes les zones du niveau n** ; vue extérieure : tout visible. Sans mur intérieur, la vue d'une zone montre aussi
  les zones voisines du même niveau : c'est voulu (plateau ouvert) ; la caméra cadre R (`__camera_cible`,
  `cadrage_m`).
- **Lumières et plateau ouvert** : les lumières d'une zone éclairent tout le plateau (aucun mur ne les arrête).
  P05 compte les lumières **par niveau**, pas par zone, pour tenir le budget de lumières temps réel.
- **Caméra intérieure** : orthographique, position = `__camera_cible` + `vers_camera` × d, cadre de hauteur
  `cadrage_m` ; vue extérieure : orbite à 360°.
- **Zones de clic** : `mesh.visible = false`, gardées dans le lancer de rayons (le `Raycaster` de three ne teste
  pas `visible`), `userData.cliquable`.
- **Points de passage** : graphe des `__wp_*` par `userData.voisins` (et `zone_voisine` pour relier deux zones
  d'un même plateau) ; le personnage va au point de la zone montrée par la caméra.
- **Objets animés** : animer le nœud `__anim_*` lui-même, autour de son origine, axe `userData.axe_gltf` ;
  son échelle vaut 1.
- **Ancres** : poser un plan ou une texture (enseigne KEVIN HOUSE, titres) sur `__ancre_*`, face au lecteur
  = +Z local.

**Ambiances** (reprises de `labs/c09/src/ambiances.ts`, à régler en P05) :

| Ambiance | Fond / brouillard | Directionnelle | Hémisphérique (ciel / sol, intensité) | Ponctuelles |
|---|---|---|---|---|
| Jour | #9FD3F0, 20–34 | #FFF4E0 · 2,4 · (4, 9, 6) | #E3EEFF / #C9B48A · 1,5 | — |
| Crépuscule | #E9926B, 18–32 | #FF9A50 · 2,6 · (−3, 2,2, 7) | #9B7AB5 / #5A3B3A · 1,1 | — |
| Nuit | #141C3A, 18–30 | #9FB4FF · 0,6 · (−4, 7, 3) | #4A3F85 / #1A1C2A · 0,9 | 2 × #FFB060 · 1,2 · portée 3 |

Positions des lumières de `labs/c09` données pour un décor de 3 m : à rééchelonner à la maison (10 × 7 m) en P02.
Exposition 1,0 partout.
