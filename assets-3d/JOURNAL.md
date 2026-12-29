# Journal des assets 3D — Kevin's Room

Une entrée par étape : date, résumé, commande Blender, triangles, poids, écarts, leçons.

## 2026-12-28 — A12b : chaise et points de passage du bureau

**Résumé** : avec la chaise d'A12, on ne voyait que 12 % du buste du personnage assis, et sa tête traversait le dossier et l'appui-tête. Quatre chaises comparées ;
retenue : dossier bas (0,76 m au lieu de 1,24), sans appui-tête, dossier et montant de 4 cm chacun au lieu de 5, montant collé au dos du dossier. Deux points debout de plus :
`diplomes` et `competences`. Scripts `a12b_controle.py`, `a12b_apercus.py`, `lib/sieges.py`. CONVENTIONS §1, §2, §4, §5, §7, §8.

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option ; preuves dans `docs/rapports/A12b.md`.

**Mesures** : tête visible à 100 %, buste à 72,3 % ; aucune traversée sur `asseoir`, `lire`, `se_lever`. Zones cachées par le personnage debout : 0,16 % au plus.
Trajets à 0,319 m au moins des meubles. 6 114 triangles dessinés / 6 500 ; `bureau.glb` 786 804 o. `salon.glb` et `personnage.glb` inchangés.

**Écarts** : `avant.png` et les variantes utilisent des chaises sans AO.

**Leçons** : (1) la tête du personnage dépasse de 1,5 cm derrière son dos : un dossier plus haut que ses épaules la touche dès qu'il s'assoit ; (2) l'assise du bureau
avait 2 cm de profondeur libre de moins que celle du fauteuil : le buste entrait de 7 mm dans le dossier ; (3) tourner la chaise de 45° la rapproche à 0,525 m du
bureau, sous les 0,6 m exigés ; (4) un arrondi plus grand que la moitié de l'épaisseur d'un pavé crée des triangles aplatis que l'optimisation supprime, et
`verification.py` échoue : dossier de 4 cm, arrondi de 1,6 cm (`chanfrein_dossier`).

## 2026-12-26 — A12 : le bureau

**Résumé** : deuxième pièce finie. Bureau en L sur tréteaux dans l'angle nord-ouest, caisson, deux écrans allumés sur rehausseur, tour PC vitrée, lampe allumée,
lattes murales, chaise haute, pouf, tapis rond, trois diplômes neutres, panneau perforé, deux étagères, trois plantes, LED basse ; zones `projets`, `diplomes`,
`competences` ; quatre points de passage dont deux assis. Script `a12_bureau.py`, contrôle `a12_masquage.py`. CONVENTIONS §1, §4, §5, §6, §7, §8, §10.
Repris une fois après comparaison avec deux références (lumière, puis chaise, écrans, tapis et bois).

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option ; preuves dans `docs/rapports/A12.md`.

**Mesures** : 6 222 triangles dessinés / 6 500 (structure 844, meubles 2 404, petits objets 2 974 / 3 000), 93 primitives ; `bureau.glb` 789 856 o ;
textures 59,55 Mo avec le personnage, 60,16 Mo avec la géométrie / 64. Zones cachées à 0 %, aucun pixel commun. `salon.glb`, `personnage.glb` et maquettes inchangés.

**Écarts** : écrans, abat-jour et LED basse brillent sans éclairer (pas de lumière projetée dans le GLB) ; `src/lib/eclairage.ts` remplacerait l'émission des
objets cliquables. `a11/salon_nuit.png` change encore de quelques valeurs d'un niveau d'un rendu à l'autre (connu depuis A04b).

**Leçons** : (1) un cylindre de 24 côtés (15° entre faces) étire l'AO dépliée à 15° : 16 côtés pour le pouf ; (2) deux tréteaux trop près de l'angle se
confondent à l'écran : les écarter ; (3) un verre à alpha 0,35 éteint l'intérieur de la tour, 0,18 le laisse voir ; (4) une clé ajoutée à une pièce atteint aussi
sa maquette d'A00b : la figer (`figees_avant_a12`) et comparer tous les SHA avec ceux d'avant l'étape.

## 2026-12-22 — A11 : trois pochettes de face côte à côte, une face par nœud

**Résumé** : les trois pochettes du meuble vinyle, l'une derrière l'autre depuis A04, sont côte à côte (31,5 × 31,5 cm, 1 cm d'écart, Y −2,290 … −1,325).
Chaque face avant est un nœud à part, `salon__pochette_1_image` à `_3_image` : UV 0–1, matériau neutre propre à chacune, sans texture ni AO, extras
`pochette` et `rang` (1 à gauche depuis la caméra). `salon__pochettes` garde les tranches et les dos. Rien d'autre ne bouge. Contrôles nouveaux :
`_pochettes_controles` (écart, rangs, aucune devant une autre ni devant la platine) et, dans `verification.py`, un matériau par face.
Aperçus dans `apercus/a11/`, `apercus/a10/` est figé. CONVENTIONS §1, §4, §5, §6, §7, §8, §10, §12.

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option ; preuves dans `docs/rapports/A11.md`.

**Mesures** : petits objets 2 164 triangles / 3 000 (inchangé), `salon.glb` 817 440 o (+1 392), scène 60,10 Mo / 64 (inchangé), 59 primitives (+3).
Part visible des faces : 95, 100 et 88 %. Platine jamais masquée. AO commune redépliée, 66 → 67 px/m. L'atlas perd les trois faces dessinées
(occupé 381 px sur 512 au lieu de 502). `personnage.glb` inchangé.

**Écarts** : la rangée (96,5 cm) est plus longue que la place libre au sud de la platine (68 cm) : la troisième pochette passe derrière la platine,
qui cache 12 % du bas de sa face ; son couvercle fumé en assombrit 14 % de plus.

**Leçons** : (1) `gltf-transform optimize` fusionne les matériaux identiques, même de noms différents : trois teintes un peu différentes gardent trois
matériaux ; (2) un gros plan cadré sur les objets change de cadre quand ils bougent : le cadrer sur leur ancienne boîte pour un avant / après.

## 2026-12-22 — A10 : vinyles dans les deux cases de droite

**Résumé** : la colonne nord du meuble vinyle, vide et bien visible depuis A09, reçoit 7 blocs (200 pochettes) dans l'objet `vinyles` : case
du haut (1, 1), 4 blocs et un vide au milieu ; case du bas (1, 0), 3 blocs calés à droite et un vide à gauche. Les cases de gauche ne changent pas. Trois
clés nouvelles dans `maison.json` : `vide_avant_bloc`, `tranches` (morceau d'un bloc existant relu dans l'atlas), `miroir`. Aperçus dans
`apercus/a10/`, `apercus/a09/` est figé. CONVENTIONS §1, §4, §6, §7, §8.

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option ; preuves dans `docs/rapports/A10.md`.

**Mesures** : petits objets **2 164 triangles** / 3 000 (+84), `salon.glb` 816 048 o (+1 692), scène 60,10 Mo / 64, 56 primitives comme avant.
Atlas identique au bit près ; une seule AO change, la commune des petits objets, redépliée en entier : densité médiane 76 → **66 px/m**. Hors du
meuble vinyle, les aperçus du salon bougent de 9 niveaux au plus de jour, 11 de nuit. `personnage.glb` inchangé.

**Écarts** : l'atlas n'avait plus la place pour deux régions de plus : les tranches relisent en miroir celles de la case opposée en
diagonale. Le flanc des blocs relus prend la couleur de leur tranche du bord, et non la couleur `couverture` des blocs de gauche.

**Leçons** : un vide à gauche d'un bloc montre tout son flanc à la caméra, un vide à droite montre le fond de la case : au premier essai, les deux
flancs du même violet attiraient plus l'œil que les tranches.

## 2026-12-22 — A09 : fauteuil glissé vers le nord, meuble vinyle dégagé

**Résumé** : fauteuil de (−1,755 ; −1,7) à **(−1,755 ; −0,95)** Blender, soit glTF z 1,70 → 0,95 (décision de Kévin). Son wp est maintenant calculé
depuis le siège (`devant_m`), l'extra `assise` et `approche_fauteuil` suivent. Exception nommée `exceptions_fenetre` pour son dossier (0,95 m devant une
allège de 0,6 m) ; l'exception de passage avec le meuble vinyle reste, il y a toujours 0,35 m entre eux. Nouveau `a09_masquage.py`
(Python pur), en fin de chaîne. `apercus/a04b/`, `a05/` et `a08/` sont figés, `a05_personnage.py` sort de la chaîne. CONVENTIONS §2, §5, §8, §12, §13.

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option (codes 0, mêmes SHA) ; preuves dans `docs/rapports/A09.md`.

