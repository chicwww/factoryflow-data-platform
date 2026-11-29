# Fiche : lancer dbt dans la CI

## Le concept en une phrase

Faire tourner `dbt build` dans GitHub Actions, c'est vérifier à chaque
modification que toutes les transformations SQL se construisent et que les
données obtenues respectent les règles de qualité, sur une base neuve.

## Ce que fait chaque partie

- **Le conteneur PostgreSQL de service** : une base vide, créée pour le job et
  détruite après. Rien ne dépend d'un état laissé par une exécution précédente.
- **`scripts/ingest_sample_data.py`** : remplit le schéma `raw` avec
  l'échantillon synthétique. dbt ne lit que des données déjà chargées, il faut
  donc l'ingestion avant.
- **`dbt debug`** : contrôle rapide du profil et de la connexion. S'il échoue,
  on sait tout de suite que le problème vient de la configuration et non d'un
  modèle.
- **`dbt build`** : fait en une commande ce que `dbt run` + `dbt test` font
  séparément, mais dans l'ordre du graphe : un modèle est testé juste après sa
  construction, et si un test bloquant échoue, les modèles qui en dépendent
  sont sautés.
- **`--project-dir dbt --profiles-dir dbt`** : le projet dbt est dans un
  sous-dossier, et le `profiles.yml` du dépôt lit les identifiants dans les
  variables d'environnement (`env_var`). Aucun mot de passe n'est écrit dans
  le fichier.
- **Le test de scoring final** : il vérifie que le module Python d'anomalies
  arrive à lire les marts que dbt vient de créer. C'est un test de bout en bout
  de la chaîne ingestion → dbt → scoring.
- **`dbt-core==1.11.17` dans `requirements.txt`** : sans cette ligne, pip a
  installé une version bêta de dbt. Épingler, c'est garantir que la CI de
  demain utilise les mêmes outils que celle d'aujourd'hui.

## Pourquoi c'est dans un portfolio de data engineer

Un data analyst écrit des requêtes ; un data engineer s'assure qu'elles
continuent de fonctionner quand le code change. Montrer des transformations
testées automatiquement à chaque push prouve qu'on sait traiter le SQL comme
du logiciel : versionné, testé, reproductible.

## Question d'entretien type

**« Quelle est la différence entre `dbt run`, `dbt test` et `dbt build` ? Lequel
mettre en CI ? »**

Réponse type : `dbt run` construit les modèles, `dbt test` exécute les tests
de données sur ce qui existe déjà. `dbt build` fait les deux (plus les seeds
et snapshots) en suivant le graphe de dépendances : chaque modèle est testé
juste après sa construction, et un échec bloque les modèles en aval. En CI,
je préfère `dbt build` sur une base vierge alimentée par un petit jeu de
données synthétique : on vérifie à la fois que le SQL compile et que les
résultats respectent les règles, sans toucher à la production.

**Question de relance : « Pourquoi épingler les versions ? »**

Parce qu'une contrainte large peut faire changer d'outil sans que le code
change. Ici, pip installait une bêta de dbt-core : la CI aurait pu casser
(ou pire, passer) pour une raison étrangère au projet.

## À retenir

- Base neuve à chaque exécution → résultat reproductible.
- Ingestion avant dbt, dbt avant les tests qui lisent les marts.
- Identifiants par variables d'environnement, jamais en dur.
- Toujours épingler les dépendances, y compris celles qu'on n'installe pas
  directement quand elles posent problème.
