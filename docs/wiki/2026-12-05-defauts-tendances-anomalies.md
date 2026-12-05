# Taux de défauts, tendance et anomalies dans le tableau de bord

Jour 16 de la feuille de route (fait le 2026-12-05). Suite de la phase 6.

![Section « Taux de défauts : tendance » et « Anomalies à examiner », sur l'échantillon synthétique](../img/dashboard-defauts-anomalies.png)

## Ce qui a été construit

- **`raw.anomaly_scores` devient une source dbt**, avec `machine_day_key`
  unique et non nul. Chaque colonne est décrite, donc elle entre dans le
  dictionnaire de données (21 relations au lieu de 17).
- **`stg_anomaly_scores`** (vue) : renomme `machine_day_key` en
  `production_day_id`, le nom utilisé par `mart_production_daily`.
- **`mart_defect_trend`** (table) : une ligne par jour, toutes machines
  confondues, avec le taux de défauts du jour et le taux sur les 7 jours
  calendaires qui se terminent ce jour-là. Les deux taux sont pondérés
  (somme des défauts ÷ somme des contrôles) et valent `null` s'il n'y a eu
  aucun contrôle.
- **`mart_anomaly_review`** (table) : une ligne par journée-machine notée,
  à côté de ses chiffres de production (taux de défauts, unités
  incohérentes), avec `flagged_by` = `baseline`, `isolation_forest`, `both`
  ou `null`.
- **Deux tests singuliers** :
  - `assert_defect_trend_matches_daily` : la tendance a les mêmes totaux de
    contrôles et de défauts que `mart_production_daily`, et ses taux restent
    entre 0 et 1 ;
  - `assert_anomaly_scores_match_production` : échoue si un score porte sur
    une journée qui n'existe plus, ou si la quantité a changé depuis la
    notation (score périmé).
- **Ordre du pipeline.** Le DAG Airflow a maintenant 7 tâches :
  `dbt_run` et `dbt_test` excluent `stg_anomaly_scores+`, puis la nouvelle
  tâche `dbt_build_anomaly_review` lance `dbt build --select
  stg_anomaly_scores+` après `score_anomalies`. `make dbt-build` et le job
  CI `dbt` suivent le même ordre.
- **Tableau de bord** : les deux marts entrent dans la liste blanche.
  Nouvelle section avec une courbe (taux du jour et taux sur 7 jours, en %),
  un indicateur « journées-machines signalées » et le tableau des journées
  signalées, les plus éloignées de la référence en premier.

## Pourquoi

- **Garder la règle « marts seulement ».** Le tableau de bord n'a toujours
  qu'une porte d'entrée : la liste `MART_QUERIES`, testée. Les scores
  passent par dbt comme les rejets la veille.
- **Séparer les faits et les signaux.** Les scores restent dans leur propre
  mart ; ils ne sont pas ajoutés comme colonne à `mart_production_daily`.
  L'ADR 0003 dit pourquoi : un score est un candidat à vérifier, pas un fait.
- **Taux pondéré.** La moyenne des taux journaliers donnerait autant de
  poids à un jour avec 2 contrôles qu'à un jour avec 200. On additionne
  défauts et contrôles, puis on divise.
- **Fenêtre `RANGE` et non `ROWS`.** `range between interval '6 days'
  preceding and current row` compte des jours du calendrier : si un jour
  manque, la fenêtre ne va pas chercher un jour plus ancien pour faire
  7 lignes, ce que ferait `rows between 6 preceding`.
- **Casser la boucle.** Le scoring lit `mart_production_daily` et le mart
  de revue lit les scores. Sans exclusion, le premier `dbt test` vérifierait
  des scores de la veille et pourrait échouer avant que le scoring ait pu
  les rafraîchir. D'où deux passages de dbt.

## Vérifications faites dans la session

- PostgreSQL 16 local. `dbt build` complet : **87 nœuds réussis** (72 avant
  ce jour). Après `scripts/score_anomalies.py`, `dbt build --select
  stg_anomaly_scores+` : 8 nœuds réussis.
- Test du test : en ajoutant 1 à un `total_quantity` dans
  `raw.anomaly_scores`, `assert_anomaly_scores_match_production` échoue
  (1 ligne) ; après une nouvelle notation, il repasse.
- Contenu sur l'échantillon (3 jours, 5 machines) : taux du jour 4,71 %,
  2,44 % puis 11,11 % ; taux sur 7 jours 4,71 %, 3,59 % puis 6,05 %.
  5 journées-machines sur 15 signalées par la référence statistique,
  aucune par IsolationForest (ignoré : 15 lignes, minimum 20).
- `airflow dags test factoryflow_pipeline 2026-12-05` avec Airflow 3.4.0 :
  les 7 tâches réussies, dans l'ordre attendu, en 15,5 s.
- `pytest` : 42 réussis, 2 ignorés dans l'environnement principal ;
  6 réussis pour `tests/test_airflow_dag.py` dans l'environnement Airflow.
  Le test AppTest « marts construits » vérifie 6 tableaux et l'indicateur
  des journées signalées.
- `build_data_dictionary.py --check` à jour (21 relations) ; Ruff sans
  erreur ; les 3 diagrammes Mermaid de `docs/architecture.md` rendus avec
  `mmdc` sans erreur ; capture prise avec Playwright.

## Limites

- **La référence statistique est très instable sur l'échantillon.** Chaque
  machine n'a que 3 jours : la moyenne « sans le jour testé » repose sur
  2 valeurs, l'écart-type est petit et le z-score monte à 17,96. Les
  5 signalements montrent la mécanique, pas de vraies anomalies.
- **3 jours seulement** : le taux sur 7 jours couvre les jours disponibles ;
  la page le dit sous la courbe.
- **L'axe du graphique affiche des heures** entre deux jours (rendu par
  défaut de `st.line_chart` sur des dates) ; à améliorer.
- **Le mart de revue est vide tant que le scoring n'a pas tourné** ; la page
  affiche alors un message au lieu du tableau.
- Projet de portfolio sur données synthétiques : les taux décrivent
  l'échantillon généré, pas une usine réelle.

## Sources

- PostgreSQL 16, fonctions de fenêtre et clause de cadre (`RANGE … offset
  PRECEDING`) : <https://www.postgresql.org/docs/16/sql-expressions.html#SYNTAX-WINDOW-FUNCTIONS>
  et <https://www.postgresql.org/docs/16/functions-window.html>
- dbt, opérateurs de graphe (`+` des descendants) :
  <https://docs.getdbt.com/reference/node-selection/graph-operators>
- dbt, syntaxe de sélection (`--select`, `--exclude`) :
  <https://docs.getdbt.com/reference/node-selection/syntax>
- Streamlit `st.line_chart` :
  <https://docs.streamlit.io/develop/api-reference/charts/st.line_chart>
- Décision de garder les scores à part : [ADR 0003](../decisions/0003-statistical-baseline-before-isolation-forest.md)