**Mesures** : façade du meuble vinyle cachée à **44,09 % avant, 0,00 % après**, personnage assis compris. `salon.glb` 814 356 o (+944), géométrie
identique ; cinq AO recuites changent (fauteuil, fenêtre, meuble vinyle, petits objets, structure). `personnage.glb` 336 960 o : seul
`approche_fauteuil.position` change. Scène 60,09 Mo / 64. Contrôles des sept clips : mêmes lignes qu'en A08.

**Écarts** : `sud_fauteuil` ne bouge pas : le trajet droit de l'apparition à la guitare passerait à 0,23 m du fauteuil.

**Leçons** : (1) un déplacement calculé par différence de deux places dans la pièce change d'arrondi 32 bits quand la place change : 81 pistes
d'animation différaient de 0,0001 mm ; le calculer dans un repère fixe (`animations.repere_assise`) ; (2) comparer le contenu
décodé, piste par piste, et pas seulement les contrôles, qui affichaient les mêmes chiffres.

## 2026-12-22 — A08 : animations du personnage, manga tenu

**Résumé** : `a08_personnage.py` remplace `a07_personnage.py` dans la chaîne. Sept clips à 30 images/s dans `personnage.glb` (`attente`,
`marche`, `marche_manga`, `prendre_manga`, `asseoir`, `lire`, `se_lever`) et deux nœuds manga portés par `os_main_R`. Tout est décrit dans
`maison.json` (`personnage.animations`, `manga`, `placements.approche`, neuf poses de passage). Nouveaux modules `lib/animation.py`,
`lib/manga.py`, `lib/controles_animation.py`. `apercus/a07/` est figé. Vidéos hors dépôt : `videos_a08.sh`. CONVENTIONS §13.

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option ; preuves dans `docs/rapports/A08.md`.

**Mesures** : 12 362 triangles / 12 500, GLB 336 956 o (brut 918 876 o), 1,73 Mo / 3, scène 60,09 Mo / 64. Sur les 688 images : pénétration
visible 4,54 mm au plus hors épaule, glissement 5,88 mm à 0,52 m/s, manga à 0,06 mm de la main. Relecture de l'optimisé : 0,37 mm.

**Écarts** : `marche` et `attente` ne se raccordent que par un fondu de 0,25 s, marche tenue à 0 ou 0,4 s du cycle ; petit saut pour monter
sur le fauteuil et en descendre (assise à 0,45 m, hanches à 0,50 m) ; à la caméra du salon, le corps cache presque toute la prise du manga.

**Leçons** : (1) poser des clés une à une avec des pistes NLA présentes réévalue la première image avec les clips précédents : écrire les
courbes d'un bloc ; (2) l'exporteur glTF retire les pistes constantes, et l'os revient alors au repos : les garder ; (3) comparer chaque
image du GLB relu à la source a trouvé ces deux fautes, que les contrôles de la source ne voyaient pas ; (4) l'ouverture du pied se tourne
autour de la cheville, pas du point d'appui, sinon le pied glisse de 10 mm quand l'appui passe du talon à la pointe.

## 2026-12-22 — A07b : point de passage devant la bibliothèque

**Résumé** : nouveau wp `bibliotheque` du salon en (−2,309 ; 2,75) Blender, face aux mangas (`rotation_deg` −90), relié à
`apparition`, `fond` et `fenetre`. Dans le GLB : `salon__wp_bibliotheque`, avec les extras `regard` et `rotation_y_deg`, contrôlés par
`verification.py`. `personnage.placements.manga` renvoie à ce point : une seule source. CONVENTIONS §2, §5 et §13.

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option (codes 0) ; preuves dans `docs/rapports/A07b.md`.

**Mesures** : 0,321 m de la bibliothèque, au point et sur les trois trajets (0,3 exigé). `salon.glb` 813 412 o (+236), 47 nœuds ;
géométrie, textures et AO identiques. `personnage.glb` inchangé. Seul aperçu modifié par l'étape : `a04b/plan_salon.png`.

**Écarts** : `a07/fauteuil_choix.png`, `a07/short_avant_apres.png` et `a07/salon_debout.png` ont chacun deux rendus possibles (5 à
10 pixels, 1/255), déjà avec le code d'A07 ; même genre d'instabilité que `a04b/salon_nuit.png`.

**Leçons** : (1) dans un bloc figé, `null` retire un point ajouté après l'étape archivée ; (2) avant d'accuser une modification
d'un SHA qui bouge, rejouer le rendu avec le code commité, dans une copie hors dépôt.

## 2026-12-22 — A07 : squelette, poids et poses du personnage, entrejambe du short

**Résumé** : `a07_personnage.py` remplace `a06_personnage.py` dans la chaîne. Short d'un seul tenant (plus de V du bassin),
squelette de 29 os tiré de Rigify et recopié dans une armature d'export, poids par règles, sept poses en angles dans
`maison.json`, `personnage.glb` skinné sans animation. Carte de normales en WebP sans perte. Nouveaux modules
`lib/squelette.py` et `lib/controles_pose.py`. `apercus/a06/` est figé. CONVENTIONS §13.

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option ; preuves dans `docs/rapports/A07.md`.
Empreinte de géométrie de V2 : `feccd79618115e77` (6 408 sommets, 71 pièces).

