# Une commande pour tout lancer, et la fraîcheur contrôlée dans Airflow

Jour 19 de la feuille de route (fait le 2026-12-08). Reproductibilité et
orchestration.

## Ce qui a été construit

- **`make demo`** (`Makefile`) : une seule commande pour passer d'un clone
  du dépôt à des marts construits et testés.
  1. `make setup` installe les dépendances dans `.venv`, seulement si
     `requirements.txt` a changé (fichier témoin `.venv/.installed`) ;
  2. `docker compose up -d --wait --wait-timeout 120 postgres` démarre
     PostgreSQL 16 et attend que son healthcheck (`pg_isready`) soit vert ;
  3. `scripts/wait_for_postgres.py` ouvre une vraie connexion avec les
     identifiants du projet, avec nouvelles tentatives pendant 60 s au plus ;
  4. `make dbt-build` : ingestion, fraîcheur des tables brutes,
     `dbt build`, notation des anomalies, fraîcheur des scores,
     reconstruction du mart des anomalies (les mêmes étapes que la CI) ;
  5. affichage de la suite : `make dashboard`, `make stop`.
  `make demo NO_DOCKER=1` saute l'étape Docker pour une base déjà lancée.
- **`src/factoryflow/readiness.py`** : la fonction `wait_for_postgres`,
  avec l'horloge et l'attente injectables, et **`tests/test_readiness.py`**
  (3 tests sans base : prête tout de suite, prête après 3 échecs, abandon
  après le délai avec la dernière erreur).
- **Deux tâches de fraîcheur dans le DAG Airflow**, reportées du jour 18 :
  `check_raw_freshness` après l'ingestion et `check_scores_freshness` après
  la notation. Le DAG passe de 7 à 9 tâches. Ces deux tâches ont
  `retries=0` ; les autres gardent 2 nouvelles tentatives.
- **Une fonction `dbt_task`** dans le DAG remplace trois blocs
  `BashOperator` presque identiques : chaque tâche dbt ne décrit plus que
  ses arguments (`run --exclude stg_anomaly_scores+`, etc.).
- **Un job CI `demo`** qui lance `make demo` deux fois de suite sur un
  runner GitHub, avec le vrai `docker compose`.
- README (section « Run the demo in one command ») et CONTRIBUTING mis à
  jour ; ils citaient un fichier `.env.example` qui n'existe pas.
- `docs/architecture.md` : diagramme du DAG à 9 tâches.

## Pourquoi

- **Un projet qu'on ne sait pas lancer ne prouve rien.** Un correcteur de
  dossier ou un recruteur passe quelques minutes sur un dépôt. Une seule
  commande, documentée et vérifiée par la CI, montre que le projet tourne
  ailleurs que sur la machine de son autrice.
- **Healthcheck et connexion réelle ne disent pas la même chose.**
  `pg_isready` dans le conteneur dit que le serveur répond. La connexion
  depuis l'hôte vérifie aussi le port publié, l'utilisateur et le mot de
  passe. Les deux sont gardés : `--wait` évite de démarrer trop tôt, le
  script donne une erreur claire si les identifiants ne correspondent pas.
- **La fraîcheur dans le DAG, pas seulement dans la CI.** La CI teste le
  code sur des données fraîches par construction. En production, c'est le
  DAG quotidien qui verrait un lot manquant : sans contrôle, il
  reconstruirait les marts avec les données de la veille et resterait vert.
- **Pas de nouvelle tentative pour un contrôle de fraîcheur.** L'ingestion
  est déjà terminée quand le contrôle tourne ; relancer cinq minutes plus
  tard donnerait le même résultat et retarderait l'alerte de dix minutes.

## Vérifications faites dans la session

- PostgreSQL 16 local, dbt-core 1.11.17, Airflow 3.4.0 (contraintes
  officielles pour Python 3.13).
