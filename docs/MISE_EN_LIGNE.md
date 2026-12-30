# Mettre le site en ligne

Vercel et la documentation peuvent changer : pages relues le 2026-12-23, liens en bas.

## 1. Avant l'import : la branche

Vercel met en ligne la branche `main` par défaut. Or `main` ne contient **pas** l'application : elle s'arrête à C08, tout
est sur `local`. Deux solutions :

- **Conseillé : amener `main` au niveau de `local`.** `main` est un ancêtre de `local`, il n'y a donc aucun conflit
  possible. À faire par Kévin, après le dernier commit :

  ```bash
  git push origin local:main
  ```

  Ensuite, `local` sert à travailler (Vercel en fait un aperçu à chaque envoi) et `main` est le site public.

- **Sinon : déployer `local`.** Après l'import (le premier déploiement, fait depuis `main`, échoue) : Settings →
  Environments → Production → Branch Tracking → `local` → Save, puis envoyer un commit sur `local`.

## 2. Importer

1. Sur vercel.com : **Add New… → Project**, puis importer `Gasyh3/room-kevin`.
2. Régler :

| Réglage          | Valeur                                                               |
| ---------------- | -------------------------------------------------------------------- |
| Framework Preset | Next.js (détecté)                                                    |
| Root Directory   | `./` (la racine, surtout pas `labs/` ni `assets-3d/`)                |
| Build Command    | laisser vide : `npm run build` copie les modèles, puis construit     |
| Output Directory | laisser vide                                                         |
| Install Command  | activer « Override » : `npm ci` (Vercel lance `npm install` d'office) |
| Node.js Version  | rien à faire : `package.json` impose 22.x, même si Vercel affiche 26.x |

3. **Variables d'environnement : aucune à créer.** Le site n'a ni clé, ni jeton, ni base de données.
4. **Deploy**.

## 3. Juste après le premier déploiement

1. **Settings → Environment Variables** : la case « Enable access to System Environment Variables » doit être cochée. Le
   build y lit le nom de domaine pour l'image de partage. Si tu viens de la cocher, redéployer.
2. **Adresse** : Settings → Domains. Après un changement de domaine, redéployer : l'adresse de l'image de partage est écrite
   pendant le build.
3. **Aperçus** (branches autres que celle de production) : ils peuvent demander une connexion à Vercel. Pour les essais sur
   téléphone, prendre l'adresse de production, ou regarder Settings → Deployment Protection.
4. **Barre d'outils de Vercel**, sur les aperçus : la CSP du site peut la bloquer et l'écrire dans la console. Ce n'est pas
   une panne du site. Elle n'est pas activée d'office en production.

## 4. Contrôler le site en ligne

Remplacer l'adresse par la vraie :

```bash
curl -sI https://ADRESSE/ | grep -iE "^HTTP|content-security-policy|cache-control"
```

Attendu : `200`, la CSP qui commence par `default-src 'self'` et sans `'unsafe-eval'`.

```bash
curl -s https://ADRESSE/ | grep -oE 'property="og:image" content="[^"]*"'
```

Attendu : une adresse en `https://` sur le domaine public, jamais `localhost`.

Puis envoyer le lien dans une messagerie : titre, description et image du salon doivent apparaître. Les messageries gardent
longtemps un aperçu en mémoire ; pour forcer un nouvel essai, ajouter `?v=2` à l'adresse.

## 5. Mettre à jour, revenir en arrière

- **Mettre à jour** : chaque envoi sur la branche de production remplace le site. Un modèle modifié change de nom, donc
  personne ne garde l'ancien.
- **Revenir en arrière** : onglet Deployments, choisir un ancien déploiement, menu « … », Instant Rollback.

## 6. Essais sur un vrai téléphone

Un iPhone (Safari) et un Android (Chrome) si possible. Noter l'appareil et ce qui ne va pas.

**Affichage**

- [ ] En 4G, sans Wi-Fi : le salon apparaît, en combien de secondes ?
- [ ] Debout : le salon est entier, au-dessus de la barre, et rien n'est caché par l'encoche ou les barres du navigateur.
- [ ] Couché : pareil. Tourner le téléphone pendant une marche.
- [ ] Faire apparaître et disparaître la barre d'adresse : la barre du site reste visible.

**Visite**

- [ ] Toucher chaque zone : la vue change, le panneau s'ouvre, le personnage arrive, entier.
- [ ] Manga : il prend un tome, va au fauteuil, s'assoit et lit.
- [ ] Toucher plusieurs zones très vite : la dernière gagne.
- [ ] Panneau : la liste défile au doigt, la page derrière ne bouge pas.
- [ ] « Animations » : tout s'arrête, puis repart. « Ambiance » : jour, crépuscule, nuit.

**Fluidité et mémoire**

- [ ] Mouvement fluide pendant une marche. Le téléphone chauffe-t-il après 5 minutes ?
- [ ] Changer d'application 1 minute, puis revenir : le salon est là. Refaire après avoir ouvert plusieurs applications lourdes.
- [ ] Verrouiller, attendre 5 minutes, déverrouiller : le salon revient, ou la version texte avec « L'affichage 3D s'est arrêté ».
      Un écran vide est une panne à signaler.

**Accessibilité et repli**

- [ ] « Réduire les animations » activé dans les réglages : aucun mouvement de caméra, personnage posé.
- [ ] VoiceOver ou TalkBack : les boutons sont nommés, l'arrivée du personnage est annoncée.
- [ ] Texte agrandi au maximum : les boutons restent utilisables.
- [ ] « Bureau », puis « Salon », plusieurs fois : fondu sans éclair blanc. En combien de secondes la première fois, puis au retour ?
- [ ] « Version texte », puis « Voir les pièces en 3D ».
- [ ] « Mentions », puis « Revenir au salon ». Si tu actives un outil de mesure de Vercel (Analytics, Speed Insights), la partie
      « Données » de cette page devient fausse : la corriger d'abord.

**Partage**

- [ ] Lien envoyé par messagerie : image, titre et description.
- [ ] « Sur l'écran d'accueil » : l'icône violette avec un K.

## Sources

Documentation de Vercel : [versions de Node](https://vercel.com/docs/functions/runtimes/node-js/node-js-versions),
[branches](https://vercel.com/docs/git),
[variables système](https://vercel.com/docs/environment-variables/system-environment-variables),
[installation](https://vercel.com/docs/package-managers), [cache](https://vercel.com/docs/edge-cache),
[protection](https://vercel.com/docs/deployment-protection), [barre d'outils](https://vercel.com/docs/vercel-toolbar).
