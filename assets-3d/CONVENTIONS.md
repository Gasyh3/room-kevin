# Conventions — assets 3D de Kevin's Room

Règles de tous les assets 3D du projet, posées en A00 et passées en **version 2 en A00b** (2026-12-14 : trois
pièces indépendantes en coupe et une scène extérieure). **A01** (2026-12-14) : premier vrai salon (sol en lames,
plinthes, fenêtre et vitre). **A02** (2026-12-15) : gros meubles du salon (`lib/meubles.py`, `a02_salon.py`). **A02b** (2026-12-15) :
correctif d'A02 (palette sauge et crème, fauteuil à 0,35 m du vinyle, exception de passage nommée, pose assise,
lissage des chanfreins dans `maison.json`). **A03** (2026-12-16) : petits objets des hobbys du salon, ceux qu'on clique
(`lib/petits_objets.py`, `a03_salon.py` ; `a02_salon.py` sort de la chaîne). **A04** (2026-12-16) : fin du salon,
ce qui ne se clique pas (rideaux à deux états, tringle, affiches, plante, pochettes de face, boîtiers de jeux ;
`a04_salon.py` ; `a03_salon.py` sort de la chaîne). **A04b** (2026-12-21) : correctif d'A04 (fenêtre ouest du
salon agrandie à 2,6 × 1,9 m, allège 0,6, 6 carreaux ; bibliothèque poussée dans l'angle nord-ouest, à 5 cm du mur nord ; même script).
**A05** (2026-12-21) : silhouette et style du personnage, trois variantes de proportions (`lib/personnage.py`,
`a05_personnage.py`, §13), sans export ; **variante V2 retenue**, coiffure remplacée par un bonnet (A05b).
**A06** (2026-12-22) : modèle fini et matériaux de V2 (`a06_personnage.py`, §13), une carte de normales, premier
`export/personnage.glb` (sans squelette). **A07** (2026-12-22) : squelette, poids et poses (`a07_personnage.py`,
`lib/squelette.py`, `lib/controles_pose.py`, §13), short à entrejambe corrigé, `personnage.glb` skinné, sans animation. **A08** (2026-12-22) : sept animations et le manga tenu
(`a08_personnage.py`, `lib/animation.py`, `lib/manga.py`, `lib/controles_animation.py`, §13). **A09** (2026-12-22) : fauteuil glissé de 0,75 m vers le nord, pour ne plus
cacher le meuble vinyle à la caméra (mêmes scripts `a04_salon.py` et `a08_personnage.py`, `a09_masquage.py`). **A10** (2026-12-22) : vinyles dans les deux cases de
la colonne nord du meuble vinyle (mêmes scripts, atlas inchangé). **A11** (2026-12-22) : trois pochettes de face côte à côte sur le meuble vinyle, une face par nœud,
prête à recevoir une image (mêmes scripts).
**A12** (2026-12-26) : le bureau, deuxième pièce finie et meublée (`a12_bureau.py`, `a12_masquage.py`).
**A12b** (2026-12-28) : chaise du bureau à dossier bas, points `diplomes` et `competences` (même script `a12_bureau.py`, `a12b_controle.py`, `a12b_apercus.py`).
Elles s'appliquent à chaque script `aXX` et à
l'application (§12). Toute exception est écrite ici et dans `JOURNAL.md`. Les valeurs « à valider à l'œil »
sont signalées ; Kévin tranche.

## §1 Exécution

Blender **5.3** pour Windows, appelé depuis WSL, sans interface, depuis la **racine du dépôt** (les chemins passés
à Blender sont relatifs ; il voit le dépôt par `\\wsl.localhost\...`) :

```bash
"/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 --python assets-3d/scripts/a00b_test.py
"/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 --python assets-3d/scripts/a01_salon.py
"/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 --python assets-3d/scripts/a04_salon.py
```

Ordre de la chaîne : `a00b_test` (maquettes, encore utiles au bureau, à la chambre et à l'extérieur), puis
`a01_salon` (salon vide ; `comparaison.png` reprend `apercus/a00b/led_jour.png` ; depuis A02 son export brut va
dans `blend/a01_salon.glb`, non versionné), puis `a02_salon` (salon meublé : reprend la construction d'A01, pose
les meubles, produit `export/brut/salon.glb` ; aperçus dans `apercus/a02b/` depuis A02b, `comparaison.png` reprend
`apercus/a02/salon.png`, archive figée d'A02) — **depuis A03 remplacé par `a03_salon`** (salon meublé + petits
objets : reprend la construction d'A01 et d'A02, produit `export/brut/salon.glb`, aperçus dans `apercus/a03/`,
`comparaison.png` reprend `apercus/a02b/salon.png`, archive figée d'A02b ; `a02_salon.py` reste un module importé
et son `main()` s'arrête en erreur s'il est lancé seul) — **depuis A04 remplacé par `a04_salon`** (salon d'A03 +
rideaux, tringle, affiches, plante, pochettes de face, boîtiers de jeux ; produit `export/brut/salon.glb`, aperçus
dans `apercus/a04/`, `comparaison.png` reprend `apercus/a03/salon.png`, archive figée d'A03 ; `a03_salon.py` reste
un module importé et son `main()` s'arrête en erreur ; **depuis A04b**, même script, aperçus dans `apercus/a04b/`,
`comparaison.png` reprend `apercus/a04/salon.png`, archive figée d'A04), puis **`a05_personnage`** (A05 : trois
variantes du personnage, aucun export ; importe `export/brut/salon.glb` tel quel pour `salon.png`, donc après
`a04_salon`), puis **`a06_personnage`** (A06 : V2 finie, `export/brut/personnage.glb` ; relancé avec `-- --relire`
après l'optimisation et la vérification, pour comparer les deux GLB à la géométrie construite et rendre les aperçus
depuis `export/personnage.glb` ; **depuis A07, remplacé par `a07_personnage`**, même place et même `--relire`, aperçus dans
`apercus/a07/` ; `a06_personnage.py` reste un module importé et son `main()` s'arrête en erreur ; `apercus/a06/` est une
archive figée ; **depuis A08, remplacé par `a08_personnage`**, même place et même `--relire`, aperçus dans `apercus/a08/` ;
`a07_personnage.py` devient à son tour un module importé et `apercus/a07/` une archive figée), puis `a00c_apercus`.
**Depuis A09**, `a04_salon` et `a08_personnage -- --relire` écrivent dans `apercus/a09/` ; `apercus/a04b/`, `apercus/a05/` et `apercus/a08/`,
qui montrent le fauteuil à son ancienne place, sont des archives figées ; `a05_personnage`, qui n'exportait rien, sort de la chaîne (module
importé, `main()` en erreur). À la fin, `python3 scripts/a09_masquage.py` (Python pur, sans Blender) mesure ce que le fauteuil cache.
**Depuis A10**, les deux mêmes scripts écrivent dans `apercus/a10/` ; `apercus/a09/`, où ces deux cases sont vides, est une archive figée.
**Depuis A11**, ils écrivent dans `apercus/a11/` ; `apercus/a10/`, où les pochettes sont l'une derrière l'autre, est une archive figée. Les captures du
site `apercus/a11/site_*.png` ne viennent pas de la chaîne : `--zero` les garde.
**Depuis A12**, `a12_bureau`, après `a08_personnage`, écrit `export/brut/bureau.glb` et `apercus/a12/` ; `bureau` est vérifié après `personnage`
(mémoire de la scène bureau + personnage). À la fin, `python3 scripts/a12_masquage.py` (Python pur) contrôle les zones de clic du bureau.
**Depuis A12b**, `a12_bureau` écrit dans `apercus/a12b/` ; `apercus/a12/`, où la chaise a son dossier haut, est une archive figée. Après `a12_masquage.py`,
`python3 scripts/a12b_controle.py` (Python pur) mesure le personnage dans le bureau, puis `a12b_apercus` (Blender) rend le personnage assis et les variantes.
Le salon et le personnage gardent leurs scripts et leurs aperçus d'A11. `bureau_test` (maquette d'A00b) reste dans la chaîne.
**Valeurs figées (A04b)** : `a00b_test` et `a01_salon` sont des étapes archivées qui lisent encore la fenêtre du
salon (et `a01_salon` son wp `fenetre`) ; pour que leurs sorties restent identiques au bit près, leur `main()`
appelle `maison.figer("salon", "figees_avant_a04b")` : `maison.ouvertures` et `maison.points_de_passage` lisent alors
le bloc `pieces[salon].figees_avant_a04b` de `maison.json` (fenêtre centre 0, 2,0 × 1,4 m, allège 0,9 ; wp `fenetre`
(−2,2 ; 0)). Jamais à l'import (`a04_salon` importe `a01_salon` et lit les valeurs courantes). Règle pour la suite :
une valeur changée qu'une étape archivée lit encore passe sous une clé figée au nom explicite, jamais en dur.
**Valeurs figées (A06)** : même règle pour `a05_personnage`, dont le `main()` appelle
`personnage.figer("figees_avant_a06")` (bloc `personnage.figees_avant_a06` : seules les valeurs changées ; `null` =
clé absente avant A06). Ses aperçus et ses empreintes restent identiques au bit près. **A07** : `personnage.figees_avant_a07`
reconstruit le modèle d'A06 (empreinte `bf0d881442c6aca0`) pour `short_avant_apres.png`. **A07b** : dans
`salon.figees_avant_a04b.points_de_passage`, `null` = point absent à l'époque (`bibliotheque`) : `maison.points_de_passage` le
retire de la liste et des voisins, `a01_salon` garde son graphe. **A09** : le même bloc garde le wp `fauteuil` en (−0,93 ; −1,7).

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
  scripts/a00b_test.py a01_salon.py a04_salon.py …            un script par étape (versionnés ; a00_test.py,
                                                              socle v1, gardé mais retiré de la chaîne)
  scripts/lib/                                                bibliothèque commune (versionnée)
    outils.py  maison.py  coupe.py  meubles.py  petits_objets.py  materiaux.py  cuisson.py  pbr.py  palette.py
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
| `maison.py` | lecture de `maison.json` (version 2) : `pieces()`, `piece(nom)`, `elements(nom)`, `ouvertures(nom)`, `camera_piece(nom)`, `cadrage()`, `vers_camera()`, `exterieur()`, `controler(nom)` ; A01 : `etat(nom)`, `plinthes(nom)`, `menuiseries(nom)`, `points_de_passage(nom)`, `tailles_ao()`, `controler_finitions(nom)` ; A02 : `style_meubles()`, `meubles(nom)`, `boite_monde`, `place_guitare(nom)` ; A03 : `style_petits_objets()`, `petits_objets(nom)` ; seule source des dimensions des pièces et de l'extérieur ; sans Blender |
| `meubles.py` | (A02) gros meubles d'une pièce, réutilisable (salon, bureau, chambre) : description pure en pavés par type (`parties`, `parties_monde` : canapé, fauteuil, tapis, bibliothèque, meuble à cases, meuble bas ; proportions de `style_meubles.modeles`), contrôles chiffrés de l'implantation (`controler`, `passages`), construction Blender d'un nœud par meuble (`construire`), UV du tapis, zones de clic (`zones_clic`) |
| `petits_objets.py` | (A03) petits objets d'une pièce, réutilisable : description pure par type (guitare et support, téléviseur, console, manette, platine, vinyles et mangas rangés dans des cases ; proportions de `style_petits_objets.modeles`), atlas des tranches (`atlas`, `pixels_atlas`), nœuds (`noeuds`, `extras`), contrôles chiffrés sans Blender (`controler` : pose ± 1 mm, cases, aucun volume commun par séparation d'axes, wp et trajets à 0,3 m, accès, triangles, zones ; `visibilite`, `points_visibles` : lancer de rayons depuis la caméra), construction Blender (`construire`, `zones_clic`, `cuire_ao_commune`). A04 : types `tringle`, `rideaux` (morph target par `etats`), `affiche`, `plante`, `pochettes`, `jeux` ; supports `mur` et `tringle` ; `composition` (images abstraites générées) ; contrôles `masquage`, rideaux dans les deux états, distance au mur ; `construire` pose les shape keys et le lissage propre à chaque modèle (`lissage_deg`) |
| `sieges.py` | (A12b) place assise d'un siège tourné d'un angle quelconque, recul du personnage lu dans `personnage.glb`, variantes de la chaise ; sans Blender |
| `coupe.py` | (A01) construction commune aux pièces en coupe, déplacée d'`a00b_test.py` sans changement : dalle, murs en L percés, chanfreins, chapeau, LED et ses lumières, extras, cuisson et export (`cuire_et_exporter`, une taille d'AO par rôle, vitres masquées), aperçus (caméra de la pièce, lampes de la LED, silhouette, étiquettes) ; plus plinthes, menuiserie, vitres et image côte à côte |
| `materiaux.py` | sources sans add-on, textures répétables cuites (méthode C09), teinte vers une moyenne cible, cache, matériaux PBR (`pbr_materiau`, `materiau_emissif`, `materiau_vitre`, `avec_ao`) ; A01 : lames de bois procédurales (`sol_lames`, `lames_plan`, `lames_resume`) ; A02 : bois, tissu et tapis des meubles (`bois_meuble`, `tissu`, `reglage_tapis`), cartes au choix par matériau (`cartes`), images non carrées |
| `cuisson.py` | Cycles, UV répétées (`uv_repetees`) et uniques (`uv_uniques`), AO par objet (`ao_objets`, multi-matériaux) |
| `pbr.py` | numpy : couleurs, OKLab, teinte, réduction 2×, raccords, convention des normales |
| `palette.py` | couleurs du projet (hex sRGB) |
| `personnage.py`, `squelette.py`, `controles_pose.py` | (A05, A06, A07) modèle du personnage ; squelette, poids, poses ; contrôles d'une pose (§13) |
| `animation.py` | (A08) clips lus dans `maison.json` : `calculer(nom, repos, lot)` rend une pose par image (clés, ondes, marche ; pieds tenus au sol par IK), `ecrire_actions` |
| `manga.py` | (A08) livre tenu, fermé et ouvert, aux dimensions et couleurs d'un tome du salon |
| `controles_animation.py` | (A08) skinning numpy (`Peau`) et contrôles d'une image : pénétrations, triangles retournés, meubles, sol, manga, glissement |
| `export.py` | `glb(chemin, objets)` : export brut, une racine |
| `apercu.py` | rendu Eevee sans métadonnée, caméras ortho iso / dessus, cadrage automatique |
| `verification.py` | contrôle d'un GLB optimisé (§10) |
| `optimiser.sh` / `optimiser.mjs` | optimisation (§9) |

`c04_test.py` et `c09_test.py` gardent leur propre code (recopié et paramétré dans `lib/`, pas déplacé) : leurs
GLB restent identiques au bit près. Seul ajout dans `c04_test.py` : les métadonnées PNG coupées (§8).

## §3 Unités, axes, repère de chaque scène, conversion

- **1 unité = 1 m.** Blender : X vers l'**est**, Y vers le **nord**, Z vers le **haut**.
- **Un repère par scène** (version 2, A00b) : chaque pièce est une scène indépendante, avec son propre GLB et
  son propre repère, **origine au centre de son emprise utile, sol fini Z = 0**. Il n'y a plus de repère commun
  aux pièces : deux pièces ne sont jamais affichées ensemble. La scène extérieure a son propre repère (origine au
  centre du volume de la maison, sol Z = 0) ; l'île (phase 3) sera posée sous ce volume.
- Les objets de structure sont modélisés **dans le repère de leur scène**, transformation identité : chaque GLB
  se pose à l'origine, sans déplacement.
- Export glTF **+Y up** : glTF `x = X`, `y = Z`, `z = −Y`. Le nord (+Y Blender) est donc −z glTF / Three.js ;
  l'est reste +x ; le haut est +y.
- Empties orientés (lumières spot / zone, ancres, slots) : l'axe **−Y local** de Blender devient **+Z local** glTF
  = direction du regard ou de l'émission.
