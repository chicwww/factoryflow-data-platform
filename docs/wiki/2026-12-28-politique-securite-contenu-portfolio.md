# Politique de sécurité du contenu pour le portfolio de visualisation

Jour 39 de la feuille de route (fait le 2026-12-28). Journée consacrée au
second dépôt du portfolio,
[chicwww/Data-Science-Project-](https://github.com/chicwww/Data-Science-Project-)
(site Node.js, Express et PostgreSQL du module « Programmation Web pour la
visualisation », BUT SD parcours VCOD). Comme aux jours 14, 21 et 35, ce dépôt
de cours n'a pas de dossier de documentation : la page et la fiche restent ici.

Pourquoi ce dépôt aujourd'hui : le travail prévu (couche or du lakehouse) se
fait désormais uniquement dans le dépôt dédié
`chicwww/lakehouse-spark-medallion`, qui n'était pas rattaché à la tâche
planifiée ce jour-là. La journée Data-Science-Project- prévue au jour 42 a
donc été avancée, et la couche or reportée.

## Ce qui a été construit

Le jour 35 avait laissé une limite : aucun en-tête de sécurité en dehors du
retrait de `X-Powered-By`. Le serveur ajoute maintenant à **toutes** les
réponses (pages, images, API, erreurs 404 et 400) :

| En-tête | Valeur | Effet |
|---|---|---|
| `Content-Security-Policy` | voir ci-dessous | le navigateur ne charge que ce qui est listé |
| `X-Content-Type-Options` | `nosniff` | le navigateur ne devine pas le type d'un fichier |
| `X-Frame-Options` | `DENY` | le site ne peut pas être mis dans un cadre (anciens navigateurs) |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | un site externe ne reçoit que l'origine, pas l'adresse complète |

La politique de sécurité du contenu :

```
default-src 'self';
script-src 'self' https://cdn.jsdelivr.net/npm/chart.js@4.5.1/;
style-src 'self' https://fonts.googleapis.com;
font-src https://fonts.gstatic.com;
img-src 'self'; connect-src 'self'; object-src 'none';
base-uri 'self'; form-action 'self'; frame-ancestors 'none'
```

Elle a été écrite à partir de ce que les pages chargent réellement : Chart.js
4.5.1 depuis jsDelivr (sur trois pages), la police Google Fonts, les images de
`client/preuves/` et les appels `fetch()` vers `/api`. La source de Chart.js
est limitée au dossier de la version 4.5.1, pas à tout jsDelivr, qui sert
n'importe quel paquet npm.

Le code tient dans un tableau de directives et un petit middleware Express
placé avant toutes les routes (`serveur/server.js`). Pas de dépendance
ajoutée : Helmet, recommandé par Express, aurait fait le même travail, mais
sa politique par défaut n'a pas été vérifiée dans la session (voir les
limites) et un tableau de dix lignes se lit et s'explique plus facilement.

### Prérequis : plus aucun style en ligne

Sans `'unsafe-inline'`, MDN indique que les attributs `style="…"` du HTML
sont bloqués. Les pages en avaient six (hauteur de deux graphiques, taille
d'une phrase d'accroche sur deux pages, marge et alignement sur la page
Projets). Ils sont devenus des classes de `client/style.css`. Les deux
hauteurs de graphique utilisent deux classes (`.graphique.graphique-technos`)
pour garder la priorité sur la règle `.graphique` pour téléphone, comme le
faisait l'attribut.

Vérification : les valeurs calculées par Chromium (hauteur, taille du texte,
marge, alignement) des six éléments ont été relevées avant et après, à
1280 px et à 400 px de large : **identiques**.

Chart.js modifie la taille du canevas par `element.style`, ce que MDN
autorise : « styles properties that are set directly on the element's
`style` property will not be blocked ».

## Comment c'est vérifié

Trois tests ajoutés à `serveur/tests/api.test.js` (23 au total) :

1. les quatre en-têtes sur une page, la feuille de style, une image de
   `/preuves/`, une route de l'API, une route inconnue (404) et une adresse
   mal encodée (400) ;
2. ni `'unsafe-inline'`, ni `'unsafe-eval'`, ni `*`, ni `https:`, ni `data:`
   dans `default-src`, `script-src` et `style-src` ;
3. pour les cinq pages : aucun `<script>` sans `src`, aucun `style=`, aucune
   balise `<style>`, aucun `onclick=` (ou autre `on…=`), et chaque script ou
   feuille externe autorisé par la politique renvoyée par le serveur.

Chaque test a été vu en échec : les trois sur l'ancien `server.js`
(20 réussis, 3 en échec), le test 3 avec un attribut `style` remis dans
`projets.html` et avec Chart.js 4.5.2 dans `parcours.html`, le test 2 avec
`'unsafe-inline'` ajouté. Tout passe ensuite : 23 sur 23 en local avec
PostgreSQL 16.16.

Essai dans Chromium (Playwright), le CDN étant injoignable depuis la session :
le fichier `chart.umd.min.js` de **chart.js 4.5.1 installé depuis npm** était
servi à l'adresse jsDelivr. Résultat : les cinq graphiques des cinq pages
sont dessinés (1 sur Parcours, 1 sur Projets, 3 sur Compétences), aucune
violation de la politique sauf les deux injections simulées : un
`<img onerror=…>` et un `<script>` ajoutés à la page n'ont pas été exécutés.

## Sources

- MDN, en-tête `Content-Security-Policy` (directives, repli sur
  `default-src` pour les directives de chargement, `frame-ancestors`) :
  <https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy>
- MDN, directive `style-src` (attributs `style` bloqués, `element.style`
  autorisé) :
  <https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/style-src>
- Express, bonnes pratiques de sécurité en production (recommande Helmet) :
  <https://expressjs.com/en/advanced/best-practice-security.html> — page non
  lue dans la session (redirection refusée), contenu **à confirmer**.

## Limites

- Vérifié dans Chromium seulement ; Firefox et Safari **à confirmer**.
- Le vrai fichier servi par jsDelivr n'a pas été chargé (CDN inaccessible
  depuis la session) ; c'est le même numéro de version, pris sur npm.
- Le chargement réel de Google Fonts sous la politique n'a pas pu être
  essayé (site inaccessible) ; la règle `font-src https://fonts.gstatic.com`
  correspond à l'adresse habituelle des fichiers de police, **à confirmer**
  dans un navigateur connecté (la console doit rester sans erreur).
- Pas de `Strict-Transport-Security` : le site tourne en HTTP sur
  `localhost` et dans les Codespaces ; à ajouter seulement s'il est un jour
  hébergé en HTTPS.
- Le fait que `base-uri`, `form-action` et `frame-ancestors` ne se replient
  pas sur `default-src` est déduit de la page MDN (elles ne sont pas des
  directives de chargement) ; elles sont écrites explicitement, donc le
  résultat ne dépend pas de ce point.
- Pas de rapport des violations (`report-to`) : une erreur ne se voit que
  dans la console du navigateur.