- **`make demo NO_DOCKER=1` sur une base vide et sans `.venv`** : 47 s au
  total (dont l'installation des dépendances) ; fraîcheur 3/3, 87 nœuds
  dbt réussis, fraîcheur des scores 1/1, 8 nœuds réussis. **Deuxième
  exécution** : 15,5 s, aucune réinstallation, mêmes résultats.
- `scripts/wait_for_postgres.py` sur un port fermé avec `--timeout 2` :
  message « PostgreSQL not reachable after 2 attempts » et code de sortie 1.
- **`airflow dags test factoryflow_pipeline 2026-12-08`** : les 9 tâches
  réussies, dans l'ordre attendu.
- **Test du contrôle** : `ingested_at` de `raw.production_events` vieilli
  de 72 h, puis `airflow tasks test ... check_raw_freshness` :
  `ERROR STALE freshness of raw.production_events`, commande terminée avec
  le code 1, tâche à l'état `failed`. Données remises en place ensuite.
- `pytest` : 57 réussis, 3 ignorés ; tests du DAG sous Airflow : 7 réussis.
  Ruff sans erreur ; les 3 diagrammes Mermaid de `docs/architecture.md`
  rendus avec `mmdc` ; workflow validé avec actionlint.
- **Non vérifié dans la session** : `docker compose up`. Le registre Docker
  Hub n'est pas joignable depuis l'environnement de travail, l'image
  `postgres:16` n'a donc pas pu être téléchargée. Seuls
  `docker compose config` et la présence des options `--wait` et
  `--wait-timeout` (Compose v5.8.1) ont été vérifiés ici. C'est le rôle du
  job CI `demo`.

## Vérification par la CI (run n° 22, 5 jobs verts)

Sur un runner GitHub neuf (Ubuntu, Python 3.12), le job `demo` a lancé
`make demo` deux fois, avec le vrai `docker compose` :

- **première exécution : 65 s** (installation des dépendances,
  téléchargement de l'image, pipeline). Conteneur démarré puis « Healthy »
  en 5,5 s ; « PostgreSQL ready (attempt 1) » ; 87 puis 8 nœuds dbt
  réussis ;
- **seconde exécution : 16 s**, aucune réinstallation, mêmes résultats.

Durées lues dans les horodatages des étapes du job ; elles varient d'un
runner à l'autre.

## Limites

- `make demo` demande Docker, Python 3.12 ou plus et `make` sur la
  machine : pas encore d'image tout-en-un.
- Airflow ne fait pas partie de la démo : il s'installe à part
  (`make airflow-test`) car ses contraintes de versions entrent en conflit
  avec celles du projet. La démo exécute les mêmes étapes que le DAG, mais
  pas le DAG lui-même.
- Le port 5432 doit être libre ; sinon, définir `POSTGRES_PORT`.
- Les identifiants par défaut (`change_me_locally`) sont faits pour un
  usage local uniquement.
- Le seuil de 48 h vient d'un choix de démonstration (deux lots quotidiens
  manqués), pas d'un besoin métier réel.
- La documentation de dbt indique qu'une source périmée donne un code de
  sortie non nul « warning ou erreur » ; la mesure du jour 18 (dbt 1.11.17)
  donne 0 pour un avertissement. On se fie à la mesure ; à revérifier à
  chaque montée de version.

## Sources

- Docker, `docker compose up` (options `--wait`, `--wait-timeout`,
  `--detach`), consulté le 2026-12-08 :
  <https://docs.docker.com/reference/cli/docker/compose/up/>
- dbt, commande `dbt source freshness`, consulté le 2026-12-08 :
  <https://docs.getdbt.com/reference/commands/source>
- dbt, configuration `freshness` :
  <https://docs.getdbt.com/reference/resource-configs/freshness>
- Airflow, bonnes pratiques et tests de DAG :
  <https://airflow.apache.org/docs/stable/best-practices.html>
- Seuils de fraîcheur et codes de sortie mesurés :
  [page du jour 18](2026-12-07-fraicheur-et-contrats-dbt.md)
