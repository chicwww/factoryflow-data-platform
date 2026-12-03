# Intégration continue du portfolio de visualisation

Jour 14 de la feuille de route (fait le 2026-12-03). Journée consacrée au
second dépôt du portfolio,
[chicwww/Data-Science-Project-](https://github.com/chicwww/Data-Science-Project-)
(site Node.js, Express et PostgreSQL du module « Programmation Web pour la
visualisation », BUT SD parcours VCOD). Ce dépôt n'a pas de dossier de
documentation propre et suit les règles d'un projet de cours : la page de
wiki et la fiche d'apprentissage restent donc ici, dans FactoryFlow.

## Ce qui a été construit (dans Data-Science-Project-)

- **Un nouveau test** dans `serveur/tests/api.test.js` : il lit les preuves
  (`/api/preuves`), les certificats (`/api/certificats`) et les publications
  (`/api/publications`), rassemble tous les noms de fichiers cités (captures,
  images, PDF), puis envoie une requête `HEAD /preuves/<fichier>` pour chacun.
  Le test échoue en listant les fichiers qui ne renvoient pas 200.
- **Un workflow GitHub Actions** `.github/workflows/tests.yml` : à chaque
  envoi sur `main` et à chaque pull request, il démarre une base PostgreSQL 16
  en conteneur de service, installe les dépendances, crée un `.env` avec un
  mot de passe aléatoire, lance le serveur, attend que `/api/sante` réponde,
  puis exécute `npm test`. En cas d'échec, le journal du serveur est affiché.
- **Le README** : badge de la CI, déroulement des tests automatiques, dossier
  `.github/workflows/` dans l'organisation du dépôt.

Commits : `9a4606e`, `4077c16`, `cd3f74f` sur `main`.

## Pourquoi

- **La base référence des fichiers qui vivent hors de la base.** Les captures
  et PDF sont dans `client/preuves/`, leurs noms dans `bdd/init_db.sql`. Le
  dépôt reçoit de nouvelles preuves presque chaque jour : un nom mal recopié
  donnerait une image cassée sans aucune erreur côté serveur. C'est un
  contrôle d'**intégrité référentielle** entre la base et le système de
  fichiers, qu'aucune clé étrangère ne peut assurer.
- **Tester par HTTP plutôt qu'en lisant le disque.** On vérifie ce que voit
  vraiment le navigateur : la route statique d'Express, le dossier servi et
  l'encodage du nom. `HEAD` évite de télécharger les fichiers.
- **Aucun secret dans le dépôt.** Le conteneur de service utilise
  `POSTGRES_HOST_AUTH_METHOD: trust` (base jetable, détruite à la fin du job),
  et le `.env` exigé par le serveur reçoit un mot de passe tiré au hasard par
  `openssl rand`. Le fichier de workflow ne contient donc aucun mot de passe.
- **Même version que le poste de travail.** `postgres:16` comme dans
  `docker-compose.yml`, Node.js 22 (le README demande au moins 20.6 pour
  l'option `--env-file`).

## Vérifications faites dans la session

- PostgreSQL 16.15 local, base `butsd` recréée vide, puis les étapes du
  workflow rejouées à la main : `npm install`, `.env` aléatoire, `npm start`,
  `/api/sante` répond `{"serveur":"ok","base":"ok","nb_preuves":40}`,
  `npm test` : 9 tests réussis sur 9.
- Le nouveau test sait échouer : en déplaçant temporairement
  `s301_imports.png` hors de `client/preuves/`, il échoue et nomme ce fichier.
  Le fichier a été remis en place avant le commit.
- Versions des actions vérifiées sur les dépôts officiels (étiquettes git) :
  `actions/checkout@v7` (dernière v7.0.1) et `actions/setup-node@v7`
  (dernière v7.2.0, entrée `node-version` documentée dans son README).
- GitHub Actions, exécution n° 1 du workflow « Tests de l'API » sur `cd3f74f` :
  **réussie**.

## Limites

- Le test ne contrôle que les fichiers **cités** : un fichier présent dans
  `client/preuves/` mais cité nulle part (fichier orphelin) n'est pas signalé.
- Le serveur se connecte toujours à `localhost:5432` en dur dans `server.js` ;
  la CI s'y adapte grâce au port publié du conteneur de service, sans modifier
  le code du projet de cours.
- Pas de fichier `package-lock.json` versionné : la CI installe la dernière
  version compatible d'Express et de `pg`, ce qui peut varier d'une exécution
  à l'autre. À discuter avec les règles du projet avant de l'ajouter.

## Sources

- GitHub Docs, « Creating PostgreSQL service containers » :
  <https://docs.github.com/en/actions/tutorials/use-containerized-services/create-postgresql-service-containers>
- README de `actions/setup-node` (v7) : <https://github.com/actions/setup-node>
- Image officielle PostgreSQL, variable `POSTGRES_HOST_AUTH_METHOD` :
  <https://hub.docker.com/_/postgres>
- Module de test intégré à Node.js : <https://nodejs.org/api/test.html>
