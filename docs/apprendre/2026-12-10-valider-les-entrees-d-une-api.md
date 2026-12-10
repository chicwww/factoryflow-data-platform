# Fiche : valider les entrées d'une API (400, 404 ou 500 ?)

## Le concept en une phrase

Une API doit **refuser tôt et proprement** ce que le client envoie de faux
(code **400**), dire clairement quand une chose n'existe pas (**404**), et
réserver le code **500** aux vraies pannes du serveur.

## Le problème de départ

Dans le portfolio de visualisation, la route `/api/preuve/:id` vérifiait
l'identifiant ainsi :

```js
if (isNaN(Number(id))) { return res.status(400)... }
```

Le piège : pour JavaScript, `"1.5"`, `"1e3"` (= 1000) et `"99999999999"`
sont des nombres. Le contrôle les laissait passer, PostgreSQL les refusait
(`1.5` n'est pas un entier ; `99999999999` dépasse la limite du type
`integer`, 2 147 483 647), et l'API répondait **500 : erreur du serveur**,
alors que c'était l'adresse qui était fausse.

## Ce que fait chaque partie du code

**La fonction `identifiantValide(id)` (`serveur/server.js`)**

```js
const ID_MAX = 2147483647;
function identifiantValide(id) {
  return /^[0-9]{1,10}$/.test(id) && Number(id) >= 1 && Number(id) <= ID_MAX;
}
```

1. `/^[0-9]{1,10}$/` : une expression régulière. `^` et `$` = du début à la
   fin de la chaîne ; `[0-9]{1,10}` = uniquement des chiffres, de 1 à 10.
   Elle refuse donc `1.5` (le point), `1e3` (le `e`), `-1` (le signe) et
   les espaces.
2. `Number(id) >= 1` : un `serial` de PostgreSQL commence à 1, donc `0`
   ne peut pas exister.
3. `Number(id) <= ID_MAX` : 10 chiffres vont jusqu'à 9 999 999 999, il faut
   donc aussi vérifier la limite du type.

**Les deux routes** appellent `identifiantValide` au lieu de
`isNaN(Number(id))`. Si la fonction répond `false`, on renvoie 400 **sans
interroger la base**.

**La route `/api/competence/:id/preuves`** cherche d'abord si la
compétence existe (`SELECT 1 FROM competence WHERE id_competence = $1`).
Si non : 404. Avant, `C9` donnait une liste vide (200), et on ne pouvait pas
distinguer « compétence inconnue » de « compétence sans preuve ».

**Les tests (`serveur/tests/api.test.js`)** parcourent une liste
d'identifiants piégés (`"1.5"`, `"1e3"`, `"99999999999"`, `"0"`, `"-1"`,
`" "`) et exigent 400 pour chacun. On a vérifié qu'ils **échouaient** avec
l'ancien code : un test qui ne peut pas échouer ne prouve rien.

## Pourquoi c'est dans un portfolio de data engineer

Un data engineer conçoit des **frontières** : l'entrée d'un pipeline,
l'entrée d'une API, l'entrée d'un entrepôt. À chaque frontière, la même
règle : on valide ce qui entre, on écarte ce qui est faux avec un message
clair, et on ne laisse pas l'erreur exploser plus loin. Dans FactoryFlow,
c'est la quarantaine des lots mal formés ; ici, c'est le code 400. Et les
codes HTTP servent à la **supervision** : si les fautes de frappe des
visiteurs comptent comme des 500, l'alerte « le serveur va mal » ne veut
plus rien dire.

## Question d'entretien type

**« Quelle différence entre 400, 404 et 500 ? Donnez un exemple. »**

Réponse type : 400 veut dire que la requête est mal formée, c'est une erreur
du client, par exemple un identifiant `1.5` là où on attend un entier. 404
veut dire que la requête est correcte mais que la ressource n'existe pas,
par exemple la preuve numéro 2147483647. 500 veut dire que le serveur a
rencontré un problème imprévu, par exemple la base de données qui ne répond
plus. Dans mon portfolio, j'ai trouvé un cas où une faute du client
produisait un 500 : la validation `isNaN(Number(id))` laissait passer
`1.5`. Je l'ai remplacée par une expression régulière et une borne, puis
j'ai écrit des tests qui échouaient avant la correction.

**Question piège possible : « Pourquoi valider dans le serveur si la base
refuse déjà la valeur ? »** Parce que l'erreur de la base arrive trop tard
et sous une mauvaise forme (500, message technique). Valider à l'entrée
donne un message clair, évite un aller-retour inutile vers la base, et
garde les 500 pour les vraies pannes. La base reste une seconde protection.

## Pour aller plus loin

- RFC 9110, sections 15.5.1 (400), 15.5.5 (404), 15.6.1 (500) :
  <https://www.rfc-editor.org/rfc/rfc9110.html>
- PostgreSQL, types numériques (`integer`, `serial`) :
  <https://www.postgresql.org/docs/18/datatype-numeric.html>