**Mesures** : **12 268 triangles** / 12 500, 12 appels de dessin, 1 skin, GLB 199 688 o (brut 603 080 o), **1,62 Mo** / 3, scène
59,99 Mo / 64. Relecture : toutes les poses à 0,058 mm au plus de la source. Pénétration visible 4,31 mm au plus
hors de l'épaule (manche dans le sweat : jusqu'à 45 mm, emboîtement voulu). Section :
coude −9 %, hanche −15 %, genou −5 %. Corrélation normale / hauteur dans les îlots : R 0,930, V 0,956.

**Décision de Kévin** : lecture au fauteuil en `assis_allonge` ; `assis_bord` sert de passage pour s'asseoir.
Manga pris dans la série haute (`manga_haut`). Point devant la bibliothèque accepté : (−2,309 ; 2,75), à ajouter au salon avant A08.

**Écarts** : pieds à 26 cm du sol dans `assis_bord` ; épaule simple (manche qui tourne dans le sweat) ; à la caméra du salon, la tête
cache la main de `manga_bas`.

**Leçons** : (1) un os intermédiaire à demi-rotation garde le volume d'un pli bien mieux qu'un fondu plus large ; (2) mettre la
torsion du bras à l'épaule, jamais au coude ni au poignet ; (3) des sommets soudés entre deux côtés doivent avoir les mêmes
poids des deux côtés ; (4) corréler une carte de normales à sa hauteur seulement à l'intérieur des îlots UV ; (5) `quantize()`
copie le skin et laisse l'original : retirer les skins orphelins.

## 2026-12-22 — A06 : personnage fini (V2), carte de normales, premier personnage.glb

**Résumé** : V2 finie par script (`a06_personnage.py`, `lib/personnage.py`, bloc `personnage.details`) : bonnet plus
ample à 24 côtes larges (choix de Kévin ; 36 au premier essai), mains à quatre doigts groupés et pouce, baskets
montantes (languette, lacets, œillets, coutures), plis, coutures et bords côtelés du sweat, poches et rabats bombés, short #2E2E33, verres 0,13 × 0,108 T. Une carte de
normales 512² (OpenGL) calculée depuis des reliefs en mètres. Export en quatre maillages : tête et mains rigides, corps
à déformer en A07. Pas de squelette, pas d'AO (3 Mo dépassés). A05 garde ses valeurs (`figees_avant_a06`).
CONVENTIONS §13.

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option ; preuves dans `docs/rapports/A06.md`.
Empreinte de géométrie de V2 : `bf0d881442c6aca0` (6 216 sommets, 72 pièces).

**Mesures** : **11 940 triangles** / 12 000, 12 appels de dessin, GLB 111 720 o (brut 499 072 o), **1,58 Mo** de
mémoire graphique / 3, scène salon + personnage 59,94 Mo / 64. Relecture après optimisation : 0,058 mm. Pénétration
maximale 1,05 mm. Clarté OKLab de jour : sweat 0,312, short 0,368, bonnet 0,831 (ΔE au sol 0,208, au mur 0,030).

**Écarts** : côtes du bonnet encore discrètes à la caméra du salon de jour (3,5 px chacune) ; visage et verres noirs
de nuit ; V du bassin visible entre les jambes du short.

**Leçons** : (1) le WebP avec pertes efface les reliefs de quelques texels : élargir le motif, pas la carte ;
(2) une étape archivée se protège par des valeurs figées avant de toucher au bloc qu'elle lit ; (3) le test « à
l'intérieur » par la seule normale la plus proche se trompe près d'un bord : le confirmer par parité de rayons ;
(4) relire le GLB optimisé contre la géométrie construite, pas seulement contre le brut.

## 2026-12-21 — A05 : silhouette et style du personnage, trois variantes, V2 retenue, bonnet

