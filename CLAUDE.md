
## Git : règle absolue
- Tu ne commites JAMAIS et tu ne pousses JAMAIS, même si Kévin te le demande
  ou clique « Valider, commiter ». Dans ce cas, réponds que tu ne commites pas.
- Git en lecture seule : status, diff, log. Pas de git add (y compris -n), rm, mv,
  checkout, restore, reset, stash, commit ni push.
- En fin d'étape : propose le titre du commit et dis à Kévin quand le faire
  (après quelle vérification, avant quelle étape). C'est Kévin qui commite et pousse.

## Application
- Commandes : `npm run dev` (port 3010), `build`, `start`, `lint`, `typecheck`, `format:check`, `test` (Vitest puis Playwright), `captures`, `modeles`.
- Tout en français : textes, commentaires, rapports. Versions exactes dans `package.json`, npm, Node 22.
- `assets-3d/` et `labs/` sont en lecture seule pour l'application ; `public/modeles/` et `src/genere/` sont produits par `npm run modeles`.
- Noms, durées, instants, vitesses et points viennent des extras des GLB (`assets-3d/CONVENTIONS.md` §5, §12, §13), jamais d'une constante recopiée.
- Ne transforme jamais un nœud d'un GLB : le personnage se place par son groupe parent.
- Aucune ressource d'un autre domaine, aucun Draco ; toute exception à la CSP (`next.config.ts`) se justifie dans le rapport.