- **Caméra** : azimut et élévation au sens de `THREE.Spherical`, comme dans le projet 3D gestion : azimut θ
  autour de l'axe vertical, mesuré depuis **+z glTF (sud) vers +x glTF (est)** ; élévation e au-dessus de
  l'horizontale (angle polaire = 90° − e). Direction vers la caméra : glTF (cos e·sin θ, sin e, cos e·cos θ),
  Blender (cos e·sin θ, −cos e·cos θ, sin e). θ = 45°, e = 30° : caméra au **sud-est**, au-dessus, qui regarde
  vers le nord-ouest. Rotation Blender d'une caméra équivalente : (90° − e, 0, θ). `lib/maison.vers_camera`.
- Origine des objets : au sol, au centre de la base, sauf `__anim_*` (origine = pivot de l'animation).

## §4 Pièces en coupe et scène extérieure

**Source unique : `assets-3d/maison.json`** (version 2), lu par `lib/maison.py` (`pieces()`, `piece(nom)`,
`elements(nom)`, `ouvertures(nom)`, `camera_piece(nom)`, `exterieur()`, `controler(nom)`). Aucune dimension de
pièce ni de l'extérieur n'est écrite dans un script. La version 1 (maison à deux étages) reste dans l'historique
Git.

**Style « mur coupé »** (diorama, maison de poupée), commun aux trois pièces (`style_coupe`) :

| Élément | Valeur |
|---|---|
| Murs de fond | **nord et ouest seulement** ; pas de mur côté caméra (sud, est), rien au-dessus ; 0,3 m d'épaisseur, 2,8 m au-dessus du sol fini, **posés à l'extérieur de l'emprise utile** ; le mur nord prend l'angle nord-ouest, le mur ouest s'arrête contre lui (un seul maillage en L : angle fermé, sans trou ni chevauchement) |
| Chapeau | dessus des murs, 4 cm (compris dans les 2,8 m), brun foncé mat **#3B2A22**, nœud séparé `__chapeau` |
| Bande LED | 3 cm sous le chapeau, côté intérieur, sur les deux murs, saillie 1,2 cm ; émissive chaude **#FFA957 (≈ 2 700 K)**, force émissive de base 4, multipliée par un **facteur par ambiance** (`led_intensite` de la pièce : jour 0,1, crépuscule 0,6, nuit 1,0), nœud `__led` ; une lumière temps réel `__lumiere_led_<mur>` par mur (`led.lumiere` : zone, 6 nit, portée 6 m, inclinée de 60° vers le bas et l'intérieur) |
| Dalle | 0,2 m sous le sol fini, débord de 0,3 m sous les murs (nord, ouest), **coupée net au sud et à l'est** (bord de l'emprise) ; tranche sombre #5E5048 visible sur les bords coupés |
| Sol | dessus de la dalle. Pièce construite (A01) : **lames de bois** `sol_lames` (§6), teinte moyenne #A8754A, sens est-ouest, 20 rangs de 15 cm et 2 lames par rang (1,2 à 1,8 m) par répétition de 3 m, joints décalés d'au moins 0,3 m. Maquettes A00b : bois uni #A8754A |
| Plinthes | (A01) bois peint blanc cassé **#EEE9E0**, rugosité 0,6, 8 cm × 1,5 cm, au pied des deux murs de fond, fusionnées dans `__statique` ; seule l'arête haute côté pièce est chanfreinée (1 cm) ; la plinthe ouest s'arrête contre la plinthe nord |
| Fenêtres | (A04b) une ouverture peut avoir `traverses` : chaque battant est coupé par autant de traverses horizontales (`profil_traverse` 6 cm, profondeur du battant) en carreaux égaux, un quadrilatère de vitre par carreau ; salon : 2 traverses, 6 carreaux de 1,12 × 0,503 m. (A01) menuiserie dans le trou du mur : dormant affleurant la face intérieure (profils 6 cm, 7 cm de profondeur), deux battants (profils 6 cm, 5 cm de profondeur, retrait 1 cm), appui intérieur sous le dormant (3 cm d'épaisseur, débord de 4 cm dans la pièce), bois peint **#3B2A22**, rugosité 0,6, chanfrein 1 cm : nœud `__fenetre`. Vitre : un quadrilatère par battant, au milieu de son épaisseur, tourné vers la pièce, **#D6ECE8**, alpha 0,25, rugosité 0,05 : nœud `__vitre` |
| Arêtes | chanfrein de 1 cm (Bevel d'un segment) sur les arêtes visibles ; pas sur les arêtes posées (pied des murs, dessous du chapeau, dessous de la dalle) |
| Ouvertures | sur un mur de fond, décrites dans `maison.json` (mur, centre, largeur, hauteur, allège). **Validées par Kévin** (2026-12-14) : salon ouest, bureau nord, chambre ouest. Maquettes : trous sans menuiserie ; pièce construite : menuiserie et vitre (ligne Fenêtres) |

**Pièces** (1 caractère ≈ 0,25 m ; `#` = mur de fond, `=` = chapeau vu de dessus, `:` = LED, `.` = bord coupé
de la dalle, sans mur) :

```
SALON 6 x 7 m (emprise X -3..+3, Y -3.5..+3.5)          BUREAU 4,5 x 4,5 m (X -2.25..+2.25, Y -2.25..+2.25)
     ##########################                              ######[ fenêtre ]####
     #::::::::::::::::::::::::: Y=+3.5                       #:::::::::::::::::::  Y=+2.25
     #:                       .                              #:                 .  fenêtre_bureau : mur nord,
     #:                       .                              #:     BUREAU      .  centre X +0.6, 1.4 x 1.3 m,
  ]  #:        SALON          .   fenêtre_salon : mur        #:                 .  allège 1.0
  ]  #:                       .   ouest, centre Y 0,         #:                 .
  ]  #:                       .   2.0 x 1.4 m, allège 0.9    #. . . . . . . . . .  Y=-2.25
     #:                       .
     #:                       .                         CHAMBRE 5 x 5 m (X -2.5..+2.5, Y -2.5..+2.5)
     #:                       .                              ######################
     #:                       .                              #:::::::::::::::::::::  Y=+2.5
     #. . . . . . . . . . . . .  Y=-3.5                  ]   #:                    .  fenêtre_chambre : mur ouest,
    X=-3                    X=+3                         ]   #:      CHAMBRE       .  centre Y +0.5, 1.4 x 1.3 m,
                                  ^ caméra au sud-est        #:                    .  allège 0.9
                                 /  (+X, -Y), regarde        #. . . . . . . . . . .  Y=-2.5
                                    vers le nord-ouest
```

**Contrôles** (`maison.controler`, lignes `CONTROLE` du journal) : angle nord-ouest fermé, aucun chevauchement
entre dalle, murs, chapeaux et LED (volume commun nul), dalle sous les murs et coupée au sud et à l'est, chapeaux
posés sur les murs, LED sous le chapeau sur la face intérieure, ouvertures dans leur mur. Pièce construite (A01,
`maison.controler_finitions`) : plinthes au sol contre leur mur sans chevauchement (entre elles ni avec la dalle,
les murs, les chapeaux, les LED), menuiserie dans son trou (seul l'appui déborde dans la pièce) sans
chevauchement entre ses 13 pièces, jour des battants positif.

**Bureau (A12)**, repère de la pièce, m : bureau en L dans l'angle nord-ouest (`plan_ouest` 2,73 × 0,70, `plan_nord` 2,03 × 0,65, dessus à 0,74 ; même
clé `ensemble` que `caisson` : aucun passage exigé entre eux, volumes communs toujours contrôlés), `chaise` (−0,56 ; 0,58) face à l'ouest, **A12b : dossier bas (0,76 m), sans appui-tête** (1,24 m en A12), `pouf` Ø 0,64
(1,3 ; −0,75) face au sud, `tapis` rond Ø 1,9 (−0,5 ; 0,3). Diplômes au mur ouest (centres Y 0,06, 0,60, 1,14 ; bas à 1,42), panneau perforé et deux
étagères au mur nord, plantes en (1,75 ; 1,72) et (−1,85 ; −1,5). Points de passage : `apparition` (0 ; −1,4), `bureau` (−1,2 ; −0,2, regard ouest), `chaise`
et `pouf` (calculés, avec `assise` à 0,45 m) ; graphe `pouf` – `apparition` – `bureau` – `chaise`, **A12b : prolongé par
`diplomes`** (−1,195 ; 1,2, regard vers le milieu des trois diplômes, `rotation_deg` −60) **et `competences`** (−0,7 ; 1,245, regard nord). Un point debout devant une zone de clic
porte le nom de sa `cible`. Nouveaux types de meubles : `bureau_treteaux`,
`caisson_tiroirs`, `chaise_bureau`, `pouf`, `tapis_rond` ; un pavé peut être un cylindre (`cotes`) ou un pied incliné (`coins`), contrôlé par sa boîte.
Nouveau support de petit objet : `objet` (posé sur une étagère, le rehausseur ou le tapis de souris). Seconde bande LED sur les plinthes (`pieces[].led_basse`),
fusionnée dans `bureau__led` : même matériau, même `led_intensite`, aucune lumière `__lumiere_*` de plus. Le salon n'en a pas, ni la maquette `bureau_test`
(`figees_avant_a12`, `maison.figer`).

**État d'une pièce** (`maison.json`, `pieces[].etat`) : `"maquette"` (A00b : `<pièce>_test.glb`, sol uni, trous
sans menuiserie) ou `"construite"` (A01 et suivantes : `<pièce>.glb`, sol en lames, plinthes, fenêtres) ;
`etape` donne l'étape qui l'a construite. Salon : `"etape": "A01", "etat": "construite"` ; bureau :
`"A12"`, `"construite"` ; chambre : `"maquette"`. Les points de passage d'une pièce construite sont dans `maison.json` (`points_de_passage` : nom,
position (x, y) dans le repère de la pièce, voisins réciproques ; `apparition` obligatoire). Salon (A02) :
`apparition` (0 ; 0, inchangé), `fond` (−0,5 ; 2,4 : déplacé depuis −2,0 ; 2,5 pour desservir le coin télé),
`fenetre` (−2,2 ; 0 ; **A04b : (−2,2 ; 0,3)**, face au centre de la fenêtre agrandie), `fauteuil` (**A09 : (−0,93 ; −0,95)**, calculé : `devant_m` = 0,4 m
devant le bord avant du siège `assise`, sur l'axe de sa façade ; il suit donc le fauteuil ; Y −1,7 d'A02b à A08), `canape` (1,3 ; 1,85 : devant le canapé, sur le tapis) ; A03 : `sud_fauteuil` (−1,0 ; −2,6 :
contourne le fauteuil par le sud ; inchangé en A09 : le trajet droit passerait encore à moins de 0,3 m du fauteuil), `guitare` (−2,28 ; −3,02 : en face de la guitare, 0,322 m de son emprise),
`tele` (1,3 ; 2,6 : devant le meuble télé) ; A07b : `bibliotheque` (−2,309 ; 2,75 : face aux mangas, 0,321 m du
meuble) ; graphe apparition–{fond, fenetre, fauteuil, sud_fauteuil, bibliotheque}, fond–{canape, tele, bibliotheque},
fenetre–bibliotheque, canape–tele, sud_fauteuil–guitare. Un point de passage peut imposer un regard (A07b) :
`rotation_deg`, rotation Blender autour de z, 0 = face à −y (`bibliotheque` : −90, vers −X). Un point de passage peut déclarer `assise` (nom d'un siège de la pièce, A02b) : il porte alors la
pose assise (§5) ; salon : `fauteuil` → fauteuil, `canape` → canapé.

**Gros meubles** (A02, `maison.json` : `style_meubles` commun aux pièces, `pieces[].meubles` par pièce ; code
`lib/meubles.py`) :
- Chaque meuble : `nom`, `type` (`canape`, `fauteuil`, `tapis`, `bibliotheque`, `meuble_vinyle`, `meuble_tele`),
  `dimensions` (largeur, profondeur, hauteur), `position` (centre de l'emprise au sol, x, y), `rotation_deg`
  (multiple de 90° : 0 = façade au sud, 90 = à l'est, 180 = au nord, 270 = à l'ouest), `ao_px`, et selon le cas
  `assise`, `contre` (mur de fond touché, à `jeu_mur` = 2 cm de sa face intérieure, plinthe comprise),
  `zone_clic` (cible du volume de clic). Repère local d'un meuble : origine au sol au centre de l'emprise,
  largeur selon X, façade vers −Y local. Les proportions de chaque type sont dans `style_meubles.modeles`.
- Pieds posés sur un tapis : raccourcis de l'épaisseur du tapis (le meuble reste de niveau, rien ne traverse).
- Règles contrôlées (`meubles.controler`, lignes `MEUBLES` du journal, ERREUR au moindre écart) : emprise dans la
  pièce ; mur touché à `jeu_mur` ; **aucun volume commun** entre un pavé de meuble et la structure (dalle, murs,
  chapeaux, LED, plinthes, menuiserie) ni entre deux pavés ; **passage ≥ `passage_min` = 0,6 m** entre deux
  meubles (tapis exclus : on marche dessus), **sauf exception nommée** (A02b, `pieces[].exceptions_passage` :
  paire de meubles, décision, note ; le seuil ne baisse pas pour les autres ; l'exception doit servir, distance
  < `passage_min`, et sans contact) ; devant une fenêtre (bande de `profondeur_devant_fenetre` = 1 m),
  **rien de plus haut que l'allège, sauf exception nommée** (A09, `pieces[].exceptions_fenetre` : meuble, fenêtre, décision, note ;
  la règle ne baisse pas pour les autres ; l'exception doit servir) ; `place_guitare` libre **et atteignable** (A02b : grille des positions du
  personnage au pas `pas_controle_acces` = 5 cm, centres à `rayon_personnage` des meubles et de la place, dans
  l'emprise réduite du rayon ; positions reliées à `apparition` de proche en proche ; l'une d'elles à rayon + pas
  au plus de la place ; même calcul, pour information, vers les meubles cliquables) ; chaque point de passage et
  chaque trajet entre voisins à **`rayon_personnage` = 0,3 m** au moins de tout meuble (tapis exclus) ; point de
  passage assis devant son siège (côté façade, dans sa largeur).
- Salon (A02 ; A02b : fauteuil à 0,35 m du meuble vinyle, X −1,755, exception de passage fauteuil ↔ meuble
  vinyle, décision de Kévin, 2026-12-15 ; **A09 : fauteuil en (−1,755 ; −0,95)**, 0,75 m plus au nord, même écart au mur ouest,
  décision de Kévin, 2026-12-22 ; l'exception de passage sert toujours : il reste 0,35 m entre les deux, sur 0,275 m de long ;
  exception de fenêtre pour son dossier, 0,95 m contre 0,6 m d'allège) :

```
SALON meublé (X -3..+3, Y -3.5..+3.5 ; schéma d'A02, pas à l'échelle ; A04b : B et ] décalés au nord ; A09 : F et son wp 0,75 m au nord)     T = meuble télé, C = canapé (dos au sud),
     ##########################                                         t = tapis, B = bibliothèque,
     #                TTTTTTT   Y=+3.5                                  V = meuble vinyle, F = fauteuil,
     #            tttttttttt                                            g = place de la guitare (A03),
     #B           tttttttttt                                            o = points de passage
     #B      o    tttttttttt                                            fond (-0.5 ; 2.4), canape (1.3 ; 1.85),
     #B           tCCCCCCCCt                                            apparition (0 ; 0), fenetre (-2.2 ; 0),
  ]  #             CCCCCCCC
  ]  #  o           o
  ]  #
     #V
     #VFFF  o                                                         fauteuil (-0.93 ; -0.95) ; V-F : 0.35 m
     #VFFF                                                              (exception de passage)
     #g
     #. . . . . . . . . . . . .  Y=-3.5
```

**Petits objets** (A03, `maison.json` : `style_petits_objets` commun aux pièces, `pieces[].petits_objets` par
pièce ; code `lib/petits_objets.py`) :
- Chaque objet : `nom`, `type` (`guitare`, `tele`, `console`, `manette`, `platine`, `vinyles`, `mangas`),
  `support` (`sol` ; `meuble` + nom : posé sur le dessus ; `cases` + meuble : rangé dans des cases),
  `position` (x, y), `rotation_deg` (autour de Z, quelconque), `zone_clic`, et `noeuds` quand une partie est un
  nœud à part. Repère du nœud : origine sur son support (sol, dessus du meuble ; pour les cases, celle du meuble).
- Règles contrôlées (lignes `OBJETS` du journal, ERREUR au moindre écart) : posé sur son support à ± 1 mm
  (`tolerance_pose`), dans la pièce, dans sa case, la guitare dans `place_guitare` et sur le berceau de son
  support ; **aucun volume commun** (séparation d'axes sur les enveloppes convexes) avec la structure, les
  meubles et les autres objets ; objets au sol traités comme des meubles pour les wp et les trajets
  (`rayon_personnage` 0,3 m) ; accès au point le plus proche ; triangles ≤ `budget_triangles` = 3 000 ; zones
  sans chevauchement. Visibilité depuis la caméra (`VISIBILITE`, information).
- Salon : guitare électrique (1,0 m, corps #9B2335) sur support en A au sol, à 45°, inclinée de 15° en
  arrière, dans `place_guitare` ; téléviseur 1,12 × 0,65 m sur pied au centre du meuble télé, console **debout**
  (0,08 × 0,26 × 0,30 : à plat, 0,30 m ne tient pas à côté du pied), manette ; platine 0,45 × 0,36 × 0,12 sur
  le meuble vinyle, couvercle fermé ; vinyles en 14 blocs dans les quatre cases du meuble vinyle (7 blocs en colonne 0 jusqu'à A09) ;
  mangas en 8 séries dans les cases 2 et 3 de la bibliothèque (tranches blanches à bande de couleur, sans texte).
  Le quart sud-est reste vide.
- **Cases du meuble vinyle** : `[colonne, rangée]`, colonne 0 = sud (à gauche depuis la caméra), rangée 0 = en bas.
  **A10** : la colonne 1 (nord) n'a pas de région dans l'atlas, qui n'a plus la place pour les deux cases (il reste 138 px de
  large sur la première ligne ; il en faut 136 et, même sans le vide, 170). Chaque bloc relit les tranches d'un bloc de la case opposée en diagonale : `tranches` = `case`, `bloc`, `debut` (première
  pochette lue), `miroir` (de droite à gauche). ERREUR si le morceau sort du bloc source, ou si une case mélange blocs relus et
  blocs dessinés. Le flanc d'un bloc relu prend la couleur de sa tranche du bord (un texel de l'atlas), car un flanc est visible quand le vide est
  à sa gauche. `vide_avant_bloc` = place libre de la case mise avant ce bloc (sans lui, au bout). Une ligne `OBJETS` par case : blocs,
  pochettes, plus grand vide, retrait sur la façade et sur le fond.
- A04 : supports **`mur`** (`mur` = `ouest` ou `nord` ; `position` = [t le long du mur, z du bas] ; dos contre la
  face intérieure du mur à `decalage_mur` = 0,5 mm, façade −y local vers la pièce) et **`tringle`** (rideaux :
  repère de leur tringle) ; `etats` d'une pièce = autre forme des mêmes sommets (morph target) ; `convexes` = pièce
  non convexe découpée pour les contrôles (nappe des rideaux, feuilles). Types `tringle`, `rideaux`, `affiche`,
  `plante`, `pochettes`, `jeux`. Contrôles en plus : distance au mur (± 1 mm), rideaux **dans les deux états**
  (pans séparés, jeu ≥ `jeu_meubles_min` = 1 cm avec les meubles, couverture de la vitre), contacts entre
  pochettes, **masquage** des objets cliquables et des gros meubles par la plante depuis la caméra
  (≤ `controle.masquage_max` = 5 %), objets au sol à ≥ 0,3 m des wp et des trajets.
- Salon, A04b : **fenêtre ouest 2,6 × 1,9 m** (Y −1,0 … +1,6, Z 0,6 … 2,5 ; bord sud inchangé, elle ne grandit
  que vers le nord), deux traverses par battant (6 carreaux) ; **bibliothèque en (−2,805 ; 3,0)** (Y 2,55 … 3,45 :
  angle nord-ouest, 5 cm du mur nord, 2 cm du mur ouest ; décision de Kévin) avec ses mangas ; tringle (0,3 ; 2,65), 2,74 m, supports à ±1,25 ; rideaux à **11 plis** par pan et
  **0,36 m** empilés ouverts (densité d'A04 gardée sur des pans de 1,405 m) ; jeu de 20 mm avec le meuble vinyle comme
  en A04, 0,87 m avec la bibliothèque. Règle « devant une fenêtre, rien de plus haut que l'allège » : allège 0,6 m.
- Salon, A04 : tringle noire Ø 2 cm, axe 0,15 m au-dessus de la fenêtre et à 0,12 m du mur, deux supports ;
  rideaux de lin #BFAE8E (deux pans, 9 plis en volume (11 depuis A04b), de la tringle à 1 cm du sol ; ouverts : 0,30 m empilés de
  chaque côté ; fermés : moitié de la fenêtre + 8 cm de débord chacun, 5 cm de recouvrement) ; affiches 50 × 70
  dans un cadre noir de 2 cm au mur ouest (centre Y −1,95, bas 1,15 m) et au mur nord (centre X −1,2, bas
  1,20 m) ; plante basse au sud-est (2,45 ; −2,95) : pot de terre cuite Ø 0,28 × 0,25, feuillage opaque ;
  3 pochettes de 31,5 cm de face sur le meuble vinyle contre le mur ouest, au sud de la platine (zone
  `musique` ; **remplacées en A11**, ci-dessous) ; 5 boîtiers de jeux 13,5 × 19 × 1,4 cm dans la niche gauche du meuble télé (zone `jeux_video`).
  La plante est la seule chose posée dans le quart sud-est.
- **Salon, A11 : trois pochettes de face côte à côte** sur le meuble vinyle (décision de Kévin) : 31,5 × 31,5 cm, 1 cm d'écart, inclinées de 8°,
  arête haute contre le mur ouest ; Y −2,290 … −1,325, à 1 cm du bord sud du meuble. Rang 1 au sud = à gauche depuis la caméra. La troisième
  passe **derrière** la platine, qui ne bouge pas (17 mm entre les deux). Chaque face avant est un nœud à part (§5), sans texture ; le nœud
  `pochettes` garde les tranches et les dos. Contrôles bloquants en plus (`_pochettes_controles`) : écart entre voisines, rangs de gauche à droite
  à l'écran, aucune pochette devant une autre ni devant la platine. Une seule direction à contrôler : toutes les vues ont le même azimut et la
  même élévation. Pour information, part visible de chaque face : 95, 100 et 88 % (tête de la guitare devant le coin de la 1, socle de la
  platine devant le bas de la 3, dont 14 % de plus à travers le couvercle fumé).

**Caméra de chaque pièce** (`camera_interieure`, `maison.camera_piece`) : orthographique, azimut 45°, élévation
30°. `__camera_cible` au centre utile (x, y) ; sa hauteur est choisie pour centrer verticalement la pièce dans
l'image. `ortho_hauteur` (hauteur visible du cadre, m) = max(hauteur occupée, largeur occupée × 9/16) / (1 − 2 ×
0,08) : les huit coins de la dalle, des murs, des chapeaux et des LED, projetés sur les axes de l'image, tiennent
dans un écran 16:9 avec 8 % de marge de chaque côté.

**Scène extérieure** (`exterieur`, provisoire, **pas aux dimensions des pièces**) : volume simple de **8 × 6 m**
(X −4 → +4, Y −3 → +3 ; 6 × 5 m en A00b, agrandi à la demande de Kévin), murs en briques peintes **bleu clair
#B9DCF9** (A00c, `exterieur.mur` de `maison.json`, matériau `mur_briques_exterieur` : façades et pignons ; les
murs intérieurs des pièces gardent #E3DED6) de 5,6 m (deux étages de 2,8 m suggérés), toit à deux pans violet #6E4A9E à 35° (faîtage selon X à Z ≈ 7,70 m, débords 0,3 m,
épaisseur 0,12 m), sans intérieur, posé sur un sol plat provisoire défini par sa **marge** autour du volume (5 m
en X, 5,5 m en Y : 18 × 17 m). Fenêtres et porte : boîtes sombres en saillie de 2 cm sur la façade. L'ancre de
l'enseigne est centrée au-dessus de la porte (`enseigne.au_dessus_de`).

