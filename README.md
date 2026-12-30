# room-kevin

Kevin's Room : un site qui montre Kévin dans des pièces 3D en coupe, vues en isométrique, avec un personnage animé :
ses hobbys au salon (jeux vidéo, manga, musique), ses projets, diplômes et compétences au bureau. Next.js, React Three Fiber, modèles faits dans Blender.

## Installer

Il faut Node 22 (`nvm use`) et npm.

```bash
npm ci
```

## Lancer

```bash
npm run dev
```

Puis ouvrir http://localhost:3010. Pour la version construite : `npm run build`, puis `npm run start` (même port).

## Naviguer

| Action                              | Effet                                  |
| ----------------------------------- | -------------------------------------- |
| « Salon », « Bureau »               | change de pièce                        |
| `‹` et `›`, flèches gauche / droite | zone précédente ou suivante            |
| clic ou appui sur une zone          | va à la zone et ouvre son panneau      |
| « Découvrir »                       | ouvre le panneau de la zone affichée   |
| « Fermer »                          | ferme le panneau, garde la vue         |
| Échap                               | ferme le panneau, sinon vue d'ensemble |
| « Vue d'ensemble »                  | retour à toute la pièce                |
| « Ambiance »                        | Auto, Jour, Crépuscule ou Nuit         |
| « Animations »                      | met la télé et le personnage en pause  |
| « Version texte », `/?texte`        | toutes les zones, sans 3D ni image     |
| « Mentions », `/mentions`           | droits, retrait, hébergeur, données    |
| `/?piece=bureau`                    | ouvre directement le bureau            |
| `/?vue=<cible>`                     | ouvre directement une vue de la pièce  |
| `/?clip=<nom>`                      | joue une animation (page d'essai)      |
| `/?clip=marche&vitesse=<0.5 à 2>`   | règle la marche (avec un point, 1.5)   |

- **Pièces** : `salon` (par défaut) et `bureau`, dans `src/lib/scenes.ts`. `?piece=` et `?vue=` se combinent :
  `/?piece=bureau&vue=projets`. Une valeur inconnue ouvre le salon ; `?clip=` aussi, car la page d'essai est au salon. Le
  bureau ne se télécharge qu'à la demande. Une seule pièce reste en mémoire : `liberer` dans `src/lib/modeles.ts`. Le passage est un
  fondu de 0,25 s dans chaque sens (`duration-250` dans `src/components/Scene.tsx`).
- **Vues** : `ensemble`, puis `jeux_video`, `manga`, `musique` au salon et `projets`, `diplomes`, `competences` au bureau. Elles
  viennent des zones de clic du modèle ; leurs noms sont dans `src/lib/vues.ts`. Une zone sans nom arrête le chargement. La guitare est un
  simple décor : sa zone reste dans le modèle, mais l'application l'ignore (`DECORS` dans `src/lib/vues.ts`).
- **Ambiances** : en Auto, l'heure du visiteur décide. Jour de 07:00 à 18:00, crépuscule de 18:00 à 20:30, nuit de 20:30 à
  07:00. Un choix manuel tient jusqu'au rechargement. Heures, couleurs, lumières, rideaux et survol : tout se règle dans
  `src/lib/ambiance.ts`. La place de la lampe d'appoint, seule, dépend de la pièce : `PLACE_APPOINT`.
- **Survol** : la zone sous la souris s'éclaire. Ce qui brille déjà (écrans, tour) garde sa lumière. Réglages : `survol` de chaque ambiance, dans `src/lib/ambiance.ts`.
- **Images dans le salon** : les trois pochettes et les jeux de la télé (5 s chacun) viennent aussi de `hobbys.ts`, dans
  l'ordre de la liste. Réglages : `DUREE_JEU` dans `src/lib/imagerie.ts`.
- **Panneau** : à droite à partir de 768 px de large ou sur un téléphone couché, sinon en bas. Son contenu vient de `src/lib/hobbys.ts` pour le salon ;
  le bureau affiche « Contenu à venir. ».
- **Version texte** : les pièces l'une après l'autre. Elle reprend `src/lib/hobbys.ts`, dans l'ordre des zones de `src/lib/vues.ts`. Elle s'affiche aussi sans
  JavaScript, sans WebGL 2, ou si la 3D échoue. Mise en page : `src/components/VersionTexte.tsx`.
- **Petits écrans** : debout, ou couché sous 500 px de haut, la vue d'ensemble se serre sur la pièce, et la vue Manga montre aussi
  le départ du personnage. La vue Musique
  et celles du bureau montrent aussi le personnage arrivé, à côté (`ZONES_A_COTE` dans `src/components/Scene.tsx`). Réglages : `MARGE_SERREE` et `HAUTEUR_COUCHE` dans `src/lib/cadrage.ts`.
- **Ombres** : 3072 sur ordinateur et tablette, 2048 sur téléphone (`OMBRES` dans `src/lib/ambiance.ts`).
- **Pause** : « Animations » arrête les jeux de la télé, l'attente et la lecture du personnage. S'il est en route vers une zone,
  il y va, puis se fige. Les changements de vue et d'ambiance restent animés.
- **Mouvement réduit** (réglage du système) : tout se pose sans mouvement, le personnage et la télé ne bougent plus, et le bouton
  « Animations » disparaît.
- **Lecteurs d'écran** : une phrase annonce l'arrivée du personnage. Elles sont dans `src/components/Annonce.tsx`.
- **Clips** : `attente`, `marche`, `marche_manga`, `prendre_manga`, `asseoir`, `lire`, `se_lever`.
- **Personnage** : il va à chaque zone choisie, par un clic, la barre, les flèches ou `?vue=`. Zone manga : il prend un tome à la
  bibliothèque et va le lire au fauteuil. Les autres zones : il s'arrête à côté et attend, tourné comme
  le disent les extras du point. Dans chaque pièce, il part du point d'apparition. Le dernier choix gagne ; la vue
  d'ensemble ne l'interrompt pas. Où il s'arrête pour chaque zone : `POINT_PAR_ZONE` dans `src/lib/visite.ts`. Avec `?clip=`, il
  reste sur son animation.
- **Caméra dans la vue Manga** : elle montre la bibliothèque, puis suit le personnage dès qu'il part lire. Souplesse du suivi :
  `RAIDEUR` dans `src/lib/trajet.ts`.
- **Marche** : 1,3 fois la vitesse du modèle par défaut, réglée par `FACTEUR_MARCHE` dans `src/lib/clips.ts`.

## Changer le contenu des panneaux

Tout est dans `src/lib/hobbys.ts` : une liste de titres par zone, dans l'ordre d'affichage.

- **Changer un titre** : modifier `titre` ou `detail`. Recopier le changement dans `tests/outils/textes.ts`, qui
  vérifie les textes exacts.
- **Ajouter un mot de Kévin** : ajouter une ligne `mot: "…",` au titre, sans guillemets français : ils s'affichent tout
  seuls.
- **Refaire les cartes** : `npm run cartes` dessine les images de `public/images/hobbys/` avec Chromium (celui des tests) et
  la police Ubuntu Sans du système (paquet `fonts-ubuntu`). Pour un titre changé ou ajouté, adapter `CARTES` dans
  `scripts/cartes.mjs` : le script s'arrête si les textes ne correspondent plus. Pour voir une planche sans rien changer :
  `npm run cartes -- --vers <dossier>`. Compositions originales seulement : jamais de logo, de personnage ni de jaquette.
- **Lien vers la page officielle** : ligne `lien`, seulement après avoir ouvert la page. Recopier dans `tests/outils/textes.ts`.
- **Retirer une carte** : supprimer son fichier dans `public/images/hobbys/`, sa ligne `image` et sa composition. La fiche
  reste correcte. Dans le salon, la pochette redevient grise et la télé saute le jeu. Les tests, eux, nomment les images : adapter
  `tests/outils/faces.ts`.

La mise en page des fiches est dans `src/lib/contenus.tsx`. Le texte des droits est dans `src/app/mentions/page.tsx`.

## Tester

| Commande               | Effet                                                     |
| ---------------------- | --------------------------------------------------------- |
| `npm test`             | Vitest, puis Playwright sur le site construit (port 3011) |
| `npm run typecheck`    | TypeScript strict                                         |
| `npm run lint`         | ESLint                                                    |
| `npm run format:check` | Prettier (`npm run format` pour corriger)                 |
| `npm run captures`     | images dans `docs/captures/p10/` (non versionné)          |

Les tests ouvrent le site à midi, sauf demande contraire : troisième argument de `ouvrir()`, dans `tests/outils/page.ts`.

**Budgets** : 535 000 o de JavaScript gzip pour toute la page, 64 Mo de textures dans chaque pièce (carte d'ombres non comptée).

Playwright a besoin de Chromium : `npx playwright install chromium`, une seule fois.

## Modèles

Les sources Blender et les GLB sont dans `assets-3d/` (contrat : `assets-3d/CONVENTIONS.md`). `npm run modeles` copie
`salon.glb`, `bureau.glb` et `personnage.glb` vers `public/modeles/`, avec leur empreinte dans le nom ; il est lancé tout seul avant
`dev`, `build`, `typecheck` et `test`. Les rapports d'étape sont dans `docs/rapports/`.

## Mettre en ligne

Marche à suivre pour Vercel et essais sur téléphone : `docs/MISE_EN_LIGNE.md`.

L'image de partage est `src/app/opengraph-image.jpg`. Pour la refaire : `npm run captures -- -g "image de partage"`, puis
copier `docs/captures/p10/partage_1200x630.jpg` à sa place.
