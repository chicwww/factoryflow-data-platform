# Squelette du tableau de bord Streamlit

Jour 13 de la feuille de route (fait le 2026-12-02). Début de la phase 6.

![Capture du squelette, sur l'échantillon synthétique](../img/dashboard-squelette.png)

## Ce qui a été construit

- `src/factoryflow/dashboard_data.py` : la seule porte d'accès du tableau de
  bord à la base.
  - `MART_QUERIES` : une requête par mart (`mart_production_daily`,
    `mart_quality_summary`, `mart_machine_downtime`), colonnes listées
    explicitement, toutes dans le schéma `public_marts`.
  - `load_mart` : exécute une de ces requêtes et renvoie un DataFrame pandas ;
    refuse tout nom absent de la liste ; transforme l'erreur « table
    inexistante » en `MartsNotBuiltError`.
  - `summarize_production` : les chiffres du haut de page (machines, jours,
    événements, taux de défauts global).
- `dashboard/app.py` : la page Streamlit. Quatre indicateurs, la période
  couverte, puis les trois marts en tableaux. Deux messages clairs au lieu
  d'une trace d'erreur : base injoignable (`make start`) et marts absents
  (`make dbt-build`).
- `make dashboard` : lance la page sur <http://localhost:8501>.
- Tests :
  - `tests/test_dashboard_data.py` (5 tests, sans base) : chaque requête ne
    lit que `public_marts.<son mart>` ; `load_mart("raw.production_events")`
    est refusé ; le taux global est pondéré ; il vaut `None` sans contrôle ;
    cas du mart vide.
  - `tests/test_dashboard_app.py` (3 tests avec `AppTest` de Streamlit, qui
    exécute la page sans navigateur) : base injoignable, marts absents, marts
    construits.
- CI : le dossier `dashboard` est contrôlé par Ruff ; le job `dbt` lance le
  test « marts construits » juste après `dbt build`. Dans le job `tests`, ce
  test est ignoré (pas de marts) mais les deux autres tournent.

## Pourquoi

- **Lire uniquement les marts.** Les marts sont la couche contractuelle :
  testées par dbt, documentées dans le dictionnaire de données. Si le tableau
  de bord lisait `raw.*`, il recalculerait des règles métier déjà écrites en
  SQL, et deux chiffres différents pourraient circuler. La règle n'est pas
  seulement écrite : un test la vérifie.
- **Taux de défauts pondéré.** Le taux global est `somme des échecs / somme
  des contrôles`, pas la moyenne des taux journaliers. Une journée avec 2
  contrôles ne doit pas peser autant qu'une journée avec 200. Le test
  `test_summary_weights_the_defect_rate_by_number_of_checks` montre l'écart
  (1 % au lieu de 50 %).
- **`None` plutôt que 0.** Sans contrôle, le taux est inconnu ; la page
  affiche « n/d ». C'est la même convention que `defect_rate` dans les marts.
- **Requêtes via le curseur psycopg2.** Avec une connexion psycopg2,
  `pandas.read_sql` émet l'avertissement « pandas only supports SQLAlchemy
  connectable (engine/connection) or database string URI or sqlite3 DBAPI2
  connection » (constaté dans la session avec pandas 3.1.1). On construit
  donc le DataFrame à partir du curseur, sans ajouter SQLAlchemy.

## Vérifications faites dans la session

- Base locale PostgreSQL 16 : ingestion de l'échantillon, `dbt build`
  (57 nœuds réussis), puis la page lancée avec `streamlit run` en mode
  headless (point de santé `/_stcore/health` : `ok`) et capturée avec
  Playwright (image ci-dessus).
- Chiffres affichés recoupés en SQL sur `public_marts.mart_production_daily` :
  5 machines, 290 événements, 15 échecs sur 248 contrôles, soit 6,05 %
  (affiché 6.0 %), 3 jours du 2026-01-01 au 2026-01-03. Ce sont les chiffres
  de l'échantillon synthétique, pas d'une usine réelle.
- `pytest` : 37 tests réussis, 2 ignorés (le test de scoring « marts
  absents », car les marts existaient localement, et le test Airflow qui
  demande son propre environnement).
- `ruff check` et `ruff format --check` : aucun problème.
- Résultat de la CI GitHub : voir la feuille de route du jour 13.

## Versions et sources

- Streamlit 1.67.0, sortie le 5 novembre 2026 (notes de version officielles).
  La 1.68.0 est parue sur PyPI le 1er décembre, la veille : on ne la prend
  pas tant qu'elle n'a pas quelques semaines.
  <https://docs.streamlit.io/develop/quick-reference/release-notes/2026>
- `AppTest.from_file(..., default_timeout=...)`, `.run()`, accès à
  `at.metric`, `at.dataframe`, `at.error`, `at.warning`, `at.exception` :
  <https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.AppTest>
  et <https://docs.streamlit.io/develop/concepts/app-testing/get-started>
- pandas 3.1.1 (série 3.1, sortie de la 3.1.0 le 22 octobre 2026 ; la 3.1.2
  date du 30 novembre) : <https://pandas.pydata.org/docs/whatsnew/v3.1.0.html>

## Limites

- C'est un squelette : des tableaux et quatre indicateurs, pas encore de
  graphiques. Fraîcheur, volumes et rejets arrivent au jour 15 ; tendances
  et anomalies au jour 16.
- Les rejets (`raw.quarantine`) et les scores d'anomalie (`raw.anomaly_scores`)
  ne sont pas des marts. Pour les afficher sans casser la règle « marts
  uniquement », il faudra d'abord les exposer par des modèles dbt (source
  déclarée puis mart). C'est noté pour les jours 15 et 16.
- La capture ne montre que le haut de la page : Streamlit fait défiler son
  propre conteneur, la capture pleine page s'arrête donc au deuxième tableau.
- Aucun cache (`st.cache_data`) : chaque rechargement relit les marts. Sur
  15 lignes ce n'est pas un problème ; à revoir si le volume grandit.