**Entrées** (`maison.exterieur`) : position = milieu de la fenêtre de la pièce, sur la face extérieure de la vitre ;
vue rapprochée azimut 45°, élévation 30°, `ortho_hauteur` **calculée** comme pour une pièce (§4 ci-dessus) sur la
fenêtre agrandie de `entree_vue.marge_autour_m` = 0,8 m de chaque côté dans le plan de la façade.

```
        X=-4                                     X=+4
 Y=+3    +-----------------------------------------+
         |                                         |
         |                                         |
         |                                         ]  fenêtre du bureau (est, centre Y 0, allège 1.0) -> entree_bureau
         |                                         ]
         |                                         |
         |                                         |
 Y=-3    +-----[fenêtre]--------------[porte]------+
              X -2.0                   X +2.0        fenêtre du salon (sud, allège 0.9) -> entree_salon
              + fenêtre de l'étage                   porte d'entrée, ancre de l'enseigne au-dessus (Z 2.75)
                (allège 3.7) -> entree_chambre
```

## §5 Nommage et contrat 3D ↔ application (version 2)

L'application lit les **noms** et les **extras** glTF (`export_extras=True`) ; elle ne devine rien.

- **Une scène par GLB** : `salon.glb`, `bureau.glb`, `chambre.glb`, `exterieur.glb` (`export/<scène>.glb`). En
  A00b : `salon_test.glb`, `bureau_test.glb`, `chambre_test.glb`, `exterieur_test.glb` (maquettes sans objet).
  **A01 : `salon.glb`** (vrai salon vide, sans zone de clic ; les maquettes restent produites). **A02 :
  `salon.glb` meublé** (mêmes nœuds qu'A01 + un nœud par meuble, 5 wp, 2 zones de clic). **A03 : + 10 nœuds de
  petits objets, 8 wp, 4 zones de clic. A04 : + 9 nœuds (19 nœuds de petits objets), dont un maillage à morph
target (`salon__rideaux`) ; mêmes wp, mêmes 4 zones de clic. A11 : + 3 nœuds (faces des pochettes ; 22 nœuds de petits objets). A04b : mêmes nœuds ; `__wp_fenetre` en (−2,2 ; 0,3)
(Blender), `__zone_clic_manga` suit la bibliothèque ; `__vitre` = 6 quadrilatères (un par carreau).**
- **Une collection par scène** : `PIECE_SALON`, `PIECE_BUREAU`, `PIECE_CHAMBRE`, `EXTERIEUR`. Collections de
  travail : `APERCU_<étape>`, `OUTILS_<étape>`, `CUISSON_*` (jamais exportées).
- Tous les nœuds s'appellent `<scène>__<rôle>` (snake_case, sans accent, uniques) :

| Nœud | Type | Extras | Règle |
|---|---|---|---|
| `<scène>__racine` | empty, **seule racine** | `piece`, `scene` (nom de la scène), `maison_version` (= 2), `emprise` (`{x: [x0, x1], y: [y0, y1]}`, mètres, repère Blender de la scène) ; `type` facultatif (`test`) | à l'origine, identité ; parent de tout le reste |
| `<pièce>__statique` | maillage | — | **fusionnés** : dalle (dessus en bois = sol fini, tranche sombre) et les deux murs de fond, percés de leurs ouvertures ; pièce construite : + plinthes. Extérieur : murs, pignons, toit, fenêtres, porte et sol provisoire |
| `<pièce>__fenetre` | maillage | — | (A01) **menuiserie** de toutes les fenêtres de la pièce (dormant, battants, appui), **fusionnée**, matériau **opaque** `MAT_menuiserie__<pièce>_fenetre`, AO propre (256 px) |
| `<pièce>__vitre` | maillage | `vitre` = true | (A01) vitres de toutes les fenêtres (un quadrilatère par battant ; A04b : par carreau quand la fenêtre a des traverses), **à part** : matériau `MAT_vitre` **alpha blend** (`alphaMode` BLEND, alpha < 1), clair, rugosité faible, une face (tournée vers la pièce) ; **pas d'AO, jamais cuite, pas de `KHR_materials_transmission`** ; masquée pendant la cuisson des AO (n'occulte rien). L'application : `castShadow = false`, `depthWrite = false` (rendu transparent de three) |
| `<pièce>__chapeau` | maillage | — | dessus des murs de fond, nœud séparé (matériau sombre mat) |
| `<pièce>__<meuble>` | maillage | `meuble` = true, `type`, `dimensions` ([l, p, h] en m) | (A02) **un nœud par gros meuble**, nom = `nom` du meuble dans `maison.json` (`salon__canape`, `__fauteuil`, `__tapis`, `__bibliotheque`, `__meuble_vinyle`, `__meuble_tele`) ; pavés fusionnés ; **origine au sol au centre de l'emprise**, translation et rotation (autour de +y glTF) = `position`, `rotation_deg` (avant quantification) ; matériaux opaques, **AO propre** (`ao_px`) sur TEXCOORD_1 |
| `<pièce>__<nœud de petit objet>` | maillage | `petit_objet` = true, `objet`, `type` (`<type>` ou `<type>_<partie>`), `dimensions` ([l, p, h] du nœud dans son repère), `support` (`sol`, `meuble:<nom>`, `cases:<nom>`), `zone_clic` | (A03) un nœud par objet, **plus un nœud par partie qui doit être à part** : `salon__guitare`, `__support_guitare` (masqué en grande partie par la guitare, à part pour une éventuelle animation de la guitare seule), `__tele`, `__ecran` (dalle), `__console`, `__manette`, `__platine`, `__platine_couvercle` (transparent), `__vinyles`, `__mangas` (tous les tomes en un nœud : on clique la série, pas un tome). Origine sur le support, translation et rotation (autour de +y glTF) = `maison.json` ; matériaux opaques avec l'**AO commune** sur TEXCOORD_1 |
| `<pièce>__ecran` | maillage (un quadrilatère) | en plus : `ecran` = true, `eteint` = true, `largeur_m`, `hauteur_m`, `ratio` (`16:9`), `diagonale_pouces`, `normale_gltf`, `uv` | (A03) dalle du téléviseur, **à part** pour que l'application y plaque une image ou une vidéo (P03) : **TEXCOORD_0 de 0 à 1** (u de gauche à droite vu de face ; glTF : v = 0 en haut), matériau `MAT_ecran` noir brillant, **pas d'émissif, pas d'AO, pas de TEXCOORD_1** ; décalée de 0,5 mm devant le cadre |
| `<pièce>__platine_couvercle` | maillage | en plus : `vitre` = true | (A03) couvercle fumé : alpha blend comme une vitre (pas d'AO, pas de TEXCOORD_1) ; l'application le traite comme `__vitre` |
| `<pièce>__rideaux` | maillage à **morph target** | en plus : `rideau` = true, `etat_defaut` = `ouvert`, `morph` = `ferme`, `jour` = `ouvert`, `nuit` = `ferme` ; `support` = `tringle:tringle` | (A04) deux pans de lin, **forme de base = ouverts**, une cible de morph **`ferme`** (POSITION et NORMAL, `targetNames` = [`ferme`] dans les extras du maillage), **poids par défaut 0** ; opaque, **sans AO** (forme qui change), sans TEXCOORD_1 ; l'application passe le poids de 0 à 1 (P05, aucune animation dans le GLB) |
| `<pièce>__tringle` | maillage | comme les petits objets, `support` = `mur:ouest` | (A04) tringle et supports, **sans morph**, AO commune |
| `<pièce>__affiche_ouest`, `__affiche_nord` | maillage | comme les petits objets, en plus `image_noeud` ; `support` = `mur:<mur>` | (A04) cadre noir (4 baguettes sans face arrière), AO commune ; origine sur le mur au milieu du bas du cadre |
| `<pièce>__affiche_ouest_image`, `__affiche_nord_image` | maillage (un quadrilatère) | en plus : `affiche` = true, `largeur_m`, `hauteur_m`, `ratio` (`5:7`), `image_px`, `image` (`salon_<affiche>`), `normale_gltf`, `uv` | (A04) image **à part**, comme la dalle de l'écran : **TEXCOORD_0 de 0 à 1**, opaque, **pas d'AO, pas de TEXCOORD_1** ; texture provisoire (composition abstraite générée, 360 × 504) que l'application remplace (P04) ; 5 mm derrière la face du cadre |
| `<pièce>__plante`, `__pochettes`, `__jeux` | maillage | comme les petits objets | (A04) plante (pas de zone : déco) ; pochettes de face (`zone_clic` = `musique`) ; boîtiers de jeux (`zone_clic` = `jeux_video`) ; AO commune |
| `<pièce>__pochettes` | maillage | en plus : `image_noeuds` (les trois faces, dans l'ordre des rangs) | (A11) tranches et dos des trois pochettes, **sans face avant** ; AO commune |
| `<pièce>__pochette_1_image`, `_2_image`, `_3_image` | maillage (un quadrilatère) | en plus : `pochette` = true, **`rang`** (1, 2, 3 de gauche à droite depuis la caméra), `largeur_m`, `hauteur_m`, `ratio` (`1:1`), `normale_gltf`, `uv` ; `zone_clic` = `musique` | (A11) face avant **à part**, comme l'image d'une affiche : **TEXCOORD_0 de 0 à 1** sur toute la face, opaque, **pas d'AO, pas de TEXCOORD_1**. Différence avec les affiches : **aucune texture livrée**, matériau `MAT_<pièce>_pochette_<rang>_image` d'un gris chaud neutre, **propre à chaque face** (trois teintes différentes : l'optimisation fusionne les matériaux identiques) ; l'application y pose l'image (P04b) |
| `<pièce>__led` | maillage | `led` = true, `led_intensite` (`{"jour": 0.1, "crepuscule": 0.6, "nuit": 1.0}` : facteur par ambiance, dans [0, 1]), `couleur`, `temperature_k`, `intensite` (force émissive de base) | bande LED, matériau **émissif** (`emissiveFactor`, `KHR_materials_emissive_strength` = `intensite`) ; l'application règle `emissiveIntensity` = `intensite` × `led_intensite[ambiance]` |
| `<scène>__camera_cible` | empty | `azimut_deg`, `elevation_deg`, `ortho_hauteur`, `vers_camera` (glTF, information) | point visé ; caméra orthographique (§3, §4) |
| `<pièce>__wp_apparition` | empty | `wp` = `apparition`, `voisins` | **obligatoire** : le personnage apparaît ici dans la pièce affichée |
| `<pièce>__wp_<nom>` | empty | `wp` = `<nom>`, `voisins` (liste de `wp`) ; A02b : `assise` si le point sert à s'asseoir ; A07b : `regard` (direction glTF unitaire) et `rotation_y_deg` (même convention que dans `assise`) si le point impose un regard (`salon__wp_bibliotheque` : [−1, 0, 0], 270°) | autres points de passage, au sol ; avec `assise`, le personnage marche jusqu'au point puis prend la **pose assise** (schéma ci-dessous) |
| `<pièce>__lumiere_<nom>` | empty | `type` (`point` / `spot` / `zone`), `couleur` (#RRGGBB), `puissance`, `unite` (`cd`, ou `nit` pour `zone`), `portee_m`, `ombres` ; zone : `largeur_m`, `hauteur_m` ; LED : `led` = true, `led_intensite` (même facteur par ambiance que `__led`) | **l'application crée la lumière** (LED : `intensity` = `puissance` × `led_intensite[ambiance]`) ; spot et zone éclairent selon +Z local glTF. `__lumiere_led_nord`, `__lumiere_led_ouest` : une par mur, au milieu de la bande, tournées vers le bas (60°) et l'intérieur |
| `<pièce>__zone_clic[_<nom>]` | maillage simple, **sans matériau** | `cliquable` = true, `cible` (A02 : + `meuble`) | volume de clic ; jamais dessiné, jamais cuit. A02 : boîte englobante du meuble agrandie de `marge_zone_clic` (3 cm) : `salon__zone_clic_manga` (bibliothèque, `cible` = `manga`) et `salon__zone_clic_musique` (meuble vinyle, `cible` = `musique`) ; **valeurs de `cible` validées par Kévin (A02b, 2026-12-15)**. A03 : extra `objets` (nœuds englobés) ; boîte = union du meuble et des petits objets qui déclarent la même cible, + 3 cm : `manga` (bibliothèque + mangas), `musique` (meuble vinyle + platine, couvercle, vinyles), **`guitare`** (`salon__zone_clic_guitare` : guitare + support) et **`jeux_video`** (`salon__zone_clic_jeux_video` : téléviseur, dalle, console, manette ; le meuble télé n'en fait pas partie) ; aucune ne chevauche une autre |
| `<scène>__ancre_<nom>` | empty | `ancre` = `<nom>` (+ `texte` facultatif) | point d'accroche ; **aucun texte 3D** ; +Z local glTF = sens de lecture |
| `<pièce>__slot_NN` | empty | `pose` | emplacement du personnage ; +Z local glTF = regard |
| `<pièce>__anim_<nom>` | maillage, **sans enfant** | `anim`, `axe_gltf`, `amplitude_deg` ou `amplitude_m`, `pivot` | origine = pivot ; échelle 1 ; positions en float32 (§9) |
| `exterieur__entree_<pièce>` | empty | `piece`, `ouverture`, `azimut_deg`, `elevation_deg`, `ortho_hauteur` | point de la maison (milieu de la fenêtre de la pièce) vers lequel la caméra glisse avant le fondu ; extras = vue rapprochée (`ortho_hauteur` calculée, §4). Un par pièce |
| `exterieur__ancre_enseigne` | empty | `ancre` = `enseigne`, `texte` = `KEVIN HOUSE` | centrée au-dessus de la porte ; texte posé par l'application |

**Pose assise** (A02b, extra `assise` d'un `__wp_<nom>` ; contrôlée par `verification.py`, `--assises`) : tout est
**tiré du siège dans `maison.json`** (`maison.pose_assise`, `extras_assise` : dimensions, `assise`, position,
rotation du meuble, `dossier_ep` et `coussin_dossier_ep` de son modèle), rien n'est écrit à la main :

```
"assise": {
  "meuble": "fauteuil",          nom du siège (nœud <pièce>__fauteuil)
  "hauteur_m": 0.45,             dessus des coussins d'assise (= `assise` du meuble)
  "point": [-1.59, 0.45, 0.95],  point d'assise, repère glTF de la scène (la racine est l'identité) : milieu de la
                                 largeur du siège, milieu de l'assise libre (de l'avant du siège aux coussins de
                                 dossier), à hauteur_m ; le bassin du personnage s'y pose
  "regard": [1, 0, 0],           direction du regard assis (glTF, horizontale, unitaire) = façade du siège
  "rotation_y_deg": 90           rotation autour de +y glTF qui amène +z local (regard du personnage, comme
                                 `__slot_*`) sur `regard` : sin = regard.x, cos = regard.z
}
```

Salon : `__wp_fauteuil` → point (−1,59 ; 0,45 ; 0,95) (z 1,7 avant A09), regard +x glTF (est), 90° ; `__wp_canape` → point (1,3 ; 0,45 ;
−0,98), regard −z glTF (nord), 180°. Contrôles : extras = calcul de `maison.json` (1e-4), regard horizontal unitaire
et cohérent avec `rotation_y_deg`, point dans l'emprise du siège à sa hauteur d'assise, point de passage devant le
siège (côté regard) ; aucun autre nœud ne porte `assise`. Le canapé n'a qu'**un** point d'assise (au milieu) ;
plusieurs places viendront si besoin.

**Bureau (A12)** : zones `bureau__zone_clic_projets` (deux écrans, tour), `_diplomes` (trois cadres), `_competences` (panneau perforé), sans pixel commun à
la caméra. Dalles `bureau__ecran_1` (gauche vu de la chaise) et `bureau__ecran_2` : mêmes extras que `salon__ecran`, UV 0–1, un matériau chacune, mais **allumées** :
`eteint` = false, image abstraite en `emissiveTexture` sur une base presque noire, extras `image` et `image_px`.
Images des diplômes `bureau__diplome_<rang>_image` : extras des affiches (`affiche`, `image_px`, `ratio` 420:297…) plus `diplome` et `rang` (1 = sud, à gauche
à l'écran). `bureau__tour_pc_vitre` : extra `vitre`. A12b : `bureau__wp_diplomes` et `bureau__wp_competences` portent `regard` et `rotation_y_deg`. Aucun `__anim_`, aucun morph target.

**Supprimés en version 2** : murs à masquer côté caméra (`__mur_<côté>` et leur extra), surface du dessus de la
pièce, numéro d'étage de la racine, `cadrage_m` (remplacé par `ortho_hauteur`), points de passage entre étages,
scène du toit.

Matériaux : `MAT_<matériau>` ; avec l'AO d'un objet : `MAT_<matériau>__<rôle de l'objet>`. Images :
`<matériau>_<carte>` (`mur_briques_couleur`…), AO : `<scène>_<rôle>_ao`. AO cuite sur `__statique` et
`__chapeau` (et `__fenetre` depuis A01, chaque meuble depuis A02 : `<scène>_<meuble>_ao` ; petits objets depuis A03 : une
image commune `<scène>_petits_objets_ao`, matériaux `MAT_<matériau>__<scène>_petits_objets`) ; pas d'AO sur la LED (émissive, pas de couche UV) ni sur la vitre (transparente,
pas de couche UV).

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
  Procédural maison en numpy (`sol_lames`) : bruits filtrés dans le domaine des fréquences sur la grille de la
  répétition (FFT : périodiques par construction), calepinage en nombre entier de rangs et de lames.
- Matériaux sans texture (chapeau, dalle, plinthes, menuiserie) : couleur et rugosité unies de `maison.json`, AO
  de l'objet seulement. **Vitre** : alpha blend, jamais d'AO (§5).

**Matériaux du décor** (`materiaux.REGLAGES`, sources dans `sources/materiaux/`, licences dans `LICENCES.md`) :

| Nom | Source | Cuisson | Teinte (moyenne visée, mesurée) |
|---|---|---|---|
| `mur_briques` | `mur_briques_peintes` (procédural) | 3 passes Cycles ; briques ≈ 22,1 × 6,5 cm, joint ≈ 1,0 cm, 13 × 40 par répétition de 3 m, joints en creux | **#E3DED6** blanc cassé (source #CCC0B1) — **à valider à l'œil** |
| `mur_briques_exterieur` | **variante** de `mur_briques` (A00c) : même source, même cuisson, cartes relues dans `blend/textures/mur_briques/` | aucune : normale, rugosité, hauteur et mortier recopiés ; couleur = `mur_briques_couleur_source` teintée | **#B9DCF9** bleu clair (`maison.json`, `exterieur.mur.couleur`), murs extérieurs seulement : #BDE0FE demandé, clarté OKLab × 0,985 (décision de Kévin, 2026-12-15) car #BDE0FE écrêtait 50,5 % des pixels ; 0,2 % écrêtés |
| `toit_tuiles` | `toit_tuiles_terre_cuite` (images 2K) | réduction 2K → 1K exacte | **#6E4A9E** violet (source #DD7048) |
| `sol_lames` | **procédural maison** (A01, numpy, aucune source : `LICENCES.md`) | calcul en 2048 px puis moyennes 2 × 2 ; calepinage par répétition de 3 m : 20 rangs de 15 cm (décision de Kévin, 2026-12-14 : 3 / 0,15 = 20 rangs exacts ; la largeur est toujours arrondie à un nombre entier de rangs), 2 lames par rang (1,2 à 1,8 m ; 2,4 m demandés, impossible avec 2 lames sur 3 m ; répétition de 3 m gardée par décision de Kévin, 2026-12-14), joints de bout décalés ≥ 0,3 m d'un rang à l'autre, rangs décalés d'une demi-largeur (bord de texture au milieu d'une lame) ; clarté ± 8 % par lame, fil, veines et taches (bruits gaussiens anisotropes filtrés par FFT : périodiques par construction) ; joints de 3 mm plus sombres et en creux de 1 mm, bords arrondis sur 4 mm (0,5 mm de chute : un arrondi plus fin ne survit pas au WebP, voir le rapport A01) ; normale OpenGL tirée de la hauteur ; rugosité 0,55 ± fil, 0,85 dans les joints ; fil gardé tel quel, à revoir en finition après A02 (Kévin, 2026-12-14) | **#A8754A** (source #A7744A) |

| `bois_meuble` | **procédural maison** (A02, numpy, aucune source) | même dessin que `sol_lames` (fil, veines, taches : bruits FFT périodiques) **sans joints** ; répétition **1,5 m en 512 px** (341,3 px/m, même densité) ; **couleur seule** (rugosité 0,5 constante, pas de normale : le relief du fil est invisible à la distance de jeu et coûterait 1,4 Mo) | **#5E3F2B** noyer moyen, famille du sol (#A8754A) en plus foncé (clarté OKLab 0,40 contre 0,61) |
| `tissu` | **procédural maison** (A02) | chiné fin, fils irréguliers de chaîne et de trame, nuages doux, bouclettes de 5 mm en relief (0,6 mm) ; 1,5 m en 512 px ; **couleur + normale OpenGL**, rugosité 0,9 constante | **#5F7A55** vert sauge (canapé, fauteuil ; A02b, décision de Kévin, palette sauge et crème : #556B4D « Olive Sage » au 1er passage, éclairci pour garder sa couleur la nuit sous la LED ; #A9563A terre cuite en A02) |
| `tapis_<pièce>` | **procédural maison** (A02), `materiaux.reglage_tapis` | **image unique** couvrant le dessus du tapis (UV propres, pas de répétition), 341,3 px/m arrondis au multiple de 4 px (salon : 820 × 580 px pour 2,4 × 1,7 m) : bord 12 cm **#3F5039** (olive foncé, suite d'A02b ; #556B4D au 1er passage, confondu avec le tissu), filet 2,5 cm à 4 cm du bord et treillis de 4 × 2 losanges **#6F8464** (Moss Sage), champ **#E6D7B9** (Warm Cream) (A02b, décision de Kévin ; A02 : bord #2C4152, champ #3F5F73, motif #E3D5BA) (traits de 2,5 cm, en creux de 1,5 mm), laine chinée, abrash ; **couleur + normale OpenGL**, rugosité 0,95 constante ; pas de teinte calée (couleurs dessinées directement en OKLab) | moyenne #C5BEA2 (linéaire, après WebP ; A02 : #4E6674 en sRGB) |
| `petits_objets_atlas` | **procédural maison** (A03, numpy, `pixels_atlas`) | atlas 512² des tranches : mangas (un tome par bande, fond blanc #EEEAE2 ou couleur de la série, bande et pastille de la couleur de la série, trait de séparation, sans texte), pochettes de vinyles (groupes de 1 à 3 pochettes désaturées), pastilles unies (pages, couvertures, carton) ; A10 : régions des vinyles relues par les cases de la colonne nord, image inchangée ; graines de `maison.json` ; rugosité 0,7 | couleurs de `pieces[].petits_objets` |
| `petits_objets_atlas` (A04) | **procédural maison** (`pixels_atlas`, `composition`) | toujours 512² (occupé 502 px) : + tranches des boîtiers de jeux (couleur unie par boîtier, bandeau #EEEAE2 en haut, trait), + 3 faces de pochettes posées de face (120 px chacune, `densite_faces_px_m` 380 : à 500 px/m il aurait fallu 512 × 1024, + 1,4 Mo), compositions abstraites sans texte | couleurs de `pieces[].petits_objets` |
| `petits_objets_atlas` (A11) | **procédural maison** | toujours 512² (occupé 381 px au lieu de 502) : les 3 faces de pochettes n'y sont plus ; tranches des vinyles et des mangas à la même place | couleurs de `pieces[].petits_objets` |
| faces des pochettes (A11) | `couleurs_faces` de l'objet `pochettes` | aucune texture | #B3ADA3, #A19B92, #8F8A82, rugosité 0,7, sans AO |
| `salon_affiche_ouest`, `salon_affiche_nord` (A04) | **procédural maison** (`petits_objets.composition`, numpy, sur-échantillonnage 4 × 4) | 360 × 504 (5:7), une par affiche, styles « cercles » et « bandes », graines 411 et 412 ; **provisoires**, remplacées par l'application (P04) ; rugosité 0,7, sans AO | `pieces[].petits_objets[].composition`, `style_petits_objets.composition` |
| aplats A04 | couleurs de `style_petits_objets.materiaux` | lin #BFAE8E (rugosité 0,92, sans AO), terre cuite #B8553A, terreau #3B2B22, feuille #3E8A3A, feuille claire #5AA048 | — |
| aplats des petits objets | `style_petits_objets.materiaux` | aucune | noir mat, satiné, cadre, plastique, gris clair, alu (métal 0), **rouge guitare #9B2335**, blanc cassé (plaque), érable, touche, disque, étiquette ; `MAT_ecran` #060608 rugosité 0,06 ; couvercle #2A2C30 alpha 0,35 |
| `MAT_livre_<i>` | couleurs unies (`style_meubles.materiaux.livres`) | aucune | #7A2E2E, #2F4F6F, #C9A227, #3D5A3D, #D8CFC0, #5A4A6A |

**Lissage des chanfreins des meubles** (A02b, `style_meubles.modeles.lissage`, sorti du code sans changer le
rendu : `salon.glb` identique au bit près) : `chanfrein_deg` = 30° pour les pavés à chanfrein droit d'un segment
(bois, socle des sièges, tapis : les faces du chanfrein à 45° restent vives), `coussin_deg` = 50° pour les pavés
arrondis en tissu (coussins, accoudoirs, dossier : les segments du Bevel sont lissés), `limite_biseau_deg` = 30°
(limite d'angle du Bevel). L'écart de 3 mm entre deux blocs de livres est `modeles.bibliotheque.livres.ecart`.

**Matériaux des meubles** (A02) : un matériau peut n'exporter qu'une partie des cartes (`cartes` dans
`REGLAGES`) ; une rugosité **constante** évite l'image « ORM » par objet que l'exporteur fabrique quand une carte
de rugosité et une AO se rencontrent (§6 plus haut) : chaque meuble garde ainsi sa petite AO à part. Les
textures des meubles sont communes à tous les meubles de la pièce (une seule image `bois_meuble_couleur`,
`tissu_couleur`, `tissu_normale` par GLB).

**Teinte** (`materiaux.teinter`, `pbr.teinter_vers`) : en OKLab, clarté multipliée (contrastes relatifs gardés),
écarts de chroma tournés et mis à l'échelle, calage itératif sur la **moyenne linéaire** (= dernier mip de
mipmap du GPU). Contrôles bloquants : corrélation des clartés ≥ 0,98, contraste des joints à ± 0,05, ≤ 1 % de
pixels écrêtés. Une teinte très claire et saturée (un canal près de 255) écrête vite : mesurer avant de la fixer
(A00c : #BDE0FE, bleu à 254/255, écrêtait 50,5 % des pixels).

**Variante** (A00c) : un matériau qui ne diffère d'un autre que par la teinte déclare `variante_de` dans
`REGLAGES` ; ses cartes non teintées sont relues dans le cache de sa base (cuite d'abord si besoin, jamais deux
fois), et sa clé de cache contient celle de sa base. Ses images portent son propre nom
(`mur_briques_exterieur_<carte>`).

**Bureau (A12)** : `bois_clair` (dessin de `bois_meuble`, autre graine, #CF9A62), `tissu` du salon, `tapis_bureau` (image carrée 648 px, bord anthracite, centre crème), aplats
`metal_noir`, `laque_blanche`, `tissu_chaise`, `bois_latte` ; fonds d'écran 512 × 288 px générés ; face du panneau perforé 420 × 308 px et images de diplômes 396 × 280 px générées. `led_tour` est émissif (0,8, sans
`KHR_materials_emissive_strength`) : ventilateurs de la tour visibles la nuit, sans lumière ajoutée ; même principe pour `abat_jour` (0,9) et les écrans (1,0).

**Cache** : `blend/textures/<matériau>/` (PNG finaux + `cle.txt`). Clé = SHA-256 de la source (aucune pour un
procédural maison), des réglages, du code de `materiaux.py`, `pbr.py`, `cuisson.py` et de la version de Blender ;
toute modification relance la cuisson (≈ 4 min pour le mur, ≈ 6 s pour les lames). Recuisson du mur après les
ajouts d'A01 : PNG identiques au bit près à ceux d'avant (cuisson déterministe). Les images sont toujours relues depuis le PNG du cache : l'export est identique,
qu'on ait cuit ou lu.

## §7 Budgets (provisoires, revus quand KTX2 sera testé)

Budgets **par scène** (inchangés depuis A00 ; une scène = une pièce ou l'extérieur) :

| Quoi | Budget | A02b salon (meublé) | A01 salon (fini, vide) | A00b salon / bureau / chambre (maquettes) | Extérieur (A00c, murs bleus) |
|---|---|---|---|---|---|
| Structure (statique + chapeau + led + fenetre + vitre) | ≤ 3 000 triangles | **A04b : 1 008** (fenetre 748, vitre 12 : traverses et 6 carreaux) ; 824 jusqu'à A04 | 824 (172 + 56 + 20 + 572 + 4) | 216 / 216 / 216 | 164 |
| Gros meubles (A02) | **≤ 4 000 triangles** par pièce (`style_meubles.budget_triangles`, proposé en A02, **validé par Kévin en A02b, 2026-12-15**) | **3 316** (inchangé en A02b) (canapé 1 192, fauteuil 760, bibliothèque 504, meuble télé 496, meuble vinyle 320, tapis 44) | — | — | — |
| GLB optimisé | ≤ 1,5 Mo | **A11 : 817 440 o** (brut 7 527 164 o) ; **A04b : 813 176 o** (brut 7 520 108 o) ; A04 : 807 444 o (brut 7 502 052 o) ; A03 : 755 388 o (brut 7 364 928 o) ; A02b : 677 076 o ; 1er passage d'A02b : 673 600 o (brut 7 115 100 o ; A02 : 658 996 o, la nouvelle palette se compresse un peu moins) | 282 600 o (brut 3 884 684 o) | 185 616 / 187 016 / 186 664 o | 367 364 o (8 × 6 m ; 365 460 o avant A00c) |
| Mémoire graphique des textures | **calculée et notée**, cible ≤ 64 Mo en WebP | **A04b : 58,0 Mo** (inchangée : mêmes images, mêmes tailles) ; A04 : 58,0 Mo (+ 2 images d'affiches 360 × 504, 0,97 Mo chacune ; atlas toujours 512²) ; A03 : 56,1 Mo (+ AO commune et atlas des petits objets, 512² chacun, 2 × 1,40 Mo) ; A02b : 53,3 Mo (structure 39,8 + meubles 13,5 ; inchangée en A02b) | 39,8 Mo (7 images 1024² + 2 AO 256²) | 28,0 Mo chacune (5 images 1024²) | 39,1 Mo (7 images, inchangée en A00c) |
| Petits objets (A03) | **≤ 3 000 triangles** par pièce (`style_petits_objets.budget_triangles`) | **2 164** en A11, inchangé (pochettes 36 → 30 + 3 × 2) ; 2 164 en A10 (vinyles 84 → 168) ; 2 080 en A04b (rideaux 288 → 352 : 11 plis par pan) ; 2 016 en A04 (+ plante 372, rideaux 288, tringle 64, cadres 2 × 40, pochettes 36, jeux 12, images 2 × 2 ; sous-budgets A04 : rideaux ≤ 600, plante ≤ 400, le reste ≤ 200) ; 1 160 en A03 (guitare 380, platine 244, manette 140, support 132, mangas 96, vinyles 84, téléviseur 48, console 24, couvercle 10, dalle 2) | — | — | — |
| Objets | fixés à leur étape | A04 : 30 maillages (6 meubles, 19 nœuds de petits objets dont 1 à morph target), 4 zones de clic, 2 lumières, racine, cible, 8 wp ; A03 : 21 maillages (6 meubles, 10 nœuds de petits objets), 4 zones de clic, 2 lumières, racine, cible, 8 wp ; A02b : 11 maillages (dont 6 meubles), 2 zones de clic, 2 lumières, racine, cible, 5 wp | 5 maillages, 2 lumières, racine, cible, 3 wp | — | — |

**Bureau (A12)** : structure 844, meubles 2 404, petits objets 2 974 / 3 000, soit **6 222 triangles dessinés** pour un plafond de **6 500** par pièce entière
(`pieces[].budget_triangles`, proposé d'après les 6 488 du salon, à valider) ; `bureau.glb` 789 856 o ; textures 58,15 Mo, 59,55 avec le personnage,
60,16 Mo avec la géométrie, sur 64. **A12b** : meubles 2 296, soit **6 114 triangles** ; `bureau.glb` 786 804 o ; textures et géométrie avec le personnage 60,15 Mo.

Détail du salon A01 : couleur, normale et ORM du sol (3 × 1024²), couleur et normale du mur, ORM des briques
(1024²), AO de `__statique` (1024²), AO de `__chapeau` et de `__fenetre` (256² chacune, ≈ 0,35 Mo) ; la vitre et
la LED n'ont pas d'AO. Le salon fini laisse ≈ 24 Mo de marge pour les meubles d'A02.

Détail des meubles du salon (A02, 13,5 Mo) : `bois_meuble_couleur` 512² (1,40 Mo), `tissu_couleur` et
`tissu_normale` 512² (2 × 1,40), `tapis_salon_couleur` et `tapis_salon_normale` 820 × 580 (2 × 2,54), AO du canapé
et de la bibliothèque 512² (2 × 1,40), AO du fauteuil, du tapis, du meuble vinyle et du meuble télé 256² (4 × 0,35).
**Il restait ≈ 10,7 Mo pour les petits objets d'A03** ; ils en prennent 2,8 (AO commune 512² et atlas 512² ;
tout le reste en aplats sans texture). **Il reste ≈ 7,9 Mo** sous 64 Mo pour A04 (≈ 5 images 512²).

**Règle des AO des gros meubles (A02)** : une AO **propre à chaque meuble**, petite : **512 px** pour un meuble
grand ou très creux (canapé, bibliothèque : 80 et 103 px/m de densité médiane), **256 px** pour les autres
(fauteuil 67, tapis 63, meuble vinyle 80, meuble télé 81 px/m). Taille dans `maison.json` (`ao_px` du meuble).

**Règle des AO des petits objets (décision A00 Q8, appliquée depuis A03 : 8 nœuds opaques, 512 px, densité
médiane 115 px/m, plancher 0,4 ; la dalle de l'écran et le couvercle n'ont pas d'AO)** : les petits objets
d'une pièce (guitare, écran, console, mangas, vinyles, affiches…) ne reçoivent **pas** une AO chacun : ils
partagent **une seule AO commune de 512 px par pièce** (`style_meubles.ao_petits_objets` : `taille_px` 512, `par`
`piece`), cuite en une fois dans un atlas commun (couche UV AO de tous les petits objets rangés ensemble dans
[0, 1], îlots proportionnels à leur surface) ; chaque petit objet reste un nœud à part (`<pièce>__<objet>`) mais
pointe vers la même image `<pièce>_petits_objets_ao` (0,35 à 1,4 Mo pour toute la pièce au lieu de 0,35 Mo par
objet). Ils s'occultent entre eux et sont occultés par la structure et les meubles pendant la cuisson ; la
cuisson des gros meubles et de la structure n'est pas refaite pour eux (leur ombre de contact sur un meuble
n'apparaît que dans l'AO commune, pas dans celle du meuble : accepté, à juger en A03).
**A04** : 14 nœuds dans l'AO commune (+ tringle, 2 cadres d'affiches, plante, pochettes, jeux), densité médiane
**76 px/m** (115 en A03 : la surface à loger augmente, l'image reste en 512²). **Sans AO** : la dalle de l'écran,
le couvercle, les **images des affiches** (remplacées par l'application) et les **rideaux** (modèle à `ao`
false : ≈ 7,1 m² de tissu contre 8,0 m² pour tous les petits objets d'A03, la densité tomberait vers ≈ 55 px/m,
et l'AO d'une forme ouverte serait fausse une fois fermée) ; tous masqués pendant la cuisson commune (ils
n'occultent rien). Les AO de la structure et des meubles sont **identiques au bit près** à celles d'A03.
**A04b** : changent l'AO de `__statique` (trou du mur), de `__fenetre` (traverses, nouvelles UV), de la
bibliothèque (déplacée dans l'angle : plus sombre, moyenne 134,6 → 125,8), l'AO commune (mangas déplacés, tringle allongée), et, sans avoir bougé, celles du chapeau
(1,5 % des pixels, ≤ 21 niveaux), du meuble vinyle (6,9 %, ≤ 9 niveaux) et du fauteuil (0,8 %, ≤ 2 niveaux) :
à moins de `distance` (1 m) de l'AO du mur qui s'ouvre maintenant de 0,6 à 2,5 m. Canapé, tapis et meuble télé :
identiques au bit près.
**A10** : seule l'AO commune change ; elle est redépliée pour les 7 blocs de vinyles de plus, densité médiane 76 → **66 px/m**. Chaque ajout de
petits objets la baisse pour toute la pièce : la mesurer avant d'en ajouter d'autres.
**A11** : l'AO commune est redépliée (les faces avant des pochettes n'y sont plus) : densité médiane 66 → **67 px/m**. Mémoire des textures inchangée ;
les trois images de P04b (360² au plus) y ajouteront 0,69 Mo chacune au plus.

**Total des trois pièces à surveiller** : 559 296 o de GLB et 84 Mo de mémoire graphique si les trois sont
résidentes en même temps (les textures communes, couleur et normale du mur, sont dupliquées d'un GLB à l'autre :
three ne les partage pas). Une seule scène est affichée à la fois (§12) ; le préchargement ne coûte que le
téléchargement tant que la scène n'est pas rendue. Chaque pièce meublée (A01…) devra rester ≤ 64 Mo à elle seule.

Mémoire graphique estimée : WebP et PNG sont décompressés en RGBA8 : 1024² × 4 o × 4/3 (mipmaps) = **5,59 Mo
par image**. Une pièce en briques coûte : couleur + normale du mur, une ORM par mur en briques, une AO par autre
objet. En KTX2 (estimation C09) : ≈ 0,7 Mo (ETC1S) à 1,4 Mo (UASTC) par image.

**Règle (décision de Kévin, 2026-12-14) : à partir d'A01, l'AO de `__chapeau` est cuite en 256 px** (au lieu de
1024 : ses îlots sont très fins, l'image 1024² est surtout vide et coûte 5,59 Mo ; en 256², ≈ 0,35 Mo). Les
maquettes A00b restent en 1024 px. Mesuré en A01 : 414 o et 0,35 Mo au lieu de 2 614 o et 5,59 Mo (salon_test),
soit 20 px/m de densité médiane au lieu de 79 : suffisant pour un ombrage aussi doux.

## §8 Aperçus

- `apercus/<étape>/*.png`, rendus Eevee par `lib/apercu.py`, PNG RGB 8 bits, **≤ 600 Ko** (ERREUR au-delà) ;
  1280 × 720 (16:9, le cadre de l'application) depuis A00b, 1280 × 800 avant.
- **Aucune métadonnée variable** : tous les `render.use_stamp*` coupés (sinon Date et RenderTime changent le
  SHA-256 à chaque rendu, constaté en C09). Corrigé aussi dans `c04_test.py` en A00 (rendu fait après l'export :
  GLB inchangés).
- Vue AgX (comme l'application), fond = ciel, éclairage d'ambiance neutre séparé, soleil du sud-est.
- Ombres des aperçus : seules les faces avant projettent une ombre (`use_backface_culling_shadow`, l'équivalent
  de `shadowSide = FrontSide` recommandé à l'application, §12).
- Vue d'une pièce ou de l'extérieur **par sa `__camera_cible`** (azimut, élévation, `ortho_hauteur` : exactement
  le cadre de l'application) ; plans vus de dessus, cadrage automatique. `led_jour.png` et `led_nuit.png` : LED du
  salon au facteur de l'ambiance (force émissive et lampes rectangulaires de Blender aux empties
  `__lumiere_led_*`, × `led_intensite`) ; jour : ciel et soleil des aperçus ; nuit : monde sombre, sans soleil.
- A01 (`apercus/a01/`) : `salon.png` (caméra de la pièce, jour, LED × 0,1), `salon_nuit.png` (LED × 1,0 seule),
  `plan_salon.png` (dessus), `sol.png` (gros plan du sol au **zoom maximal de référence de C09, 533 px/m
  d'écran**, direction de la caméra, centré sur un coin de répétition), `fenetre.png` (gros plan de la fenêtre,
  direction de la caméra), `comparaison.png` (A00b `led_jour.png` à gauche, A01 `salon.png` à droite, réduits de
  moitié, PNG écrit sans métadonnée par `coupe.ecrire_png`). Les deux gros plans sont en **1024 × 576** (en
  1280 × 720, le détail des briques et du bois dépasse 600 Ko).
- A02 (`apercus/a02/`, `scripts/a02_salon.py`) : `salon.png` (caméra de la pièce, jour, LED × 0,1, silhouette),
  `salon_nuit.png` (LED × 1,0 seule), `plan_salon.png` (dessus, soleil incliné de 30° : à la verticale, son
  reflet blanchit le dessus des meubles ; passages cotés ≤ 2,15 m, points de passage et trajets, place de la
  guitare ; étiquettes sur plaques claires, sans ombre portée), `coin_salon.png` et `coin_tele.png` (gros plans
  1024 × 576 depuis la direction de la caméra sur les meubles du coin agrandis de 30 cm), `comparaison.png`
  (A01 `salon.png` à gauche, A02 `salon.png` à droite).
  **Depuis A02b, `apercus/a02/` est une archive figée** (comme `apercus/a00/`) : le salon d'A02 n'existe plus
  dans le code ; `reconstruire.sh` ne l'efface ni ne le refait (liste `FIGES`), il en contrôle la taille et les
  SHA-256.
- A02b (`apercus/a02b/`, `scripts/a02_salon.py`) : mêmes six aperçus qu'A02 ; sur `plan_salon.png`, le passage
  déclaré en exception (fauteuil ↔ meuble vinyle) est coté en **orange** avec la mention « (exception) » ;
  `comparaison.png` : A02 `salon.png` (archive) à gauche, A02b `salon.png` à droite.
- A03 (`apercus/a03/`, `scripts/a03_salon.py`) : `salon.png`, `salon_nuit.png`, `plan_salon.png` (passages
  cotés, wp et trajets ajoutés en A03 en magenta, zones de clic en couleur avec le nom de leur cible, emprise de
  la guitare), `coin_salon.png` (bibliothèque, meuble vinyle, fauteuil, guitare, platine, mangas),
  `coin_tele.png` (meuble télé, téléviseur, console, manette), `objets.png` (planche des objets seuls, fond
  neutre #C9C9C9, même échelle, même azimut et même élévation que la caméra du jeu), `comparaison.png` (A02b
  `salon.png` à gauche, A03 à droite). **Depuis A03, `apercus/a02b/` est une archive figée** (liste `FIGES`).
  Lignes `MESURE` : clarté et chroma OKLab du corps de la guitare dans `salon.png` et `salon_nuit.png` (pixels
  intérieurs des points visibles du corps, plaque et micros exclus).
- A04 (`apercus/a04/`, `scripts/a04_salon.py`) : `salon.png` (jour, **rideaux ouverts**), `salon_nuit.png` (LED
  seule, **rideaux fermés** : poids du morph `ferme` à 1 le temps du rendu), `plan_salon.png` (comme A03, plus
  l'emprise de la plante et le **contour au sol des rideaux fermés** en ocre ; les ouverts sont le maillage),
  `fenetre.png` (rideaux ouverts à gauche, fermés à droite, **même cadrage**, jour, réduits de moitié),
  `coin_salon.png` (affiche ouest, pochettes, platine, guitare, meuble vinyle), `coin_tele.png` (affiche nord,
  boîtiers dans la niche, téléviseur, console, meuble télé), `objets.png` (planche de tous les petits objets,
  rideaux ouverts), `comparaison.png` (A03 `salon.png` à gauche, A04 à droite). **Depuis A04, `apercus/a03/` est
  une archive figée** (liste `FIGES`). Lignes `MESURE` : guitare (jour, nuit), lin des rideaux (jour, ouverts ;
  nuit, fermés), feuilles de la plante (jour).
- A04b (`apercus/a04b/`, même script `a04_salon.py`) : `salon.png`, `salon_nuit.png`, `plan_salon.png`,
  `fenetre.png`, `coin_salon.png` comme en A04 ; `coin_bibliotheque.png` (bibliothèque et mangas, angle nord-ouest
  jusqu'au chapeau, bord nord de la fenêtre) ; `comparaison.png` (A04 `salon.png` à gauche, A04b à droite). Plus de
  `coin_tele.png` ni d'`objets.png` (rien n'y change). **Depuis A04b, `apercus/a04/` est une archive figée**
  (liste `FIGES`).
- A00c (`apercus/a00c/`, `scripts/a00c_apercus.py`, après `a00b_test` : rouvre `blend/a00b_test.blend`, rendus
  seulement) : `exterieur.png` (vue d'ensemble, jour, identique à `apercus/a00b/exterieur.png`),
  `exterieur_crepuscule.png` et `exterieur_nuit.png` (même caméra, éclairages d'aperçu du script : crépuscule
  = soleil bas et chaud ; nuit = monde de `led_nuit` + lune froide faible), `contraste.png` (pied de l'angle
  sud-est sur le sable, 1024 × 576, 3 m de large), `comparaison.png` (avant : mur avec la couleur du mur intérieur
  #E3DED6, rendu intermédiaire `blend/a00c_avant.png`, identique à l'ancien aperçu ; après : #B9DCF9). Lignes
  `CONTRASTE` du journal : mur / sable dans OKLab (clarté, chroma, teinte, ΔE) et rapport de luminance, sur les
  couleurs de base et mesurés dans les rendus.
- A05 (`apercus/a05/`, `scripts/a05_personnage.py`, §13) : `planche_v1.png`, `planche_v2.png`, `planche_v3.png`
  (face, 3/4, profil, dos ; studio : fond uni clair #ECEAE6, sol clair, soleil large et doux ; même échelle pour
  les trois, 1,55 m de haut par vue), `comparaison.png` (les trois variantes côte à côte, même échelle, devant les
  silhouettes grises des pavés de la bibliothèque et du fauteuil de `maison.json`), `salon.png` (caméra du salon,
  jour, les trois variantes debout autour du wp `apparition`, face à la caméra ; `export/brut/salon.glb` importé tel
  quel), `tete.png` (3/4 de la tête de V2, 1024 × 576). Lignes `MESURE` : clarté et chroma OKLab du sweat, du
  short, du bonnet et des verres dans `salon.png`, écarts au sol et au mur. Hors dépôt : `references.png`.
- A06 (`apercus/a06/`, `scripts/a06_personnage.py -- --relire`, §13), tous rendus depuis `export/personnage.glb`
  réimporté : `planche.png` (face, 3/4, profil, dos), `details.png` (bonnet, main, basket, bas du sweat et short),
  `avant_apres.png` (V2 d'A05 / V2 d'A06, face et 3/4), `salon_jour.png` et `salon_nuit.png` (caméra du salon).
  Studio plus latéral que celui d'A05 (il montre le relief). Lignes `MESURE` de jour et de nuit. Hors dépôt :
  `references.png` (`~/kevin/a06_hors_depot/`). Archive figée depuis A07.
- A07 (`apercus/a07/`, `scripts/a07_personnage.py -- --relire`, §13), rendus depuis `export/personnage.glb` relu et posé par
  son propre squelette : `poses.png` (les sept poses, `pas` aussi de profil), `articulations.png` (short dans les deux
  assises, genou, coude, épaule bras levé, cheville), `short_avant_apres.png` (A06 / A07, face et 3/4), `fauteuil_choix.png`
  (`assis_bord` à gauche, `assis_allonge` à droite), `salon_debout.png`, `salon_manga.png` (`manga_haut`, puis gros plans de
  `manga_bas` et `manga_haut`). Le manga ouvert est un volume de test, jamais exporté. Archive figée depuis A08.
- A08 (`apercus/a08/`, `scripts/a08_personnage.py -- --relire`, §13) : une planche par clip, jouée par les animations du GLB
  optimisé : 8 images à la caméra du salon (recentrée), puis les 8 mêmes de 3/4 (studio, ou au salon plus bas pour le fauteuil).
  Vidéos HORS DÉPÔT (`~/kevin/a08_apercus_animes/`) : `bash assets-3d/videos_a08.sh`, à part de `reconstruire.sh`.
  Archive figée depuis A09.
- A09 (`apercus/a09/`) : `salon.png`, `salon_nuit.png`, `plan_salon.png`, `fenetre.png`, `coin_salon.png` (fauteuil compris) et
  `comparaison.png` (A04b à gauche, A09 à droite) par `a04_salon.py` ; `personnage_assis.png` (clip `lire`, GLB optimisé : caméra
  du salon, puis 3/4) par `a08_personnage.py -- --relire`. `apercus/a04b/` et `apercus/a05/` : archives figées.
  Archive figée depuis A10.
- A10 (`apercus/a10/`) : mêmes vues qu'A09, plus `meuble_vinyle.png` (gros plan) et `comparaison_coin.png` ; les deux comparaisons
  montrent A09 à gauche et A10 à droite.
  Archive figée depuis A11.
- A11 (`apercus/a11/`) : mêmes vues qu'A10 ; `comparaison.png` (salon) et `comparaison_meuble.png` (gros plan) montrent A10 à gauche et A11 à droite.
  `damiers.png` (gros plan) et `damiers_ensemble.png` (morceau de la vue d'ensemble d'un écran 1920 × 1080, sans réduction) : damiers numérotés
  posés sur les faces le temps du rendu, jamais exportés. `site_*.png` : captures du site, faites à la main.
- A12 (`apercus/a12/`, `a12_bureau.py`) : `bureau.png`, `bureau_nuit.png`, `bureau_nuit_cible.png` (avec des lumières d'aperçu absentes du GLB), `plan_bureau.png` (vue de dessus cotée : passages, points, zones),
  `gros_plan_bureau.png` (928 × 522, sinon plus de 600 Ko).
  Archive figée depuis A12b.
- A12b (`apercus/a12b/`) : mêmes vues qu'A12 ; par `a12b_apercus.py` : `avant.png` (chaise d'A12), `assis_jour.png` et `assis_nuit.png` (vue de la pièce, puis
  vue rapprochée), `variantes_chaise.png` (quatre chaises et leurs chiffres).
- Les aperçus sont **ouverts et décrits** dans le rapport de chaque étape.

**Masquage par le siège** (A09, `pieces[].masquage_siege`, `scripts/a09_masquage.py`, lignes `MASQUAGE`) : maillages des GLB bruts
projetés à la caméra de la pièce, pixels de 4 mm ; part de chaque cible cachée par le fauteuil seul, puis avec le personnage assis
(union de 12 images de `lire`). La façade du meuble vinyle ne doit pas être cachée à plus de `max` = 2 %, sinon `reconstruire.sh` s'arrête.
Autre place à l'essai, sans rien construire : `--fauteuil <x> <z>` (glTF).

**Zones de clic du bureau** (A12, `pieces[].masquage_zones`, `scripts/a12_masquage.py`, lignes `MASQUAGE`) : même projection ; aucun pixel commun entre deux
zones ; part de chaque zone cachée par le reste de la pièce ≤ `max` (10 %), et ≤ `max_avec_personnage` (25 %) avec le personnage assis sur la chaise ou le pouf.

**Personnage dans le bureau** (A12b, `pieces[].controle_assise` et `variantes_chaise`, `scripts/a12b_controle.py`, lignes `ASSISE`, `MASQUAGE debout`, `PORTEE trajet`) :
tête et buste visibles à **60 % au moins** chacun, au pire de quatre images de `lire` (100 % = ce qu'on en voit quand le personnage est seul) ; corps et manga dans la chaise de
5 mm au plus et assise écrasée de 15 mm au plus sur `asseoir`, `lire` et `se_lever` (une pose toutes les 0,2 s) ; debout à un point qui porte le nom d'une zone, regard à 5° près du
milieu de la zone, aucune zone cachée à plus de 25 % ; trajets depuis tous les autres points à 0,30 m au moins des meubles. Sinon `reconstruire.sh` s'arrête.
La profondeur mesurée dans un pavé est plafonnée à la moitié de son épaisseur : 25 mm dans un dossier de 5 cm veut dire « au moins 25 mm ».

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
boîte et reporte ce centre et l'échelle dans la translation et l'échelle du nœud. En A00, l'objet animé de test
aurait reçu T (1,90 ; 0,45 ; −0,385), S 0,45 au lieu de T (1,65 ; 0 ; −0,40), S 1 : son pivot n'aurait plus été sa
charnière. **Conséquence pour l'application : ne jamais réécrire la position ni l'échelle des nœuds maillés
quantifiés** (§12).

**Compression des textures** : **WebP aujourd'hui** (petit fichier, mais décompressé en RGBA8 dans le GPU).
**KTX2 plus tard** : la branche existe dans `optimiser.sh --ktx2` (ETC1S pour la couleur, UASTC qualité 2 + RDO +
zstd pour normale, ORM et AO), **désactivée et jamais lancée** (non testée). Pour l'activer :

1. installer **KTX-Software ≥ 4.4.0** (commande `ktx` ; gltf-transform 4.5.1 n'utilise plus `toktx`) dans WSL
   (paquet `.deb` des versions publiées par Khronos) et vérifier `ktx --version` ;
2. mettre `OPTION_TEXTURES="--ktx2"` dans `reconstruire.sh`, relancer, adapter `verification.py`
   (`EXT_texture_webp` → `KHR_texture_basisu`) et revoir le budget de mémoire (§7) ;
3. côté application : `KTX2Loader` avec le transcodeur Basis **servi en local** (§12).

## §10 Vérification par réimport

`lib/verification.py`, lancé par `reconstruire.sh` sur chaque GLB optimisé (attentes par pièce dans le tableau
`ATTENTES` de `reconstruire.sh`). ERREUR et code 1 à la moindre violation :

1. **contrat v2** (§5) : une scène, une racine `<scène>__racine`, extras égaux à `maison.json` (piece, scene,
   version, emprise) ; noms préfixés, uniques, snake_case, rôles connus ; `__statique` unique ; pièce : `__chapeau`
   et `__led` (extras `led`, `led_intensite` = maison.json, matériau émissif ; idem `led_intensite` sur les `__lumiere_led_*`) ; `__camera_cible` avec `azimut_deg`, `elevation_deg`,
   `ortho_hauteur` et position égaux au calcul de `maison.py` (à 1 mm) ; `__wp_apparition` dans chaque pièce ;
   extérieur : une `__entree_<pièce>` par pièce, position, vue et `ortho_hauteur` égales au calcul ; A01 :
   `__fenetre` (menuiserie opaque, AO sur TEXCOORD_1) et `__vitre` (extra `vitre`, alpha blend, alpha < 1, sans
   AO ni TEXCOORD_1, sans transmission ; aucun autre matériau en alpha blend), nombre minimal par `--fenetres`
   et `--vitres` ; A02 : un nœud par meuble de `maison.json` (`--meubles`), extras `meuble`, `type`,
   `dimensions` = maison.json, translation et rotation **du brut** = `position` et `rotation_deg` (le nœud
   optimisé est déplacé par la quantification), matériaux opaques avec AO sur TEXCOORD_1 et image d'AO à la taille
   `ao_px`, triangles des meubles ≤ `style_meubles.budget_triangles` ; zones de clic sans matériau, avec `cible` ;
   nombre minimal de `__wp_*` (voisins existants), de `__lumiere_*` (type,
   couleur, puissance), de `__zone_clic*` (`cliquable`) et de `__anim_*` (sans enfant, POSITION float32,
   échelle 1, **origine identique au brut à 1 mm**) ; ancres et slots sans maillage ; A03 : un nœud par nœud de
   petit objet (`--petits-objets`), extras = `petits_objets.extras`, pose du brut = `maison.json`, matériaux
   opaques avec AO sur TEXCOORD_1, **toutes dans une seule image `<pièce>_petits_objets_ao`** de 512 px ; dalle de
   l'écran opaque, sans AO, sans TEXCOORD_1, sans émission, **UV TEXCOORD_0 de 0 à 1 au réimport** ; couvercle
   (extra `vitre`) en alpha blend sans AO (seul autre matériau en alpha blend autorisé) ; triangles des petits
   objets ≤ `--budget-petits` ; **chaque zone de clic englobe, au réimport, les objets et le meuble de ses
   extras** ; lignes `ECART` : ΔE OKLab du rouge de la guitare aux couleurs moyennes, après WebP, du sol, du mur,
   du bois et du tissu ;
2. **extensions** : meshopt, quantification, WebP requis ; ni `KHR_materials_unlit`, ni
   `KHR_materials_transmission`, ni lumière glTF, ni caméra ;
3. **matériaux** : PBR métal / rugosité, métal 0, textures WebP, occlusion sur TEXCOORD_1 (attribut présent) ;
4. **textures décodées** (Blender lit le WebP) : taille, mémoire graphique, couleur moyenne des couleurs de base,
   **convention des normales** : corrélation des canaux R et G de la normale décodée avec −∂h/∂u et −∂h/∂v de la
   carte de hauteur du cache ; OpenGL si les deux sont positives (> 0,3), DirectX donnerait G négatif ;
5. **budgets** : triangles de la structure (statique + chapeau + led + fenetre + vitre), triangles des meubles
   (A02), taille du fichier, mémoire graphique ;
6. **réimport** du brut et de l'optimisé dans des scènes vides : mêmes objets, mêmes triangles, boîtes englobantes
   monde à 1 mm, origines des `__anim_*` à 1 mm.
7. A04 (`--morphs`) : exactement `--morphs` maillages à morph targets, tous sur un nœud à l'extra `rideau`, une
   cible par primitive, `targetNames` = [extra `morph`], poids par défaut [0] ; au réimport, shape key de ce nom
   dans le brut et l'optimisé, boîtes identiques à 1 mm ; images des affiches opaques, sans AO ni TEXCOORD_1,
   texture de couleur, UV 0–1 au réimport ; rideaux opaques sans AO ; lignes `ECART` du lin, des feuilles et
   du pot contre le sol, le mur, le tissu, le tapis (moyenne et fond #E6D7B9) et le bois.
8. A04b : boîtes réimportées de `__fenetre` et `__vitre` = `maison.menuiseries` à 1 mm près, 2 triangles de
   vitre par carreau (lignes `OK pose <pièce>__fenetre`, `OK pose <pièce>__vitre`).
9. A06 (`--piece personnage`) : contrat propre au personnage (§13) à la place de celui des pièces : nœuds et extras,
   **un squelette** depuis A07 (un seul skin, sur `personnage__corps` ; os attendus ; tête et mains rigides sur leur os),
   **les animations de `maison.json`** depuis A08 (noms, durées, pistes d'os seulement, dans le brut et l'optimisé), les deux nœuds du manga (parent, masqués
   au départ, triangles), pas de morph target, une seule texture (normales, OpenGL ; corrélation mesurée dans les îlots UV), triangles, mémoire du
   personnage (textures **et géométrie**) et de la scène salon + personnage, réimport.

10. A11 : faces des pochettes (extra `pochette`) opaques, sans texture, sans AO ni TEXCOORD_1, UV 0–1 au réimport ; rangs 1 à n sans trou ; un
   matériau par face, utilisé nulle part ailleurs.

11. A12 : pièce à `budget_triangles` : triangles dessinés (hors zones de clic) sous le plafond, mémoire de la scène avec le personnage ≤ 64 Mo ; une dalle
   à `eteint` = false porte une texture d'émission, une dalle éteinte n'en a pas ; les contrôles de la guitare ne s'appliquent qu'à une pièce qui en a une.

Puis `gltf-transform inspect` (journal `controle/journaux/inspect_<pièce>.md`).

## §11 Journal

`assets-3d/JOURNAL.md` : une entrée **en haut** par étape — date, résumé, commande, triangles, poids, mémoire
graphique, écarts, leçons. Le détail et les preuves vont dans `docs/rapports/<étape>.md`.

## §12 Contraintes pour l'application (P02 et suivantes)

**Rendu**
- `outputColorSpace = SRGBColorSpace` ; **tone mapping AgX** donné explicitement (R3F impose ACES sinon :
  `gl={{ toneMapping: AgXToneMapping, outputColorSpace: SRGBColorSpace }}`), exposition 1,0.
- **Ombres temps réel** : `shadows="soft"` (PCF doux), soleil directionnel `castShadow`, carte 2048, bias
  −0,0003, normalBias 0,015 (valeurs de `labs/c09`), caméra d'ombre ajustée à la scène affichée (≈ ± 6 m pour le salon).
- Recommandé : `material.shadowSide = THREE.FrontSide` sur la structure (comme dans les aperçus, §8).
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

**Scène** (version 2 : une scène affichée à la fois)
- **Une seule scène chargée et affichée à la fois** : l'extérieur (vue d'ensemble au démarrage) ou une pièce
  (`salon`, `bureau`, `chambre`). Les autres GLB peuvent être **préchargés** (cache de `useGLTF`), jamais affichés
  ensemble : chaque pièce a son propre repère (§3).
- Chaque GLB est posé **tel quel à l'origine** : ne transformer aucune racine. Ne jamais réécrire la position ni
  l'échelle des nœuds maillés (corrections de quantification, §9).
- Lire les **extras** dans `object.userData` (GLTFLoader) et les **noms** (`<scène>__<rôle>`, inchangés par
  la normalisation de three : ni espace, ni point, ni deux-points).
- `maison.json` est la carte des scènes (pièces, style en coupe, caméras, extérieur) ; P02 peut le lire tel quel,
  mais tout ce qui sert à l'affichage est aussi dans les extras des GLB.
- **Caméra** : orthographique. Pour une scène : cible = position de `__camera_cible`, position = cible +
  direction (`THREE.Spherical(d, (90 − elevation_deg)°, azimut_deg°)`, comme 3D gestion) ; hauteur visible du cadre
  = `ortho_hauteur` (`camera.top − camera.bottom`, largeur selon le format de l'écran). Calculé pour un 16:9 avec
  8 % de marge : sur un écran plus étroit, élargir `ortho_hauteur` pour garder la largeur.
- **Navigation** (comme 3D gestion, codée en P02) : vue d'ensemble au démarrage (`exterieur__camera_cible`) ;
  transitions animées de la caméra, barre en bas, flèches et Échap. **De l'extérieur vers une pièce** : glissement
  de la caméra vers `exterieur__entree_<pièce>` (cible = position de l'empty, vue = ses extras), **fondu**, chargement
  ou affichage de la pièce, caméra de `<pièce>__camera_cible`. Retour : fondu, puis vue d'ensemble.
- **Plus aucun mur à masquer** : le côté caméra n'est pas modélisé (style « mur coupé »).
- **LED** : `__led` (matériau émissif) et les lumières `__lumiere_led_*` sont **pilotées par l'ambiance**, jamais
  éteintes : facteur f = `userData.led_intensite[ambiance]` (jour 0,1 : à peine allumée ; crépuscule 0,6 ; nuit
  1,0) ; `material.emissiveIntensity` = `userData.intensite` × f sur `__led`, `light.intensity` = `puissance` × f
  sur les lumières. Transition d'ambiance : interpoler f. Un léger bloom en post-traitement est possible mais
  facultatif.
- **Vitres** (`__vitre`, A01) : matériau transparent en alpha blend (`transparent = true` posé par GLTFLoader) ;
  `castShadow = false` (sinon la vitre fait de l'ombre au soleil), garder `depthWrite = false` ; une face
  (`side = FrontSide`) tournée vers la pièce. Aucune AO.
- **Personnage** : il apparaît dans la pièce affichée, à `__wp_apparition`, et circule par le graphe des `__wp_*`
  (`userData.voisins`). Les trajets entre voisins sont contrôlés à 0,3 m au moins de tout meuble (A02) : suivre
  les segments du graphe en ligne droite suffit, sans calcul d'évitement. `__wp_fauteuil` et `__wp_canape` sont
  **devant** l'assise (au sol) ; la pose assise elle-même n'est pas encore décrite (voir le rapport A02).
- **Meubles** (A02) : nœuds `<pièce>__<meuble>` (`userData.meuble`, `type`, `dimensions`), décor fixe : ne pas
  les déplacer ; `castShadow` et `receiveShadow` à vrai ; `shadowSide = FrontSide` comme la structure. L'AO de
  chaque meuble est sur TEXCOORD_1 (`aoMap`) ; l'AO du sol (`__statique`) contient déjà l'ombre de contact des
  meubles.
- **Zones de clic** : `mesh.visible = false`, gardées dans le lancer de rayons (le `Raycaster` de three ne teste
  pas `visible`), `userData.cliquable`. Salon (A02) : `salon__zone_clic_manga` (`cible` = `manga`, sur la
  bibliothèque) et `salon__zone_clic_musique` (`cible` = `musique`, sur le meuble vinyle) ; `userData.meuble` donne
  le meuble à mettre en valeur au survol.
- **Petits objets** (A03) : nœuds `<pièce>__<nœud>` (`userData.petit_objet`, `objet`, `type`, `support`,
  `zone_clic`), décor fixe ; AO commune sur TEXCOORD_1. `salon__platine_couvercle` (`userData.vitre`) se traite
  comme `__vitre` (`depthWrite = false`, `castShadow = false`). **Écran** (P03) : `salon__ecran`
  (`userData.ecran`, `eteint`, `largeur_m`, `hauteur_m`, `ratio` 16:9, `diagonale_pouces`, `normale_gltf`) : un
  quadrilatère, UV 0–1 ; pour l'allumer, remplacer son matériau par une `VideoTexture` / `CanvasTexture` en
  `MeshBasicMaterial` (ou émissif) avec `texture.flipY = false` (convention glTF : v = 0 en haut) ; éteint, il
  reste noir brillant (reflets temps réel). Zones de clic d'A03 : `salon__zone_clic_guitare` (`cible` =
  `guitare`) et `salon__zone_clic_jeux_video` (`cible` = `jeux_video`) ; `userData.objets` donne les nœuds à
  mettre en valeur au survol.
- **Rideaux** (A04, P05) : `salon__rideaux` (`userData.rideau`, `etat_defaut` `ouvert`, `morph` `ferme`, `jour`
  `ouvert`, `nuit` `ferme`) : GLTFLoader en fait un `Mesh` avec `morphTargetDictionary = { ferme: 0 }` et
  `morphTargetInfluences = [0]` (ouverts). Ambiance de nuit : interpoler `morphTargetInfluences[0]` de 0 à 1 (les
  normales suivent : cible NORMAL fournie) ; aucune animation dans le GLB, la durée est un choix de P05. Matériau
  opaque, une face (vers la pièce), **sans AO** ; `castShadow` vrai. `salon__tringle` ne bouge pas.
- **Affiches** (A04, P04) : `salon__affiche_ouest_image`, `__affiche_nord_image` (`userData.affiche`, `ratio`
  5:7, `largeur_m` 0,5, `hauteur_m` 0,7, `normale_gltf`) : un quadrilatère, UV 0–1 comme l'écran ; remplacer la
  `map` de son matériau (image 5:7, `texture.flipY = false`, `colorSpace = SRGBColorSpace`) ; la composition
  livrée est provisoire. Le cadre (`__affiche_*`) reste. **Pas cliquables : déco seule** (décision de Kévin, 2026-12-16).
- **Fenêtre et bibliothèque** (A04b) : `salon__wp_fenetre` est en (−2,2 ; 0,3) Blender, soit glTF
  (−2,2 ; 0 ; −0,3) : le personnage qui « va à la fenêtre » s'arrête face à son centre. `salon__zone_clic_manga`
  (et `salon__bibliotheque`, `salon__mangas`) sont 1,45 m plus au nord qu'en A04 (glTF z −1,45), dans l'angle nord-ouest. Rien d'autre ne
  bouge ; ne rien recalculer côté application.
- **Fauteuil** (A09) : `salon__fauteuil`, `salon__wp_fauteuil`, son extra `assise` et `approche_fauteuil` (dans `personnage.glb`) sont
  0,75 m plus au nord (glTF z 0,95). Tout se lit dans les GLB : rien à recalculer côté application. Zones de clic inchangées.
- **Pochettes de face** (A11, P04b) : `salon__pochette_1_image` à `_3_image` (`userData.pochette`, `rang`, `ratio` 1:1, `largeur_m`, `normale_gltf`) : un
  quadrilatère, UV 0–1. Poser l'image dans la `map` de son matériau (`texture.flipY = false`, `colorSpace = SRGBColorSpace`) **et passer sa `color` à
  blanc** : le gris neutre du GLB multiplierait l'image. Le survol (`eclairage.ts`) garde une copie de chaque matériau de la zone et de sa couleur :
  poser l'image avant de le créer. Les choisir par `rang`, pas par nom.
- **Pochettes et jeux** (A04) : `salon__pochettes` (`zone_clic` `musique`) et `salon__jeux` (`zone_clic`
  `jeux_video`) sont dans les `userData.objets` de leur zone (survol). `salon__plante` : décor, aucune zone.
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

## §13 Personnage (A05, A06, A07, A08)

Quatre étapes : **A05** silhouette et style (trois variantes de proportions, sans squelette ni détails fins, aucun
export), **A06** modèle fini et matériaux (V2 seule, `export/personnage.glb`), **A07** squelette Rigify, poids et poses, **A08** animations et manga tenu. Décisions de Kévin
(2026-12-21) : personnage original au style « figurine de collection », tenue sweat noir ample à col rond, short
cargo noir à poches latérales, chaussettes blanches mi-mollet, baskets montantes bleues à semelle claire ; sur la
tête un **bonnet en maille crème (#EDE9E0) qui couvre tout le crâne, sans cheveux qui dépassent** (la coupe wolf cut bouclée des
premiers aperçus est abandonnée) ; visage = lunettes seules (monture épaisse noire, verres orange opaques) ; ni
yeux, ni bouche, ni nez. **Variante retenue : V2** (1,25 m, 3,5 têtes ; `personnage.variante_retenue`) ; V1 et V3
restent dans `maison.json` pour la comparaison d'A05.

**Source des valeurs** : le bloc `personnage` de `maison.json` (variantes, matériaux, tête, bonnet, lunettes,
torse, manches, mains, short, jambes, baskets, emboîtements, contrôles), lu par `scripts/lib/personnage.py`
(réutilisable par A06 à A08). Les proportions s'expriment en unités de la variante : **T** tête (menton → sommet
du bonnet) = hauteur / têtes, **W** demi-largeur d'épaules, **L** jambes (sol → entrejambe), **C** cou et torse
(entrejambe → menton), **B** bras (épaule → poignet), **P** pied (longueur de la basket). Le script
`a05_personnage.py` ne contient que des valeurs d'aperçu (cadrages, tailles d'image, couleurs du studio, des
silhouettes et des masques). Les extrémités arrondies de chaque pièce sont dans `personnage.arrondis`. Restent dans
`lib/personnage.py` les seules constantes d'échantillonnage (grille de 7 × 7 rayons à 75 % du verre pour la
visibilité, milieux « + 0,5 », espacement des anneaux en cosinus ou en sinus vers les pôles),
qui ne changent pas la forme.

**Repère** : origine entre les pieds, au sol ; personnage tourné vers **−Y Blender** (+Z glTF) ; son côté gauche
en +X (les valeurs « L » de `maison.json` sont données à gauche, le droit est construit en miroir) ; 1 unité =
1 m ; **pose A légère** (bras à 30° du corps, `manches.angle_deg`).

**Nommage** (A05, scène de travail seulement, rien n'est exporté) : une collection `PERSONNAGE_<variante>`, un
empty `personnage_<variante>__racine` (propriétés `variante`, `etape`), un objet par pièce
`personnage_<variante>__<pièce>` (propriété `famille`) : `tete`, `cou`, `sweat`, `col`, `manche.L/R`,
`main.L/R`, `pouce.L/R`, `bassin`, `jambe_short.L/R`, `poche.L/R`, `rabat.L/R`, `jambe.L/R`, `chaussette.L/R`,
`tige.L/R`, `semelle.L/R`, `bout.L/R`, `bonnet`, `revers`, `monture.L/R`, `verre.L/R`, `pont`,
`branche.L/R`. Matériaux `MAT_personnage_<clé>` (clés de `personnage.materiaux`). Le nommage du GLB exporté sera
décrit plus bas (« GLB exporté »).

**Style** : formes pleines et arrondies, aucune arête vive : chaque pièce est un *loft* fermé (anneaux de section
superellipse, extrémités arrondies jusqu'à un pôle), ombrage lisse, sans modificateur ; matériaux PBR mats en
aplats (couleur sRGB unie, rugosité ≥ 0,6 sauf la monture 0,5 et les **verres 0,25, seul élément un peu
brillant**), métal 0, aucune texture en A05 (une carte de normales en A06), aucune AO cuite, jamais d'unlit ni de contour. Bonnet : coque fermée qui suit le
crâne agrandi (dessous caché dans la tête), bord qui descend au ras de la monture devant et couvre les oreilles,
revers en bourrelet ; les branches des lunettes passent dessous. Crâne interpolé en courbe lisse (la tête n'est plus
cachée par des cheveux, ses facettes se voyaient). Aucun cheveu, jamais de particules.

**Topologie pour A07** : un anneau de sommets exactement à l'épaule, au coude, au poignet (manche), au genou et à
la cheville (jambe), au cou ; le reste des anneaux suit le profil.

**Contrôles** (`a05_personnage.log`, une ligne par variante) : hauteur ± 1 cm, nombre de têtes mesuré (le groupe
tête, bonnet, lunettes est reconstruit à la bonne taille pour que le sommet du bonnet tombe à la hauteur
exacte), largeur d'épaules (coupe du maillage à la couture), jambes, triangles (≤ 20 000, clause d'arrêt),
matériaux, **pénétrations** (sommets d'une pièce à l'intérieur d'une autre pièce fermée, ≤ 2 mm, hors des paires
de familles déclarées dans `personnage.emboitements`), **verres** devant le visage et visibles de face et de 3/4
(part des rayons qui touchent d'abord un verre ≥ 90 %). Informations pour A07 et A08 : assise du fauteuil
rapportée aux jambes (`FAUTEUIL`), hauteur atteinte bras levé rapportée aux mangas (`PORTEE`).

**Images de référence** : hors dépôt (`~/kevin/references_personnage/`, droits inconnus, dépôt public) ; jamais
copiées dans le dépôt ni dans un aperçu versionné. La comparaison `references.png` est écrite hors dépôt
(`~/kevin/a05_hors_depot/`).

### A06 : modèle fini (V2 seule)

**Décisions de Kévin (2026-12-22)** : bonnet plus ample, côtes sur la calotte et le revers, ni retombée ni étiquette ;
peau #B9825E ; **short #2E2E33** (il se distingue du sweat #1C1C1F) ; verres 0,13 × 0,108 T ; pose A et anneaux
d'articulation gardés ; une carte de normales 512², AO 512² seulement si la mémoire le permet (elle ne le permet pas :
voir Budget).

**Source des valeurs** : bloc `personnage.details` de `maison.json` (géométrie fine, reliefs, UV, nœuds, budget).
Quand il vaut `null` (`figer`), `lib/personnage.py` construit la géométrie d'A05. `a06_personnage.py` ne contient que
des valeurs d'aperçu. Restent dans `lib/personnage.py` les constantes d'échantillonnage (demi-texel, pas de dérivée,
répartition des anneaux en cosinus ou sinus, directions des rayons du test « à l'intérieur ») et la projection des
pièces sans relief dans le carré neutre de la carte.

**Géométrie** : toujours des lofts fermés par pièce, plus des plaques bombées (poches, rabats, bout de basket). Mains :
paume et quatre doigts groupés, séparés par trois sillons, pouce à part. Baskets : tige montante, languette, lacets
et boucles, œillets, semelle à filet, bout rapporté. Bas du sweat, des manches et du short ouverts (ourlet rentré).
Aucun modificateur.

**Carte de normales** (`personnage_normale`, 512², tangente, **OpenGL**, WebP) : calculée texel par texel depuis des
reliefs décrits en mètres (côtes, plis, coutures, sillons), sans cuisson haute définition, donc identique au bit
près d'un passage à l'autre. Un îlot rectangulaire par pièce à relief, la couture au dos, côté intérieur ou sur le côté, sans
chevauchement, marge 3 px ; **les pièces sans relief** (tête, lunettes, jambes, lacets, bout…) partagent un carré
neutre, où leurs UV se superposent sans conséquence. Densité 400 px/m × facteur par famille
(`details.textures.densites`). Branchée seulement sur les matériaux qui ont du relief. Un détail de
quelques texels est effacé par le WebP avec pertes : élargir le motif plutôt que monter la résolution.

**GLB exporté** (`export/personnage.glb`, contrat pour l'application et A07) :

| Nœud | Contenu |
|---|---|
| `personnage__racine` | empty à l'origine (entre les pieds, au sol, regard vers +Z glTF) ; extras `personnage`, `variante`, `etape`, `maison_version`, `hauteur_m` |
| `personnage__tete` | tête, bonnet, revers, lunettes : **groupe rigide** |
| `personnage__main_L`, `personnage__main_R` | main et pouce : **groupes rigides** |
| `personnage__corps` | tout le reste (cou, sweat, col, manches, short, jambes, chaussettes, baskets) : à déformer en A07 |

Maillages à l'origine du personnage (aucune transformation de nœud), un matériau `MAT_personnage_<clé>` par couleur,
`TEXCOORD_0` seul. `L` = côté gauche du personnage. Ni squelette, ni animation, ni morph target avant A07.

**Articulations** (Blender, m, côté gauche ; lignes `ARTICULATION` du journal ; le droit en miroir) : cou
(0 ; 0 ; 0,8929), épaule (0,1320 ; 0 ; 0,7964), coude (0,2220 ; 0 ; 0,6405), poignet (0,3120 ; 0 ; 0,4847), hanche
(0,0776 ; 0 ; 0,5000), genou (0,0776 ; 0 ; 0,2500), cheville (0,0776 ; 0 ; 0,0817), pointe du pied
(0,0776 ; −0,1330 ; 0,0323). Anneau de sommets exact à l'épaule, au coude, au poignet, au genou et
à la cheville ; celui du cou est 2,5 mm sous le menton (2,7 mm en A05) ; hanche et pointe du pied : repères sans anneau.

**Budget** (`details.budget`) : 12 500 triangles depuis A07 (12 000 en A06), 3 Mo de mémoire graphique pour le personnage,
64 Mo pour la scène salon + personnage. A06 : 11 940 triangles, 12 appels de dessin, 1,58 Mo, scène 59,94 Mo. Une AO
512² porterait le personnage à ≈ 3,01 Mo : **non retenue**. A07 : 12 268 triangles, 1,62 Mo, scène 59,99 Mo.
A08 : 12 362 triangles, 17 appels de dessin (15 au plus à l'écran : un seul manga à la fois), 1,73 Mo, scène 60,09 Mo.

**Contrôles** (`a06_personnage.log`) : ceux d'A05, plus nœuds, UV (aucun chevauchement), idempotence (deux
constructions : géométrie, UV et pixels), puis `RELECTURE` : les deux GLB réimportés contre la géométrie construite
(positions ≤ 0,5 mm, UV ≤ 1 texel, matériaux, corrélation des normales ≥ 0,9 depuis A07, WebP sans perte).

### A07 : squelette, poids et poses

**Source des valeurs** : `personnage.squelette`, `poses`, `placements`, `manga_test`, `controles_poses`. Code réutilisable :
`lib/squelette.py` (rig, armature, poids, `pose()`, `transformations()`, `appliquer()`) et `lib/controles_pose.py`.

**Construction** : métarig Basic Human de Rigify 0.6.10 (fourni avec Blender) posé sur les articulations, rig généré, puis
**armature d'export** qui recopie les os DEF sous `os_racine` avec des noms stables. Ni contrôleur ni os mécanique dans le GLB.
L'objet armature EST `personnage__racine`. Repos = pose A d'A06.

**29 os** (30 au plus) :

```
os_racine > os_bassin > os_colonne_1 > os_colonne_2 > os_poitrine > os_cou > os_tete
os_poitrine > os_epaule_X > os_bras_X > os_avant_bras_X > os_main_X        os_coude_X (sous os_bras_X)
os_bassin > os_cuisse_X > os_tibia_X > os_pied_X > os_orteils_X            os_hanche_X (sous os_bassin), os_genou_X (sous os_cuisse_X)
X = L (gauche, +X) ou R
```

`os_hanche`, `os_coude`, `os_genou` sont des **os intermédiaires** : même tête et même parent que `os_cuisse`,
`os_avant_bras`, `os_tibia`, et **la moitié de leur rotation** (slerp 0,5). Une animation doit donc les écrire aussi
(`squelette.rotations()` le fait) ; les oublier écrase le pli.

**Nœuds** : `personnage__corps` seul est skinné. `personnage__tete`, `personnage__main_L`, `personnage__main_R` sont rigides,
enfants de `os_tete`, `os_main_L`, `os_main_R`. L'optimisation leur donne une translation et une échelle : **ne jamais écrire
leur transformation**, animer l'os. `optimiser.mjs` retire le skin orphelin que laisse `quantize()` : un seul skin.

**Poids** : par règle et par pièce (aucun poids automatique), 4 influences au plus (3 en pratique), multiples de 1/255 (donc
exacts après quantification), miroir exact. Poches et rabats 100 % `os_cuisse`. Bord-côte de manche : moitié `os_main`. La
couture du milieu du short (sommets soudés, x = 0) suit `os_bassin`.

**Poses** : angles en degrés par rapport au parent, autour des axes du **personnage au repos** (Blender : x vers sa gauche, y
vers l'arrière, z vers le haut), ordre x, y, z. Clé sans côté = miroir. Cuisse vers l'avant : x négatif ; genou : x positif ;
buste vers l'avant : x positif. **La torsion d'un bras se met sur `os_bras`** : coude et poignet restent des charnières, sinon le
tissu s'essore. `lecture` ne décrit que cou, tête et bras : elle se compose avec `debout` ou une assise.

**Placements** : `assis_*` = décalage depuis l'extra `assise` (avance le long du regard, hauteur) ; `manga` = nom d'un point de passage du salon (A07b).
L'extra du salon ne change pas. **Assise retenue : `assis_allonge`** (Kévin, 2026-12-22) ; `assis_bord` reste une pose de passage.
**Manga pris dans la série haute : `manga_haut`** (Kévin, 2026-12-22) ; `manga_bas` reste une pose de test.
**Point devant la bibliothèque : (−2,309 ; 2,75)** Blender, rotation −90° (accord de Kévin, 2026-12-22) : wp
`bibliotheque` du salon depuis A07b. `placements.manga` y renvoie (`point_de_passage`) : position et rotation ne sont écrites que là.

**Short** : une seule culotte de la taille aux ourlets, moitiés soudées sur x = 0, sans `bassin` à part
(`details.short.entrejambe`).

**Carte de normales** : WebP **sans perte** pour cette pièce seulement (`optimiser.sh --sans-perte`, `OPTIONS_PIECE` de
`reconstruire.sh`). `personnage_ilots.png` (cache) masque les sauts de hauteur entre îlots UV : c'est dans ce masque que la
corrélation avec la hauteur a un sens.

**Contrôles** (`a07_personnage.log`) : lignes `SQUELETTE`, `POIDS`, `POSE`, `PENETRATION`, `FAUTEUIL`, `MANGA`, puis `RELECTURE …
squelette` (toutes les poses appliquées au squelette des GLB relus, ≤ 1 mm de la source).

### A08 : animations et manga tenu

**Source des valeurs** : `personnage.animations` (clips, seuils, enchaînements, fondus), `personnage.manga`, `poses`,
`placements.approche`. Une clé par image, interpolation linéaire, 30 images/s ; les os intermédiaires sont écrits.

**Clips** (noms exacts des animations glTF ; mêmes données dans l'extra `animations` de `personnage__racine`) :

| Clip | Durée | Boucle | Lieu du nœud racine | Manga visible |
|---|---|---|---|---|
| `attente` | 4,0 s | oui | libre | aucun |
| `marche` | 0,8 s | oui, sur place | déplacé par l'application à **0,52 m/s** | aucun |
| `marche_manga` | 0,8 s | oui, sur place | idem, 0,52 m/s | fermé |
| `prendre_manga` | 2,7 s | non | `salon__wp_bibliotheque` | fermé à partir de 1,4 s |
| `asseoir` | 4,2 s | non | point d'approche | fermé de 0 à 3,2 s, ouvert ensuite |
| `lire` | 6,0 s | oui | point d'approche | ouvert |
| `se_lever` | 4,2 s | non | point d'approche | ouvert de 0 à 0,6 s, fermé de 0,6 à 3,6 s |

**Racine** : aucun clip ne la bouge. `asseoir`, `lire` et `se_lever` gardent `personnage__racine` au **point d'approche**, glTF
(−1,13 ; 0 ; 0,95) depuis A09 (z 1,70 en A08), rotation y 90° (extra `approche_fauteuil`) ; `os_bassin` porte le déplacement jusqu'à la place d'`assis_allonge`. Le petit saut pour monter sur le
fauteuil et en descendre est voulu (accord de Kévin, 2026-12-22).
**Repère fixe des clips** (A09) : `animations.repere_assise` est la place du siège en A08, gardée comme repère de calcul. Ce n'est pas la place du
fauteuil. Sans lui, déplacer le fauteuil changeait l'arrondi 32 bits de 81 pistes (0,0001 mm) ; avec lui, les clips restent identiques au bit près.

**Marche** : la cadence et la vitesse se changent ensemble (même facteur), sinon les pieds glissent. `marche` et `attente` n'ont pas la même
pose : **fondu de 0,25 s**, marche tenue à 0 ou 0,4 s du cycle (`marche_tenue_s`), les deux clips à l'arrêt et le personnage immobile. Un fondu à un autre
instant enfonce un pied jusqu'à 14 mm dans le sol. Les autres enchaînements sont exacts, sans fondu.

**Arrivée au fauteuil** : s'arrêter à 0,4 s du cycle (`arret_marche_s`), puis demi-tour sur place **par la gauche** (angle croissant
autour de +y glTF) ; par la droite, le bras traverse le fauteuil.

**Manga** : `personnage__manga_ferme` et `personnage__manga_ouvert`, enfants d'`os_main_R` : c'est la main droite qui prend le tome dans
`manga_haut`. 94 triangles, aplats, taille d'un tome du salon. L'application règle `visible` d'après l'extra `manga` de chaque clip
([apparaît, disparaît], en s) ; `visible_au_depart` vaut faux. La série de la bibliothèque reste complète.
À la fin de `se_lever`, le manga disparaît de la main (décision de Kévin, 2026-12-22).

**Contrôles** (`a08_personnage.log`), sur toutes les images : lignes `ANIMATION`, `AMPLITUDES`, `ENCHAINEMENT`, `FONDU`, `APPROCHE`,
`MANGA modèle`, puis `RELECTURE … animations` (chaque image des GLB brut et optimisé contre le calcul, tous les sommets).

**Piège** : ne pas poser les clés une à une avec des pistes NLA présentes (la première image est réévaluée avec les clips précédents) ;
garder les pistes constantes à l'export (`export_optimize_animation_keep_anim_armature`), sinon l'os revient au repos.
