# room-kevin

Kevin's Room : un site qui montre les hobbys de Kévin (guitare, basket, manga, jeux vidéo) dans des pièces 3D en
coupe, vues en isométrique, avec un personnage animé. Next.js, React Three Fiber, modèles faits dans Blender.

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

Page d'essai des animations : `/?clip=<nom>` avec `attente`, `marche`, `marche_manga`, `prendre_manga`, `asseoir`,
`lire` ou `se_lever`, et `&vitesse=<0,5 à 2>` pour les marches (avec un point : `&vitesse=1.5`).

## Tester

| Commande               | Effet                                                     |
| ---------------------- | --------------------------------------------------------- |
| `npm test`             | Vitest, puis Playwright sur le site construit (port 3011) |
| `npm run typecheck`    | TypeScript strict                                         |
| `npm run lint`         | ESLint                                                    |
| `npm run format:check` | Prettier (`npm run format` pour corriger)                 |
| `npm run captures`     | images dans `docs/captures/p01/` (non versionné)          |

Playwright a besoin de Chromium : `npx playwright install chromium`, une seule fois.

## Modèles

Les sources Blender et les GLB sont dans `assets-3d/` (contrat : `assets-3d/CONVENTIONS.md`). `npm run modeles` copie
`salon.glb` et `personnage.glb` vers `public/modeles/`, avec leur empreinte dans le nom ; il est lancé tout seul avant
`dev`, `build`, `typecheck` et `test`. Les rapports d'étape sont dans `docs/rapports/`.
