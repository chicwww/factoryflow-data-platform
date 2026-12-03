# Fiche : faire tourner les tests tout seuls, et vérifier les fichiers cités

## Le concept en une phrase

L'**intégration continue** (CI), c'est demander à GitHub de relancer les
tests à chaque envoi de code, sur une machine neuve, pour savoir tout de
suite si quelque chose est cassé, sans dépendre de « chez moi ça marche ».

## Le problème de départ

Dans le portfolio de visualisation, la table `preuve_image` contient des noms
de fichiers (`s301_imports.png`…), mais les images sont dans le dossier
`client/preuves/`. Si un nom est mal écrit, PostgreSQL ne voit rien : c'est
juste du texte. Le site affiche alors une image cassée.

## Ce que fait chaque partie

**Le test (`serveur/tests/api.test.js`)**

1. `fichiersCites()` appelle trois routes de l'API (preuves, certificats,
   publications) et met tous les noms de fichiers dans une seule liste.
   `filter(Boolean)` enlève les cases vides (un certificat sans image).
2. Pour chaque nom, `fetch(..., { method: "HEAD" })` demande au serveur
   « ce fichier existe-t-il ? » sans le télécharger.
3. Les noms qui ne répondent pas 200 vont dans `manquants`. Le test exige que
   cette liste soit vide ; sinon il affiche les noms fautifs.

**Le workflow (`.github/workflows/tests.yml`)**

- `on: push / pull_request` : quand le lancer.
- `services: bdd: image: postgres:16` : GitHub démarre une vraie base
  PostgreSQL à côté du job, et attend qu'elle soit prête (`pg_isready`).
- `POSTGRES_HOST_AUTH_METHOD: trust` : base jetable, pas de mot de passe à
  stocker. Le `.env` reçoit un mot de passe aléatoire (`openssl rand -hex 16`)
  parce que le serveur refuse de démarrer sans.
- `npm start ... &` : le serveur tourne en arrière-plan ; la boucle `for`
  interroge `/api/sante` jusqu'à 30 fois avant d'abandonner.
- `npm test` : les 9 tests. `if: failure()` affiche le journal du serveur
  seulement si quelque chose a échoué.

## Pourquoi c'est dans un portfolio de data engineer

- Un pipeline de données sans tests automatiques n'est pas fiable : la CI est
  attendue partout (dbt, Airflow, API).
- Le test des fichiers est un contrôle de **qualité des données** : vérifier
  qu'une référence pointe vers quelque chose qui existe (comme une clé
  étrangère, mais entre une base et un dossier, ou une base et un stockage
  objet type S3).
- Le choix « aucun secret dans le dépôt » montre une bonne pratique de
  sécurité.

## Questions d'entretien préparées

**« Qu'est-ce qu'un service container dans GitHub Actions ? »**
Réponse type : un conteneur Docker lancé par GitHub à côté du job, par exemple
une base PostgreSQL, accessible sur `localhost` grâce au port publié. Il est
créé pour le job et détruit à la fin, donc chaque exécution part d'une base
propre et reproductible.

**« Comment vérifier l'intégrité entre une base et des fichiers stockés
ailleurs ? »**
Réponse type : la base ne peut pas le garantir avec une clé étrangère. On
écrit un contrôle qui liste les références (requête SQL ou API) et vérifie
l'existence de chaque fichier (requête HEAD, `ls` sur le stockage). On le
lance en CI et on vérifie qu'il sait échouer, en retirant volontairement un
fichier : un test qui ne peut pas échouer ne protège rien.

**« Comment gérez-vous les mots de passe dans une CI ? »**
Réponse type : jamais en clair dans le dépôt. Pour une base de test jetable,
on peut s'en passer (authentification `trust`) ou en générer un au vol ; pour
un vrai service, on utilise les secrets chiffrés de GitHub (`secrets.X`).

## À retenir

CI = les tests relancés automatiquement sur une machine neuve. Un bon test
de données vérifie aussi ce que la base ne peut pas vérifier seule.
