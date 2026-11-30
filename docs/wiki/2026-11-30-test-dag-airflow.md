# Test de chargement du DAG Airflow et job CI `airflow`

Jour 11 de la feuille de route (fait le 2026-11-30).

## Ce qui a été construit

- `tests/test_airflow_dag.py` : cinq tests qui chargent le dossier
  `airflow/dags/` avec `DagBag`, sans base Airflow ni PostgreSQL :
  1. aucune erreur d'import, et un seul DAG (`factoryflow_pipeline`) ;
  2. aucun avertissement de dépréciation émis par le fichier du DAG ;
  3. les six tâches forment exactement la chaîne
     `generate_or_detect_file → ingest_to_postgres → dbt_run → dbt_test →
     score_anomalies → publish_results` ;
  4. `catchup=False` et, sur chaque tâche, 2 reprises espacées de 5 minutes et
     un délai maximal de 15 minutes ;
  5. le lot généré pour une date `ds` est bien daté de ce jour-là.
- Le DAG utilise maintenant les imports d'Airflow 3 :
  `from airflow.sdk import DAG` et les opérateurs du provider standard
  (`airflow.providers.standard.operators.bash` / `.python`).
- `requirements-airflow.txt` (Airflow 3.4.0 et pytest), installé avec le
  fichier de contraintes officiel d'Airflow.
- Un quatrième job CI, `airflow`, en parallèle de `tests` et `dbt` : il
  installe Airflow, exécute le fichier du DAG avec Python (le « Dag Loader
  Test » de la documentation), puis lance les tests.
- Une cible `make airflow-test` qui fait la même chose en local dans
  `.venv-airflow`, avec le fichier de contraintes de la version de Python
  locale.

## Pourquoi

- Le DAG n'était vérifié par aucun test : une faute de frappe dans un import
  ou une dépendance de tâche cassée n'aurait été vue qu'au lancement
  d'Airflow.
- Sous Airflow 3.4.0, les anciens imports `airflow.operators.bash` et
  `airflow.operators.python` fonctionnent encore, mais émettent chacun un
  avertissement de dépréciation (observé dans la session). Le test 2 empêche
  d'en réintroduire.
- **Bogue réel trouvé** : `generate_or_detect_file` n'envoyait pas la date
  d'exécution au générateur. Chaque exécution produisait donc des événements
  datés du 2026-01-01, quelle que soit la date `ds`. `docs/results.md`
  décrivait ce correctif comme fait (phase 5), mais il n'était pas dans le
  code. Le test 5 l'a montré (`{'2026-01-01'} != {'2026-02-03'}`), puis le
  correctif l'a fait passer. `results.md` porte une note de correction.
- Pourquoi un fichier d'exigences séparé : le fichier de contraintes
  d'Airflow 3.4.0 épingle `psycopg2-binary==2.9.13` et
  `scikit-learn==1.9.1`, alors que le projet épingle 2.9.12 et 1.9.0 ; pip
  refuse alors l'installation (« ResolutionImpossible », observé). Le DAG
  n'importe le code du projet qu'à l'exécution des tâches, donc ces paquets ne
  sont pas nécessaires pour le charger.

## Vérifications faites

Python 3.13, Airflow 3.4.0 installé avec
`constraints-3.4.0/constraints-3.13.txt`, PostgreSQL 16 local.

- `make airflow-test` (environnement neuf) : 4 tests réussis au premier
  commit, 5 après le correctif de date.
- Avec les anciens imports remis temporairement : le test 2 échoue comme
  prévu.
- Sans Airflow installé : le fichier de test est ignoré (« 1 skipped »), la
  suite principale reste à 26 réussis, 2 ignorés.
- Exécution complète : `airflow db migrate` puis
  `airflow dags test factoryflow_pipeline 2026-02-03` → `state=success` en
  21,3 s ; `dbt run` PASS=9, `dbt test` PASS=48 ; 98 lignes chargées pour
  `airflow/2026-02-03`, toutes datées du 2026-02-03 (hors horodatages en 1900
  injectés volontairement).
- Le job CI tourne en Python 3.12 avec `constraints-3.12.txt` (fichier
  vérifié accessible). Première exécution sur GitHub (run n° 7 du
  2026-11-30, commit `b3c5ebc`) : les quatre jobs `lint`, `tests`, `dbt` et
  `airflow` réussis ; dans le job `airflow`, les 5 tests apparaissent
  `PASSED` (aucun ignoré).

## Limites

- Le DAG exige désormais Airflow 3 : le module `airflow.sdk` n'existe pas en
  Airflow 2. La version d'Airflow utilisée lors des mesures de la
  phase 4 n'est pas notée dans le dépôt (à confirmer).
- Les tests ne lancent pas les tâches dans Airflow (sauf le test 5, qui
  appelle directement la fonction Python). L'exécution complète a été faite à
  la main ; elle n'est pas en CI car elle demande dbt, PostgreSQL et la base
  de métadonnées d'Airflow dans le même job.
- Airflow n'est toujours pas dans `docker-compose.yml`.
- Piège noté : le dossier `airflow/` du dépôt est importable comme paquet
  d'espace de noms. Sans Airflow installé, `import airflow` réussit quand même
  (sur ce dossier). Le test vise donc `airflow.dag_processing.dagbag`.

## Sources

- [Installation from PyPI — Airflow 3.4.0 Documentation](https://airflow.apache.org/docs/stable/installation/installing-from-pypi.html) (commande `pip install ... --constraint`, motif d'URL des contraintes ; consulté le 2026-11-30)
- [Best Practices — Airflow Documentation](https://airflow.apache.org/docs/stable/best-practices.html) (« Dag Loader Test », tests unitaires de chargement, exemples avec `from airflow.sdk import DAG`)
- [apache-airflow sur PyPI](https://pypi.org/project/apache-airflow/) (3.4.0, dernière version publiée au 2026-11-30)