**Résumé** : personnage original au style figurine de collection, modélisé par script (`lib/personnage.py`,
`a05_personnage.py`), en **trois variantes de proportions** à la même tenue (sweat noir ample à col rond, short
cargo noir à poches à rabat, chaussettes blanches mi-mollet, baskets montantes bleues à semelle et bout clairs) et
aux mêmes lunettes (monture épaisse noire, verres orange opaques) : **V1** 1,10 m / 3 têtes, **V2** 1,25 m /
3,5 têtes, **V3** 1,40 m / 4,5 têtes. **Kévin a retenu V2** (`personnage.variante_retenue`). Après les premiers
aperçus, il a écarté la coupe wolf cut bouclée (53 mèches en tubes) : la tête porte maintenant un **bonnet en
maille qui couvre tout le crâne, sans cheveux qui dépassent** (coque qui suit le crâne, bord au ras de la monture
devant et sur les oreilles, revers en bourrelet ; crème #EDE9E0, choix de Kévin, comme la semelle). La tête, qui n'est plus cachée,
a été lissée (profil interpolé en cubique monotone, 22 anneaux × 32). Pas de squelette, pas d'export, pas de
texture. Nouveau bloc `personnage` de `maison.json` ; CONVENTIONS §13 ; `reconstruire.sh` : `a05_personnage`
après `a04_salon`, `apercus/a05/`. Reprises : `napkin.md` déplacé (mv) en `.claude/skills/napkin/SKILL.md`,
`.gitignore` racine créé avec `.claude/napkin.md`. Archives hors dépôt : première version Rigify
(`~/kevin/a05_ancien_rigify/`, utile en A07) et version à cheveux (`~/kevin/a05_ancien_cheveux/`).

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option → codes 0 ; mêmes SHA entre les deux
passages et avec les références (`~/kevin/a05_references/`), sauf `apercus/a04b/salon_nuit.png` (instabilité
connue d'A04b). Empreintes (deux constructions identiques) : V1 `e4a22a76fecd0ec3`, V2 `45d51b2f9821dbd5`, V3
`0551db91e0200249` (6 600 sommets, **13 072 triangles** chacune, 36 pièces).

**Contrôles** : hauteurs exactes (1,1000 / 1,2500 / 1,4000 m), têtes mesurées 3,00 / 3,50 / 4,50 ; pénétration
hors emboîtements voulus 0,00 mm ; verres devant le visage (14,8 à 17,4 mm), touchés par 100 % des rayons de face
et de 3/4. V2 : pieds dans le vide dans le fauteuil (+26,9 cm), bras levé 1,293 m (atteint le bas de la série
haute de mangas). Clarté OKLab dans `salon.png` : sweat 0,311, short 0,325, **bonnet 0,834 (ΔE au sol 0,209, au mur 0,057)**,
verres 0,724 ; sol 0,637, mur 0,777.

**Leçons** : (1) une coupe par sommets dans une tranche rate les lofts à anneaux espacés : couper les arêtes par
le plan ; (2) les rayons de visibilité doivent viser un point du verre lui-même ; (3) une forme cachée (crâne sous
les cheveux) peut être grossière : dès qu'elle se montre, la lisser (profil interpolé, anneaux resserrés aux
pôles) ; (4) des branches de lunettes droites ressortent derrière un bonnet ajusté : les raccourcir ; (5) ne jamais
modifier un script pendant que `reconstruire.sh` tourne.

## 2026-12-21 — A04b : fenêtre ouest agrandie, bibliothèque décalée

**Résumé** : fenêtre ouest du salon **2,6 × 1,9 m** (au lieu de 2,0 × 1,4), allège **0,6** (0,9), haut à 2,50 m,
bord sud gardé à Y −1,0, centre Y +0,3 ; menuiserie aux mêmes profils avec **deux traverses par battant**
(6 carreaux de 1,12 × 0,503 m, `traverses` de l'ouverture, `style_coupe.fenetre.profil_traverse` 6 cm), vitre en
un quadrilatère par carreau. **Bibliothèque** et mangas poussés dans l'**angle nord-ouest**, à 5 cm du mur nord (Y 2,55 … 3,45 ; décision
de Kévin après un 1er passage à +0,60 m) ;
tringle (0,3 ; 2,65), 2,74 m, supports à ±1,25 ; rideaux à **11 plis** par pan et **0,36 m** empilés (densité
d'A04 gardée) ; wp `fenetre` en (−2,2 ; 0,3) ; zone `manga` recalculée. Rien d'autre ne bouge. Code :
`maison.figer()` et bloc `figees_avant_a04b` (a00b_test et a01_salon gardent l'ancienne fenêtre et l'ancien wp),
traverses dans `maison.menuiseries`, `a04_salon.py` (aperçus dans `apercus/a04b/`, `coin_bibliotheque.png`, plus de
`coin_tele` ni d'`objets`), `verification.py` (pose de `__fenetre` et `__vitre`), `reconstruire.sh`
(`apercus/a04` dans `FIGES`).

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option → codes 0 ; 119 SHA, tous identiques
entre les deux passages **sauf `apercus/a04b/salon_nuit.png`** (22 pixels sur 921 600 à 1 niveau près, d'un
rendu à l'autre : voir le rapport). Hors du salon, tout est identique aux références (a00b, a01 et
`blend/a01_salon.glb`, maquettes, extérieur, C04, C09, archives a00b à a04). Empreinte A04b `da2c9e327153e511`
(34 objets, 6 452 triangles). `salon.glb` 807 444 → **813 176 o** (brut 7 520 108 o) ; structure 824 → 1 008
triangles ; petits objets 2 016 → **2 080 / 3 000** ; mémoire graphique **58,0 Mo** (inchangée).

**AO** (A04 rejoué hors du dépôt, comparaison pixel à pixel) : changent statique, fenêtre, bibliothèque, AO commune
(attendu) et, sans avoir bougé, chapeau (1,5 % des pixels), meuble vinyle (6,9 %, ≤ 9 niveaux), fauteuil (0,8 %,
≤ 2 niveaux) : à moins d'1 m (distance de l'AO) du mur qui s'ouvre plus bas. Canapé, tapis, meuble télé :
identiques au bit près.

**Lumière** : sol devant la fenêtre L 0,643 → 0,648, mur ouest 0,780 → 0,778 (OKLab, mêmes points visibles dans
les deux) ; lin de jour L 0,701 (0,703), fermé de nuit 0,277 (0,240 : plus de tissu près de la LED).

**Leçons** : une valeur partagée entre une étape archivée et la chaîne se fige sous une clé nommée, lue par un
interrupteur appelé dans `main()` (jamais à l'import : `a04_salon` importe `a01_salon`). Pour garder les sorties
au bit près, le cas sans traverse garde exactement l'ancien calcul (par prudence : un calcul équivalent mais
réordonné peut différer d'un arrondi).
Rapport : `docs/rapports/A04b.md`.

## 2026-12-16 — A04 : fin du salon, ce qui ne se clique pas

**Résumé** : tringle noire et **rideaux de lin #BFAE8E** à la fenêtre ouest, **deux états dans le GLB** (forme
de base = ouverts, morph target `ferme` à poids 0 ; extras `rideau`, `etat_defaut`, `morph`, `jour`, `nuit`) ;
deux affiches 50 × 70 dans un cadre noir (images à part, UV 0–1, sans AO, compositions abstraites générées) ;
plante basse au sud-est (pot de terre cuite, 18 feuilles opaques) ; 3 pochettes de face sur le meuble vinyle
(zone `musique`) ; 5 boîtiers de jeux dans la niche du meuble télé (zone `jeux_video`). Code : nouveaux types et
supports `mur` / `tringle` dans `lib/petits_objets.py` (contrôles en Python pur, rideaux dans les deux états,
masquage par la plante), `a04_salon.py` (remplace `a03_salon` dans la chaîne ; `a03_salon.main()` s'arrête en
erreur). Rien d'autre ne bouge (gros meubles, objets d'A03, palette, structure, caméra, LED, wp, zones : seules
`musique` et `jeux_video` grandissent). `apercus/a03/` devient une archive figée ; aperçus dans `apercus/a04/`.

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option → codes 0, 119 SHA identiques entre les
deux ; références d'avant A04 intactes sauf `salon.glb` (brut et optimisé). Empreinte A04 `bb004dbca0b31bd0`
(34 objets, 6 204 triangles). AO de la structure et des meubles identiques au bit près à A03 ; AO commune et
atlas changés (6 nœuds de plus dans l'AO, densité 115 → 76 px/m). `salon.glb` 755 388 → **807 444 o** (brut
7 502 052 o) ; petits objets **2 016 / 3 000 triangles** (rideaux 288, plante 372) ; mémoire graphique 56,1 →
**58,0 Mo** (+ 2 images d'affiches 360 × 504 ; atlas toujours 512²).

**Teintes** (ΔE OKLab, aplats identiques après WebP) : lin / tapis moyen 0,038, / fond du tapis 0,127, / mur
0,150, / sol 0,159 ; feuille #3E8A3A / tissu **0,078** (chroma 0,138 contre 0,07), / sol 0,158 ; pot / sol 0,076.
Dans les aperçus : lin de jour L 0,703, rideaux fermés de nuit L 0,240.

**Leçons** : l'échantillonnage des faces « m × m d'après le plus long côté » explose sur les bandes longues et
fines (pli de rideau 2,45 m × 1 cm : 540 000 points, mesures de 30 min) : rangées parallèles au plus long côté
(≈ aire / pas² points, 3 s) et pas de mesure plus fin (`pas_mesure`) pour avoir plusieurs points par pixel. Un
morph target Blender (shape key) passe tel quel `gltf-transform optimize` et meshopt (POSITION i16, NORMAL i8).
Rapport : `docs/rapports/A04.md`.

## 2026-12-16 — A03 : petits objets des hobbys du salon

**Résumé** : guitare électrique (corps #9B2335) sur support en A au sol dans `place_guitare` ; téléviseur
1,12 × 0,65 m (dalle `salon__ecran` à part, UV 0–1, éteinte, sans émissif), console **debout**, manette sur le
meuble télé ; platine (couvercle fumé à part) sur le meuble vinyle ; vinyles (7 blocs) et mangas (8 séries,
tranches dessinées sans texte) dans leurs cases. Code : `lib/petits_objets.py` (modèles réutilisables, contrôles
purs, construction), `a03_salon.py` (remplace `a02_salon` dans la chaîne ; `a02_salon.py` devient un module et
son `main()` s'arrête en erreur). Valeurs dans `maison.json` (`style_petits_objets`, `pieces[salon].petits_objets`,
3 wp nouveaux : `sud_fauteuil`, `guitare`, `tele`). Zones de clic nouvelles `guitare` et `jeux_video` ;
`manga` et `musique` agrandies aux objets. AO commune 512 px (une cuisson, 8 nœuds). `apercus/a02b/` devient une
archive figée ; aperçus dans `apercus/a03/`.

**Commande** : `bash assets-3d/reconstruire.sh --zero` puis sans option → codes 0, mêmes SHA entre les deux ;
`c04.sh`, `c09.sh` : codes 0, SHA de référence. Empreinte A03 `7246b7b933d30b34` (25 objets, 5 348 triangles) ;
AO de la structure et des meubles identiques au bit près à A02b. `salon.glb` 677 076 → **755 388 o** (brut
7 364 928 o) ; petits objets **1 160 / 3 000 triangles** ; mémoire graphique 53,3 → **56,1 Mo** (+ AO commune et
atlas, 512² chacun).

**Teintes** : guitare #9B2335 (OKLab L 0,458, chroma 0,155 ; aplat, identique après WebP) ; ΔE OKLab au bois
0,131, au sol 0,183, au tissu 0,214, au mur 0,469. Dans les aperçus : jour L 0,522 chroma 0,140, nuit L 0,064
chroma 0,023 (presque noire sous la LED seule).

**Leçons** : la mesure de teinte par projection doit exclure les pièces posées sur la surface mesurée (plaque,
micros) et les pixels de bord : premier chiffre faux (L 0,624). La séparation d'axes sur enveloppes convexes
suffit pour prouver « aucun volume commun » sans Blender (69 pièces en ≈ 1 s). Rapport : `docs/rapports/A03.md`.

## 2026-12-15 — A02b : correctif d'A02 (réponses de Kévin aux 7 questions)

**Résumé** : aucun nouvel objet ; `salon.glb` seul change (brut et optimisé).
- Q7 d'abord, seule : angle de lissage des chanfreins (`style_meubles.modeles.lissage` : 30° chanfrein droit,
  50° pavés arrondis en tissu, limite du Bevel 30°) et écart de 3 mm entre blocs de livres
  (`modeles.bibliotheque.livres.ecart`) passés dans `maison.json` : `salon.glb` **identique au bit près**
  (`d5ad5482…`), les 85 SHA (GLB et PNG) inchangés ;
- palette sauge et crème (décision de Kévin) : tissu **#556B4D**, tapis fond **#E6D7B9**, losanges et filet
  **#6F8464**, bord **#556B4D** ; bois, parquet, murs, fenêtre, LED et caméra inchangés ;
- fauteuil à **0,35 m** du meuble vinyle (X −1,505 → −1,755) ; **exception nommée** `salon.exceptions_passage`
  (fauteuil ↔ meuble vinyle), le seuil de 0,6 m reste pour toutes les autres paires ; wp `fauteuil` suit
  (−0,68 → −0,93 ; −1,7) ; contrôle nouveau : place de la guitare **atteignable** (grille de 5 cm des positions
  du personnage reliées à l'apparition) ;
- **pose assise** : extra `assise` (meuble, hauteur_m, point et regard glTF, rotation_y_deg) sur `__wp_fauteuil`
  et `__wp_canape`, calculé depuis le siège dans `maison.json` (`maison.pose_assise`), contrôlé par
  `verification.py --assises 2` ;
- `cible` = `manga` / `musique` et budget des gros meubles 4 000 triangles **validés** (CONVENTIONS §5, §7) ;
- aperçus dans `apercus/a02b/` ; `apercus/a02/` devient une **archive figée** (liste `FIGES` de
  `reconstruire.sh` : contrôlée, jamais effacée ni refaite).

**Commande** : `bash assets-3d/reconstruire.sh --zero` (368 s) puis sans option (135 s) → codes 0, mêmes SHA entre
les deux passages ; `c04.sh`, `c09.sh` : codes 0, SHA de référence. Empreinte A02b `781e16e7a18ebf00` (13 objets,
4 164 triangles). `salon.glb` 658 996 → **673 600 o** (brut 7 115 100 o) ; triangles des meubles 3 316 / 4 000 ;
mémoire graphique 53,3 Mo (inchangée).

**Teintes mesurées après WebP** (ΔE OKLab) : tissu / sol **0,138** (A02 : 0,074), tissu / bois 0,125, tapis
(moyenne) / sol 0,203, fond du tapis / sol 0,287, **fond du tapis / mur 0,033**, **bord du tapis / tissu 0,005**.
Nuit : clarté OKLab du canapé 0,173 (A02 : 0,217), chroma 0,034 : silhouette lisible, couleur éteinte.

**Suite (réponses aux 5 questions)** : tissu #556B4D → **#5F7A55**, bord du tapis #556B4D → **#3F5039** ; fond
#E6D7B9, losanges et filet #6F8464, un seul point d'assise au canapé : inchangés ; `apercus/a02/` reste l'archive
figée, `apercus/a02b/` refait en place. Seules les teintes de `maison.json` changent (aucune géométrie, aucun
contrôle nouveau). `--zero` (428 s) puis sans option (161 s), `c04.sh`, `c09.sh` : codes 0 ; seuls `salon.glb`
(brut et optimisé) et les 6 aperçus d'`a02b` changent, mêmes SHA entre les deux passages ; 13 objets, 4 164
triangles. `salon.glb` 673 600 → **677 076 o** ; mémoire graphique 53,3 Mo. Mesuré après WebP (ΔE OKLab) :
tissu / sol 0,138 → **0,111**, tissu / bois 0,125 → **0,169**, bord / tissu 0,005 → **0,140**, bord / sol
0,141 → 0,215, motif / tissu 0,102 → **0,056**, fond / mur 0,033. Canapé dans les aperçus : jour L 0,555 →
0,597 ; nuit L 0,173 → **0,187**, chroma 0,034 → 0,037 (A02 : 0,217 / 0,066) : gain faible, le vert reste olive
sombre sous la LED à 2700 K.

**Leçons** :
- sortir une constante du code vers `maison.json` se prouve par un SHA identique avant tout autre changement ;
- un aperçu dont l'étape a été remplacée devient une archive : il ne doit plus être effacé par `--zero` ;
- une couleur froide et sombre (vert sauge) sous une LED à 2700 K perd presque toute sa chroma : juger la nuit
  avant de valider une palette.

## 2026-12-15 — A02 : gros meubles du salon

**Résumé** : le salon d'A01 (structure inchangée) reçoit ses six gros meubles, dans `export/salon.glb` (un nœud
par meuble) :
- `maison.json` : `style_meubles` (jeu au mur, passage minimal 0,6 m, rayon du personnage 0,3 m, budget, AO,
  teintes, modèles paramétrés de chaque type, règle de l'AO commune des petits objets pour A03) et
  `salon.meubles` (dimensions, position, rotation, `ao_px`, mur d'appui, zone de clic), `salon.place_guitare` ;
- `lib/meubles.py` (nouveau) : description pure des meubles en pavés (siège, bibliothèque, cases, meuble bas,
  tapis), contrôles chiffrés sans Blender (emprise, aucun volume commun, passages, fenêtre, place de la guitare,
  dégagement des points de passage et des trajets), construction Blender et zones de clic ;
- `lib/materiaux.py` : trois matériaux **procéduraux maison** (`bois_meuble`, `tissu`, `tapis_salon`), cartes
  au choix par matériau, rugosité constante possible, images non carrées ;
- `scripts/a02_salon.py` (nouveau) : reprend la structure d'`a01_salon`, ajoute meubles, zones, points de
  passage, cuit une AO par meuble, exporte `salon.glb`, aperçus `apercus/a02/` ;
- `a01_salon.py` n'exporte plus son brut qu'en `blend/a01_salon.glb` (aperçus A01 identiques) ;
  `verification.py` contrôle les meubles (`--meubles`) et les zones de clic ; `reconstruire.sh` enchaîne a02.

**Disposition** : coin salon sur le mur ouest (bibliothèque au nord de la fenêtre, meuble vinyle au sud,
fauteuil tourné vers la pièce à 0,6 m devant le vinyle, place de la guitare libre au sud du vinyle) ; coin télé
au nord-est (meuble télé contre le mur nord, canapé face à lui dos au côté ouvert, tapis sous l'avant du canapé).
Rien devant la fenêtre sur 1 m.

**Commande** : `bash assets-3d/reconstruire.sh --zero` (392 s) puis sans option (143 s) → codes 0, les 36 SHA
(GLB et PNG) identiques entre les deux passages ; `c04.sh`, `c09.sh` : codes 0, SHA de référence. Seuls
`salon.glb` (brut et optimisé) changent ; maquettes A00b, extérieur et aperçus A01 identiques au bit près.
Empreinte A02 `21e9278d202e2fdc` (13 objets, 4 164 triangles).

**Salon** : structure 824 triangles (inchangée), meubles **3 316** (budget proposé 4 000) ; GLB 282 600 →
**658 996 o** ; mémoire graphique 39,8 → **53,3 Mo** (≈ 10,7 Mo laissés pour A03).

**Leçons** :
- l'exporteur glTF fond AO et rugosité en une image ORM par matériau : un matériau partagé par plusieurs meubles
  doit avoir une rugosité constante, sinon chaque meuble ne garde pas sa propre AO ;
- contrôler la disposition en Python pur (pavés, distances) avant Blender : les erreurs de placement sortent en
  une seconde au lieu d'une cuisson ;
- sur une vue de dessus, un soleil vertical blanchit le dessus des meubles (reflet) : l'incliner de 30° ; les
  annotations ne doivent pas porter d'ombre.

## 2026-12-15 — A00c : murs extérieurs bleus (#B9DCF9)

**Résumé** : les murs extérieurs de la maison (façades et pignons) passent du blanc cassé au **bleu clair
#B9DCF9** pour détacher la maison du sable ; les murs intérieurs des pièces gardent #E3DED6.
- `maison.json` : `exterieur.mur` = { `couleur` #B9DCF9, `materiau` `mur_briques_exterieur` } ;
- `lib/materiaux.py` : **variante** `mur_briques_exterieur` (`variante_de: mur_briques`) : même source, même
  cuisson, cartes relues dans le cache de `mur_briques` (normale, rugosité, hauteur, mortier identiques au bit
  près), seule la couleur source est teintée ;
- `a00b_test.py` : murs et pignons de l'extérieur avec `MAT_mur_briques_exterieur` ;
- `scripts/a00c_apercus.py` (dans la chaîne, après a00b_test) : aperçus `apercus/a00c/`, lignes `CONTRASTE`.

**Teinte** : #BDE0FE demandé (bleu à 254/255) écrêtait **50,5 %** des pixels (≤ 1 % exigé). Premier passage avec
une dérogation, puis **décision de Kévin (2026-12-15) : #B9DCF9** (clarté OKLab × 0,985, écart 0,013 à
#BDE0FE) : 0,22 % écrêtés, corrélation des clartés 1,0000, joints 1,110 → 1,107 ; dérogation retirée du code.

**Commande** : `bash assets-3d/reconstruire.sh --zero` (401 s, recuisson du mur : PNG identiques au bit près),
puis sans option (102 s) → codes 0, mêmes SHA (GLB et PNG). `c04.sh`, `c09.sh` : codes 0, SHA de référence.
Seuls `exterieur_test.glb` (brut et optimisé) et `apercus/a00b/exterieur.png` changent ; `salon.glb` identique.

**Extérieur** : GLB 365 460 → **367 364 o** ; mémoire graphique **39,1 Mo** (inchangée, 7 images) ; couleur
mesurée après WebP **#B9DCF9** (écart OKLab 0,0000).

**Leçons** :
- une teinte très claire et saturée sature un canal : mesurer l'écrêtage AVANT de la fixer (essai sur
  `couleur_source` du cache, sans toucher la chaîne) ;
- variante de teinte = relire la cuisson de la base, ne pas recuire (4 min épargnées, cartes identiques) ;
- en rendu AgX sous soleil chaud, le bleu clair ressort nettement plus gris (chroma OKLab 0,055 en texture,
  0,019 dans l'aperçu de jour).

## 2026-12-14 — A01 : salon en coupe fini et vide

**Résumé** : premier GLB « réel », `export/salon.glb` (pièce vide, sans meuble ni objet) :
- sol **`sol_lames`** procédural maison (numpy, aucune source) : 20 rangs de 15 cm × 2 lames sur une
  répétition de 3 m (14 cm demandés d'abord, 15 cm décidés par Kévin pour un nombre entier de rangs), sens est-ouest, #A8754A calé en OKLab, clarté ± 8 % par lame, fil, joints de 3 mm en creux ;
- plinthes blanc cassé 8 × 1,5 cm (dans `__statique`), fenêtre ouest à deux battants brun #3B2A22 avec appui
  (`salon__fenetre`, AO 256 px), vitre en alpha blend sans AO (`salon__vitre`, extra `vitre`) ;
- AO : statique 1024, chapeau 256, fenêtre 256 ; contrat v2 complété (§5 : `__fenetre`, `__vitre`) ;
- code commun d'a00b déplacé dans `lib/coupe.py` (les maquettes A00b gardent leurs SHA au bit près) ;
- `maison.json` : `style_coupe.sol.lames`, `plinthe`, `fenetre`, `ao_px`, salon `etat: construite`, 3 wp ;
- `verification.py` : fenêtres et vitres, transmission interdite, repli « pentes fortes » pour la normale.

**Commande** : `bash assets-3d/reconstruire.sh --zero` (5 min 34, dont la recuisson du mur), puis sans option
(1 min 36) → codes 0, mêmes SHA (5 GLB, 15 PNG). C04, C09 et les 4 maquettes identiques à la référence.

**Salon** : 824 triangles (fenêtre 572), GLB 282 600 o, mémoire graphique 39,8 Mo ; AO du chapeau en 256 px :
414 o et 0,35 Mo au lieu de 5,59 Mo.

**Décisions de Kévin (2026-12-14)** : lames de 15 cm (20 rangs exacts, reconstruit et recontrôlé), répétition
de 3 m gardée (lames de 1,2 à 1,8 m), fil du bois gardé (à revoir en finition après A02), gros plans en
1024 × 576 validés, vitre #D6ECE8 alpha 0,25 validée à titre provisoire (à revoir dans le viewer web), wp
`fond` et `fenetre` à revoir avec les meubles d'A02.

**Leçons** :
- WebP (chroma 4:2:0) écrase les pentes rares du canal R d'une normale : les joints de bout du parquet
  (≈ 1 % des pixels) ne suffisaient plus à prouver la convention OpenGL. Arrondi des bords porté à 4 mm et
  contrôle de repli sur les pentes les plus fortes ;
- un joint posé sur le bord de la texture casse le raccord : décaler les rangs d'une demi-largeur ;
- toucher `materiaux.py` change la clé du cache et recuit le mur (≈ 4 min), au bit près identique.

## 2026-12-14 — A00b suite : extérieur 8 × 6 m, LED par ambiance, fenêtres validées

**Résumé** (réponses de Kévin aux questions 2 à 5 d'A00b ; le premier passage est commité en `7c1578f`) :
- fenêtres des trois pièces validées telles quelles ;
- extérieur agrandi de 6 × 5 à **8 × 6 m** (porte au sud à droite, X +2,0 ; fenêtres du salon et de la chambre
  au sud, X −2,0 ; bureau à l'est) ; sol provisoire défini par sa marge (5 m / 5,5 m, soit 18 × 17 m) ; enseigne
  au-dessus de la porte ;
- `ortho_hauteur` des entrées **calculée** (fenêtre + 0,8 m de chaque côté, 16:9, marge 8 %) au lieu de 2,6 m ;
- LED : `led_ambiances` remplacée par **`led_intensite`** = jour 0,1, crépuscule 0,6, nuit 1,0 (facteur de la
  force émissive et de la puissance des lumières), en extra sur `__led` et `__lumiere_led_*` ;
- `verification.py` contrôle `led_intensite` et la position, la vue et l'`ortho_hauteur` des entrées ;
- nouvel aperçu `led_jour.png` ;
- règle notée : AO du chapeau en 256 px à partir d'A01 (rien ne change en A00b).

**Commande** : `bash assets-3d/reconstruire.sh --zero`, puis sans option → mêmes SHA-256 (4 GLB, 9 PNG).
C04 et C09 identiques à la référence.

**Extérieur** : `ortho_hauteur` 12,819 m (cible Z 3,359) ; entrées salon 4,345 m, bureau 4,074 m, chambre 4,158 m ;
164 triangles ; GLB 365 460 o ; mémoire graphique 39,1 Mo. Pièces : 185 616 / 187 016 / 186 664 o (extra
`led_intensite`), aperçus et `led_nuit.png` inchangés au bit près.

**Leçon** : un heredoc zsh sans guillemets interprète les backticks du Markdown (commande échouée, rien
d'écrit) : toujours `<<'EOF'`.

## 2026-12-14 — A00b Socle v2 : trois pièces en coupe et scène extérieure

**Résumé.** Passage du socle en **version 2** (décisions de Kévin) : plus de maison à deux étages, mais **trois
pièces indépendantes** (salon 6 × 7 m, bureau 4,5 × 4,5 m, chambre 5 × 5 m), chacune dans sa scène, son GLB et
son repère (origine au centre du sol fini), en diorama **« mur coupé »** : deux murs de fond (nord, ouest) de
0,3 × 2,8 m posés hors de l'emprise, chapeau brun #3B2A22 en nœud séparé, bande LED émissive #FFA957 (≈ 2 700 K)
sous le chapeau, sol bois uni sur une dalle de 0,2 m visible sur les bords coupés (sud, est), chanfreins de 1 cm.
Plus une **scène extérieure** provisoire (volume 6 × 5 m, deux étages suggérés, toit violet, sol plat) avec la
caméra de vue d'ensemble, une entrée par pièce et l'ancre de l'enseigne. `maison.json` version 2, `lib/maison.py`
réécrit (pièces, éléments, ouvertures, cadrage `ortho_hauteur`, contrôles v2), `verification.py` au contrat v2,
`materiaux.materiau_emissif`, `reconstruire.sh` (chaîne `a00b_test`, `--zero` limité à ses produits).
`a00_test.py` (v1) gardé mais retiré de la chaîne. Maquettes `export/{salon,bureau,chambre,exterieur}_test.glb`,
8 aperçus `apercus/a00b/`. Détail : `docs/rapports/A00b.md`.

**Commande** (deux exécutions, la première avec `--zero` → mêmes SHA-256 pour les 4 GLB et les 8 PNG) :

```bash
bash assets-3d/reconstruire.sh --zero
```

**Triangles / poids / mémoire** : structure 216 triangles par pièce (statique 140, chapeau 56, LED 20), 164 pour
l'extérieur (budget 3 000) · GLB 185 552 / 186 952 / 186 600 o (pièces), 364 540 o (extérieur) ; budget 1,5 Mo ·
mémoire graphique 28,0 Mo par pièce (5 images 1024²), 39,1 Mo pour l'extérieur ; total des trois pièces 559 104 o
et 84 Mo si toutes résidentes (à surveiller).

**Caméras** (azimut 45°, élévation 30°, 16:9, marge 8 %) : `ortho_hauteur` salon 8,817 m, bureau 7,134 m,
chambre 7,554 m, extérieur 11,406 m ; cible à Z 1,422 m dans les pièces (centrage vertical), 3,286 m dehors.
Élévation de 30° confirmée par Kévin (la pièce occupe ≈ 61 % de la largeur du 16:9 : accepté).

**Écarts / leçons**
- `appliquer_modificateurs` remplace le maillage de l'objet : relire `obj.data` après (sinon « StructRNA of type
  Mesh has been removed »).
- La différence booléenne EXACT ajoute un emplacement de matériau vide (outil sans matériau) : nettoyé avant
  la cuisson (`nettoyer_emplacements`).
- Lampes d'aperçu posées au centre de la bande LED (volume fermé) : elles s'y occultaient (`led_nuit` noir) ;
  avancées de 4 cm.
- `avec_ao` nomme les copies `MAT_<matériau>__<scène>_<rôle>` (sinon `.001`, `.002` d'une pièce à l'autre).
- L'AO du chapeau a une moyenne de 0,44 sur l'image : îlots fins dans une texture 1024² surtout vide (valeur
  plancher). 5,6 Mo de mémoire pour peu de texels : piste d'optimisation (AO plus petite).

## 2026-12-14 — A00 Socle et plan des assets 3D

**Résumé.** Règles (`CONVENTIONS.md` §1 à §12), plan des deux niveaux (`maison.json` version 1, lu par
`lib/maison.py` : aucune dimension de la maison dans les scripts), bibliothèque `scripts/lib/` (outils, maison,
materiaux, cuisson, pbr, palette, export, apercu, verification, optimiser.sh + optimiser.mjs), chaîne
`reconstruire.sh` (`--zero`). **Plateaux ouverts** (décision de Kévin, 2026-12-14) : aucun mur intérieur, les
pièces sont des zones (emprise, niveau, sol, caméra, points de passage, lumières) ; seuls murs : les murs
extérieurs, chaque tronçon à une seule zone. Maquette `scripts/a00_test.py` : toute la maison en volumes simples
(murs extérieurs percés de la porte d'entrée et de la fenêtre, dalles, trémie avec garde-corps ouest et sud de
1,0 m, volée droite de 15 marches, toit à deux pans), briques teintées blanc cassé, toit violet, intérieurs gris,
un sol coloré par zone ; pièce test
`export/piece_test.glb` (emprise du bureau) selon le contrat ; 6 aperçus `apercus/a00/`. Détail :
`docs/rapports/A00.md`.

**Commande** (deux exécutions, la première avec `--zero` → mêmes SHA-256 pour le GLB et les 6 PNG) :

```bash
bash assets-3d/reconstruire.sh --zero
```

**Triangles / poids** : structure de `piece_test` 36 (budget 3 000 ; 76 avec les cloisons), `piece_test`
complet 60 ; maquette complète 548 (744 avec les cloisons) · `export/piece_test.glb` 248 972 o (brut
4 152 928 o, budget 1,5 Mo) · mémoire graphique des textures 44,7 Mo (8 images 1024² en WebP, cible 64 Mo).

**Raccords** (plan et géométrie) : par niveau, sols et plafonds = 63,36 m² (60,852 avec la trémie), chevauchement
0, façades continues (7 tronçons par niveau), aucun mur en double.

**Couleurs mesurées** (moyenne linéaire, = mipmap du GPU) : mur #CCC0B1 → **#E3DED6** (corrélation des clartés
1,0000, contraste des joints 1,110 → 1,109, 0 % écrêté ; #E3DED6 relu après WebP) ; toit #DD7048 → **#6E4A9E**.

**Escalier** : 15 × 20 cm, giron 23,5 cm, 2h + g = 0,635 m ; volée de 3,29 m dans 3,75 m utiles, arrivée dans
l'axe (0,46 m devant le mur est) ; trémie X 1,70 → 4,34, échappée 2,047 m. Choix de Kévin : la première version
(16 × 18,75 cm) arrivait à 0,225 m du mur est, avec une sortie latérale.

**Écarts**
- `optimiser.mjs` (repris du projet frère) au lieu de `--compress meshopt` : la CLI ne sait pas exclure un
  maillage de la quantification ; `__anim_*` en float32, origine identique au brut (0,000 mm).
- Zones ajoutées au plan : `palier` et `reserve` (étage) ont leur entrée et leur GLB prévu. `porte_chambre`
  (ajoutée d'abord parce qu'une cloison fermait la chambre) a disparu avec les cloisons, comme les deux
  ouvertures intérieures du RDC.
- Garde-corps : proposition (côtés ouest et sud ; côté est laissé ouvert pour l'arrivée de la volée), à valider
  à l'œil.
- `c04_test.py` : métadonnées PNG coupées (rendu après l'export) ; GLB C04 et C09 inchangés (SHA-256 comparés).
- Structure à arêtes vives (chanfrein seulement sur le toit et les objets).

**Leçons**
1. `Mesh.materials.clear()` remet à 0 l'indice de matériau de chaque face : remplacer les emplacements un par un
   (`materials[i] = m`). Sinon un mur extérieur perd ses briques sans erreur.
2. Le plafond (surface à une face tournée vers le bas) n'est pas vu d'au-dessus, mais **projette une ombre** :
   dans une vue en coupe l'intérieur est dans le noir. Aperçus : `use_backface_culling_shadow` ; application :
   `shadowSide = FrontSide` (à trancher).
3. Une caméra de plan posée dans l'épaisseur des murs ne voit rien d'eux (faces arrière masquées) : faces arrière
   rendues en gris foncé pour figurer la coupe.
4. Les boîtes englobantes des textes Blender (FONT) ne sont à jour qu'après `view_layer.update()`.
5. Blender exporte 1.0 en `1` dans les extras : comparer les nombres, pas leur écriture JSON.
6. Une empreinte d'idempotence doit couvrir la géométrie (sommets, faces, matériaux), pas seulement les noms :
   la première version n'a pas vu le changement d'escalier.
7. Raccords entre GLB voisins : les contrôler par calcul (aire totale = attendu et chevauchement nul) sur le plan
   **et** sur la géométrie construite ; un aperçu ne montre pas un recouvrement de 1 mm.

## 2026-12-13 — C09 Cuisson et compression PBR (briques peintes, tuiles teintées violet)

**Résumé.** Décor C04 (sol 3 × 3 m, mur 2 × 2,5 m, toit à deux pans) refait en réaliste PBR. Mur
`mur_briques_peintes` (procédural) cuit en textures 1K répétables (couleur, normale OpenGL, rugosité) : briques
≈ 22,1 × 6,5 cm, joint ≈ 1 cm, 13 × 40 par répétition de 3 m. Toit `toit_tuiles_terre_cuite` réduit 2K → 1K et teinté
en OKLab : moyenne #DD7048 → #6E4A9E, détail conservé (corrélation des clartés 1,0000). AO cuite par objet sur un
second canal UV ; soleil, ombres et lampes en temps réel. Densité 341,3 px/m partout. Export WebP + meshopt ; KTX2
non produit (`ktx` de KTX-Software ≥ 4.4.0 absent, rien installé). Page de test `labs/c09` (R3F, AgX, ombres temps
réel), 12 captures + planche. Détail : `docs/rapports/C09.md`.

**Commande** (deux exécutions → mêmes SHA-256) :

```bash
bash assets-3d/c09.sh --zero
```

**Triangles / poids** : 156 (sol 44, mur 44, toit 68) · brut 6 656 876 o → `export/c09_webp.glb` 345 344 o (textures
332 478 o, 7 images 1K) · mémoire graphique des textures 39,1 Mo en WebP (≈ 8,4 Mo estimés en KTX2).

**Écarts**
- 7 images au lieu de 9 : l'exporteur glTF regroupe AO (R, uv 1) et rugosité (G, uv 0) en une image ORM par matériau.
- `c04.sh` rejoué : GLB identiques ; ses deux PNG suivis changent seulement par les métadonnées Date/RenderTime
  (octets d'origine remis).
- Page : vue « coin mur-toit » élargie (1,5 → 2,4 m) ; ciel de nuit #3A4785 → #4A3F85 (toit trop bleu).
- Licences des 9 matériaux C08 : Royalty Free (confirmé par Kévin) ; mur C04 marqué retiré, toit C04 remplacé.

**Leçons**
1. Couper les métadonnées PNG de Blender (`use_stamp*`), sinon aucun SHA-256 d'aperçu n'est reproductible.
2. Un procédural se rend répétable en échantillonnant ses bruits sur un tore 4D et en choisissant un nombre entier
   de motifs par répétition.
3. Brancher le relief (bump) seulement pour la cuisson de la normale : trois fois plus rapide.
4. Dans three, `aoMap` n'agit que sur la lumière indirecte : l'AO cuite se voit peu sous un soleil fort.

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
