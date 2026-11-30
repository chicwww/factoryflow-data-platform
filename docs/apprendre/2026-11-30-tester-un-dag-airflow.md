# Fiche : tester un DAG Airflow sans lancer Airflow

## Le concept en une phrase

Un DAG Airflow est un fichier Python : on peut le charger dans un test, comme
le ferait le planificateur, et vérifier qu'il s'importe sans erreur et que ses
tâches sont branchées dans le bon ordre, avant tout déploiement.

## Ce que fait chaque partie

- **`DagBag(dag_folder=...)`** : c'est l'objet qu'Airflow utilise pour lire
  un dossier de DAG. Après le chargement :
  - `dagbag.import_errors` contient les fichiers qui ont planté (vide = OK) ;
  - `dagbag.dags` est un dictionnaire `{dag_id: DAG}`.
- **`dagbag.dags[DAG_ID]` plutôt que `get_dag()`** : sous Airflow 3.4,
  `get_dag()` interroge la base de métadonnées d'Airflow. On veut un test qui
  tourne sans base, donc on lit le dictionnaire.
- **Test de la chaîne** : pour chaque paire (amont, aval) de la liste
  attendue, `downstream_task_ids` doit valoir exactement `{aval}`. Si quelqu'un
  ajoute ou inverse une flèche `>>`, le test casse.
- **Test des réglages** : `retries`, `retry_delay` et `execution_timeout` sur
  chaque tâche, et `catchup=False`. Ce sont eux qui rendent le pipeline
  résistant aux pannes passagères ; ils ne doivent pas disparaître par erreur.
- **Test des avertissements** : `warnings.catch_warnings(record=True)` capture
  les avertissements pendant le chargement ; on garde ceux qui viennent du
  fichier du DAG et on exige qu'il n'y en ait aucun. C'est ce qui a montré que
  les imports `airflow.operators.*` étaient dépréciés.
- **Test de la date** : on charge le module du DAG, on remplace
  `PROJECT_ROOT` par un dossier temporaire (`monkeypatch`), on appelle la
  fonction de la première tâche avec `ds="2026-02-03"`, puis on lit le CSV
  produit. Toutes les dates doivent être le 2026-02-03. C'est ce test qui a
  trouvé le bogue : tout était daté du 2026-01-01.
- **`pytest.importorskip("airflow.dag_processing.dagbag")`** : si Airflow
  n'est pas installé, le fichier est ignoré au lieu d'échouer. On vise un
  sous-module précis parce que le dossier `airflow/` du dépôt suffit à rendre
  `import airflow` « réussi » (paquet d'espace de noms Python).
- **Le fichier de contraintes** : Airflow a des centaines de dépendances.
  L'équipe d'Airflow publie, pour chaque version et chaque Python, une liste
  de versions testées ensemble. On l'utilise avec `--constraint` pour obtenir
  une installation reproductible.

## Pourquoi c'est dans un portfolio de data engineer

L'orchestration est au cœur du métier : un DAG cassé, c'est un pipeline qui
ne tourne plus la nuit. Montrer qu'on teste ses DAG en CI (et pas seulement
ses fonctions Python) prouve qu'on traite l'orchestration comme du code. Le
bogue de date trouvé ici est aussi un bon exemple honnête à raconter : la
documentation disait « corrigé », le test a montré que non.

## Question d'entretien type

**« Comment testez-vous un DAG Airflow ? »**

Réponse type : à trois niveaux. D'abord un test de chargement : je charge le
dossier avec `DagBag` et je vérifie qu'il n'y a aucune erreur d'import ; c'est
rapide et ça attrape les fautes de syntaxe et les dépendances manquantes.
Ensuite des tests de structure : l'ordre des tâches, les reprises, les délais,
le `catchup`. Enfin, la logique métier est dans des fonctions Python
ordinaires, testées séparément avec pytest ; je peux aussi appeler la
fonction d'une tâche directement avec une date donnée. Pour un test de bout
en bout, `airflow dags test <dag_id> <date>` exécute toutes les tâches dans un
seul processus, sans planificateur.

**Question de relance : « Pourquoi des contraintes à l'installation
d'Airflow ? »**

Parce qu'Airflow dépend de beaucoup de bibliothèques et que pip, sans limite,
peut choisir des versions jamais testées ensemble. Le fichier de contraintes
officiel fige un ensemble validé. Revers vécu ici : il fige aussi
`psycopg2-binary` et `scikit-learn` à d'autres versions que le projet, d'où un
environnement séparé pour les tests du DAG.

## À retenir

- `DagBag` + `import_errors == {}` = le test minimal de tout projet Airflow.
- En Airflow 3 : `from airflow.sdk import DAG` et les opérateurs du provider
  `standard`.
- Un test qui passe ne prouve rien s'il n'a jamais échoué : ici, on l'a vu
  échouer avant le correctif.
- La documentation d'un projet peut mentir ; un test, beaucoup moins.
