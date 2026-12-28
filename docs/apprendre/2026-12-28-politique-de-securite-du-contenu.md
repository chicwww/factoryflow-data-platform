# Fiche : la politique de sécurité du contenu (CSP)

Jour 39, 2026-12-28. Dépôt : Data-Science-Project- (site du portfolio,
Node.js et Express).

## Le concept en deux phrases

Une politique de sécurité du contenu est un en-tête HTTP que le serveur
envoie avec chaque page : il donne au navigateur la liste des endroits d'où
il a le droit de charger des scripts, des styles, des images ou des polices.
Tout ce qui n'est pas dans la liste est refusé, même si un attaquant a réussi
à glisser du code dans la page.

## Pourquoi c'est utile ici

Le site affiche des textes venus de la base (titres, descriptions de
preuves). Ils sont déjà échappés par la fonction `esc()` de `commun.js`. La
CSP est une **deuxième barrière** : si un jour un texte n'est pas échappé et
contient `<script>…</script>`, le navigateur ne l'exécutera pas. On appelle
cela la défense en profondeur : on ne compte pas sur une seule protection.

## Ce que fait chaque partie du code

```js
const POLITIQUE_CONTENU = [
  "default-src 'self'",
  "script-src 'self' https://cdn.jsdelivr.net/npm/chart.js@4.5.1/",
  ...
].join("; ");
```

- `'self'` veut dire « le même site que la page » (ici `localhost:3000`).
- `default-src` est la règle de repli : un type de ressource qui n'a pas sa
  propre ligne suit celle-ci.
- `script-src` autorise nos fichiers `.js` et **seulement** le dossier de
  Chart.js 4.5.1 sur jsDelivr. Autoriser tout `cdn.jsdelivr.net` serait
  dangereux : ce site sert n'importe quel paquet npm, y compris celui d'un
  attaquant.
- `frame-ancestors 'none'` interdit à un autre site d'afficher le nôtre dans
  un cadre invisible (attaque par « clickjacking »).

```js
app.use((req, res, next) => {
  res.set(EN_TETES_SECURITE);
  next();
});
```

Un middleware Express : une fonction appelée pour chaque requête avant les
routes. `res.set` ajoute les en-têtes, `next()` passe à la suite. Comme il
est déclaré tout en haut, même les erreurs 404 et 400 ont les en-têtes.

## Pourquoi il a fallu retirer les `style="…"`

Sans le mot-clé `'unsafe-inline'`, le navigateur bloque aussi les attributs
`style` écrits dans le HTML. Mettre `'unsafe-inline'` aurait été plus rapide,
mais aurait rouvert la porte aux styles injectés. Les six attributs sont donc
devenus des classes CSS, et on a vérifié avec Chromium que le rendu calculé
était exactement le même, sur ordinateur et sur téléphone.

## Comment on sait que ça marche

- Les tests vérifient les en-têtes sur toutes sortes de réponses, l'absence
  de mot-clé dangereux, et que chaque page n'utilise que des sources
  autorisées. Ils ont été vus en échec sur l'ancien code et sur trois
  erreurs provoquées.
- Dans un vrai navigateur, les graphiques s'affichent, et un script ajouté à
  la page est refusé (Chromium écrit dans la console « Executing inline
  script violates the following Content Security Policy directive »).

## Pourquoi c'est dans un portfolio de data engineer

Un data engineer expose souvent des données : API, tableau de bord, petite
application interne. Savoir qu'un service web doit envoyer des en-têtes de
sécurité, et le prouver par un test, montre qu'on pense à la mise en
production et pas seulement au code qui fonctionne.

## Question d'entretien et réponse type

**« Vous échappez déjà les données affichées. À quoi sert une CSP en
plus ? »**

Réponse type : l'échappement protège là où je l'ai écrit ; il suffit d'un
oubli dans une nouvelle page pour ouvrir une faille XSS. La CSP agit au
niveau du navigateur, pour toute la page : un script qui ne vient pas d'une
source autorisée n'est pas exécuté. C'est de la défense en profondeur. Dans
mon portfolio, j'ai limité les scripts à mon serveur et au dossier exact de
Chart.js 4.5.1, retiré tous les styles en ligne pour ne pas avoir besoin de
`'unsafe-inline'`, et des tests échouent si une page ajoute un script en
ligne ou une source non prévue.

**Question piège : « Pourquoi ne pas autoriser `https:` ? »** Parce que
n'importe quel site HTTPS, y compris celui d'un attaquant, deviendrait une
source de scripts acceptée : la politique ne protégerait plus rien.
