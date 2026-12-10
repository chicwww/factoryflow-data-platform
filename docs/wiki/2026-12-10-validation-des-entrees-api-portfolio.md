# Validation des entrées de l'API du portfolio de visualisation

Jour 21 de la feuille de route (fait le 2026-12-10). Journée consacrée au
second dépôt du portfolio,
[chicwww/Data-Science-Project-](https://github.com/chicwww/Data-Science-Project-)
(site Node.js, Express et PostgreSQL du module « Programmation Web pour la
visualisation », BUT SD parcours VCOD). Comme au jour 14, ce dépôt de cours
n'a pas de dossier de documentation : la page et la fiche restent ici.

## Ce qui a été construit (dans Data-Science-Project-)

- **Correction d'un vrai bogue : des erreurs 500 pour des erreurs du client.**
  Les routes `/api/preuve/:id` et `/api/projet/:id` validaient l'identifiant
  avec `isNaN(Number(id))`. Or `Number("1.5")`, `Number("1e3")` et
  `Number("99999999999")` sont des nombres : la requête partait vers
  PostgreSQL, qui la refusait (`1.5` n'est pas un entier, `99999999999`
  dépasse le type `integer`), et l'API répondait **500**. Reproduit dans la
  session avant correction :

  | Requête | Avant | Après |
  |---|---|---|
  | `/api/preuve/1.5` | 500 | 400 |
  | `/api/preuve/1e3` | 500 | 400 |
  | `/api/preuve/99999999999` | 500 | 400 |
  | `/api/preuve/%20` (espace) | 500 | 400 |
  | `/api/preuve/-1` | 404 | 400 |
  | `/api/projet/1.5` | 500 | 400 |
  | `/api/projet/99999999999` | 500 | 400 |

  Une fonction `identifiantValide(id)` exige désormais 1 à 10 chiffres et une
  valeur entre 1 et 2 147 483 647, la plage du type `serial` de PostgreSQL.
- **Cohérence des codes 404.** `/api/competence/C9/preuves` répondait 200
  avec une liste vide, alors que `/api/competence/C9` répond 404. La route
  vérifie maintenant que la compétence existe : « compétence inconnue » (404)
  et « compétence sans preuve » (200, liste vide) ne se confondent plus.
- **Cinq nouveaux tests** dans `serveur/tests/api.test.js` (14 au total) :
  six identifiants mal formés refusés pour chaque route, une preuve valide
  mais absente (404) et une preuve existante (200), une compétence
  inexistante (404), et les preuves de C1 qui ne citent que des
  apprentissages critiques de C1.
- **README** : la phrase sur les tests mentionne le refus des identifiants
  mal formés.

Commits : `2623313` et `3335f55` sur `main`.

## Pourquoi

- **Un 500 doit signaler un défaut du serveur, pas une saisie du client.**
  Selon la RFC 9110, 400 signifie que le serveur ne traitera pas la requête
  « due to something that is perceived to be a client error » (section
  15.5.1), alors que 500 signale « an unexpected condition » côté serveur
  (section 15.6.1). Une supervision qui compte les 500 serait polluée par de
  simples fautes de frappe dans une adresse.
- **Valider au plus près de l'entrée.** La base reste la dernière ligne de
  défense (requêtes paramétrées `$1`, types), mais le serveur doit refuser
  ce qu'il sait déjà invalide, sans aller jusqu'à la base.
- **Lien avec le data engineering** : c'est le même réflexe qu'un contrat
  de données. FactoryFlow refuse un lot mal formé à l'ingestion et le met en
  quarantaine ; ici l'API refuse une requête mal formée à l'entrée.

## Vérifications faites dans la session

- PostgreSQL 16 local, base `butsd` initialisée par le serveur
  (`/api/sante` : 60 preuves), `npm test` : **14 tests réussis sur 14**.
- Les tests savent échouer : avec l'ancien `server.js` (remis le temps d'un
  essai), les deux tests sur les identifiants mal formés échouent.
- Volumes renvoyés par `/api/competence/:id/preuves` après correction :
  C1 20 lignes, C2 13, C3 21, C4 8 (une preuve peut apparaître pour
  plusieurs AC).
- GitHub Actions, workflow « Tests de l'API », exécution n° 5 sur `3335f55` :
  **réussie**.

## Sources

- PostgreSQL 18, *Numeric Types*, tableau 8.2 (`integer` : -2147483648 à
  +2147483647 ; `serial` : 1 à 2147483647) :
  <https://www.postgresql.org/docs/18/datatype-numeric.html>
- RFC 9110, *HTTP Semantics*, sections 15.5.1 (400), 15.5.5 (404) et
  15.6.1 (500) : <https://www.rfc-editor.org/rfc/rfc9110.html>

## Limites

- Les pages du site n'ont pas pu être vérifiées dans un navigateur pendant
  la session : Chart.js est chargé depuis un CDN inaccessible depuis cet
  environnement. Le comportement a été vérifié par l'API et les tests ; le
  client n'appelle `/api/competence/:id/preuves` qu'avec C1 à C4, donc la
  nouvelle réponse 404 ne change rien à l'affichage normal (à confirmer en
  ouvrant la page Compétences).
- `/api/competence/:id` accepte n'importe quelle chaîne et répond 404 ; ce
  n'est pas une erreur, mais `c1` (minuscule) donne aussi 404.
- `package-lock.json` n'est toujours pas versionné (décision à prendre avec
  les règles du projet de cours, voir le jour 14).
