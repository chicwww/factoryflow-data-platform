# ADR 0004 (Airflow plutôt que cron) et ADR 0005 (Streamlit)

Jour 23 de la feuille de route (fait le 2026-12-12). Documentation
d'architecture.

## Ce qui a été construit

- **[ADR 0004](../decisions/0004-airflow-rather-than-cron.md)** : pourquoi
  le pipeline quotidien est orchestré par un DAG Airflow 3 plutôt que par une
  ligne de crontab. Arguments tirés du code réel du DAG : dépendances
  explicites entre les neuf tâches (`>>`), `retries=2` avec 5 minutes
  d'attente, `retries=0` pour les deux contrôles de fraîcheur, date logique
  `{{ ds }}` qui rend un jour rejouable, `catchup=False` et backfill
  volontaire.
- **[ADR 0005](../decisions/0005-streamlit-for-the-demo-dashboard.md)** :
  pourquoi le tableau de bord de démonstration est une page Streamlit qui lit
  uniquement les marts dbt, comparée à un outil de BI en Docker et à un
  rapport HTML statique.
- **[Index des ADR](../decisions/README.md)** : tableau des cinq décisions,
  lié depuis le README.
- **`tests/test_decisions.py`** (18 tests, sans base de données) : les ADR
  sont numérotés de 0001 sans trou, le titre reprend le numéro du fichier,
  les sections Status, Context, Decision et Consequences sont présentes, les
  liens relatifs pointent vers des fichiers existants, et l'index liste tous
  les ADR et rien d'autre.

## Pourquoi

Les deux choix étaient faits depuis les phases 4 et 6, mais non justifiés
par écrit. Un ADR rend la décision discutable : on voit les options écartées
et ce qu'on accepte de perdre. Le test empêche la documentation de dériver
(un ADR renommé, un lien cassé, un ADR oublié dans l'index), comme
`tests/test_architecture_doc.py` le fait déjà pour le diagramme.

## Vérifications faites dans la session

- Chaque test du nouveau fichier a été vu en échec sur une erreur provoquée
  exprès, puis remis : ADR 0005 retiré de l'index, section « Consequences »
  renommée dans l'ADR 0004, lien vers un fichier absent ajouté à l'ADR 0002.
- Suite complète en local (Python 3.13.18, PostgreSQL 16.15 lancé sans
  Docker, après `make demo NO_DOCKER=1`) : 86 tests réussis, 3 ignorés ;
  Ruff sans erreur.
- CI GitHub Actions run n° 29 verte sur le commit de l'index et du test.

## Sources (lues le 2026-12-12)

- [Airflow, Dag Runs](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dag-run.html) :
  catchup désactivé par défaut, intervalle de données, date logique
  (documentation stable en version 3.4.1 ; le projet épingle 3.4.0).
- [Airflow, Backfill](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/backfill.html) :
  « Backfill can be created from either the CLI or the UI. »
- [Airflow, Dags](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html) :
  opérateurs `>>` et `default_args`.
- [cron(8)](https://man7.org/linux/man-pages/man8/cron.8.html) : sortie
  envoyée par courrier au propriétaire de la crontab, anacron pour les tâches
  périodiques.
- [Streamlit, App model summary](https://docs.streamlit.io/get-started/fundamentals/summary) :
  le script est réexécuté de haut en bas à chaque interaction.
- [Streamlit, Caching overview](https://docs.streamlit.io/develop/concepts/architecture/caching) :
  `st.cache_data` et `ttl`.

## Limites

- Aucune mesure ne compare Airflow et cron : les ADR comparent des
  garanties, pas des performances.
- La CI charge et teste le DAG, mais ne lance pas d'ordonnanceur Airflow : une
  exécution planifiée complète reste à confirmer avec `airflow standalone`.
- Le tableau de bord n'utilise pas encore `st.cache_data` : chaque
  rechargement relit les sept marts. Noté dans l'ADR 0005 comme amélioration
  à faire avant tout usage partagé.
- Le test vérifie la forme des ADR, pas la justesse de leur contenu.
