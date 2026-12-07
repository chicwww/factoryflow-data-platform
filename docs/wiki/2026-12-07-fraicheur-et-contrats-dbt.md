# Fraîcheur des sources et contrats des marts dans dbt

Jour 18 de la feuille de route (fait le 2026-12-07). Qualité des données.

## Ce qui a été construit

- **Seuils de fraîcheur sur les sources** (`dbt/models/staging/_factoryflow__sources.yml`).
  Au niveau de la source `raw` : `loaded_at_field: ingested_at`,
  avertissement après 26 h, erreur après 48 h. Les règles par table :
  - `production_events`, `quality_checks`, `maintenance_events` : la règle
    commune ;
  - `anomaly_scores` : même seuil, mesuré sur `scored_at` (la table n'a pas
    de colonne `ingested_at`) ;
  - `machines` et `quarantine` : `freshness: null`, donc pas de contrôle.
    Le référentiel des machines est chargé une fois, et une quarantaine
    vide est le cas normal.
- **`dbt source freshness` dans la CI et dans `make dbt-build`**, en deux
  temps : les tables brutes juste après l'ingestion, puis
  `raw.anomaly_scores` juste après la notation.
- **Un contrat sur chacun des 7 marts** (`dbt/models/marts/_factoryflow__marts_models.yml`) :
  `contract: {enforced: true}`, un `data_type` pour chaque colonne (pris
  dans `catalog.json`, donc les types réels de PostgreSQL), une clé
  primaire, et une contrainte `check` qui borne les taux entre 0 et 1 sur
  `mart_production_daily` (`defect_rate`) et `mart_ingestion_health`
  (`rejection_rate`).
- **`tests/test_dbt_contracts.py`** (5 tests, sans base de données) :
  chaque fichier `mart_*.sql` est décrit dans le YAML, chaque mart impose
  son contrat avec des colonnes typées et une clé primaire sur des colonnes
  existantes, les seuils de fraîcheur valent 26 h et 48 h, seules
  `machines` et `quarantine` sont exclues.

## Pourquoi

- **Les tests dbt arrivent trop tard.** Un test `unique` ou `not_null`
  s'exécute après la construction de la table : la table fautive est déjà
  en place quand le test échoue. Avec un contrat, dbt crée la table avec
  ses types et ses contraintes, puis y insère le résultat : si une ligne
  viole une contrainte, l'insertion échoue et **l'ancienne table reste en
  place**. Le tableau de bord ne lit jamais une table non conforme.
- **Les marts sont l'interface du tableau de bord.** `dashboard_data.py`
  lit les marts par leur nom et leurs colonnes. Un contrat rend cette
  interface explicite : changer un type ou renommer une colonne casse le
  build au lieu de casser l'affichage.
- **La fraîcheur répond à une autre question.** Les tests disent si les
  données sont justes ; la fraîcheur dit si elles sont récentes. Un
  pipeline peut être vert tous les jours en servant des données d'il y a
  une semaine si l'ingestion ne reçoit plus rien.
- **26 h, comme le tableau de bord.** La section « Santé de l'ingestion »
  (jour 15) marque une table « en retard » au-delà de 26 h : un lot par jour
  plus une marge. dbt utilise le même seuil pour l'avertissement ; l'erreur
  à 48 h correspond à deux lots quotidiens manqués.

## Vérifications faites dans la session

- PostgreSQL 16 local, dbt-core 1.11.17, dbt-postgres 1.11.0.
  `make dbt-build` depuis une base vide : fraîcheur réussie (3 tables), 87
  nœuds réussis, fraîcheur des scores réussie, puis 8 nœuds réussis. Aucun
  avertissement de dépréciation affiché.
- **Code de sortie de `dbt source freshness`, mesuré** en vieillissant
  `ingested_at` de `raw.production_events` :
  - 30 h → `WARN`, code de sortie 0 (la CI continue) ;
  - 50 h → `ERROR STALE`, code de sortie 1 (la CI s'arrête).
- **Table vide** : lancé juste après l'ingestion, le contrôle de
  `raw.anomaly_scores` sort `ERROR STALE`, car la table est encore vide.
  C'est la raison des deux étapes séparées.
- **Contrat, test du test** :
  - `event_count::integer` dans `mart_production_daily` → échec
    « This model has an enforced contract that failed », `event_count`
    `INTEGER` au lieu de `LONGINTEGER` (bigint) ;
  - `defect_rate + 1` → échec « violates check constraint » ; après
    l'échec, la table en place a toujours ses 15 lignes et un taux maximal
    de 0,1765.
- 9 contraintes créées dans PostgreSQL (7 clés primaires, 2 `check`), lues
  dans `pg_constraint`. Un second `dbt build` sur la même base réussit.
- `pytest` : 55 réussis, 2 ignorés (Airflow absent de l'environnement
  principal ; un test de notation couvert par le suivant). Ruff sans
  erreur ; `build_data_dictionary.py --check` à jour (21 relations).

## Limites

- **Le DAG Airflow ne lance pas encore `dbt source freshness`** ; seuls la
  CI et le Makefile le font. À ajouter avec la commande `make demo`
  (jour 19) ou en tâche reportée.
- **Les contraintes gardent le nom de la table temporaire**
  (`mart_production_daily__dbt_tmp_pkey`), car dbt les crée avant de
  renommer la table. Sans effet sur leur fonctionnement.
- **Les vues de staging et intermédiaires n'ont pas de contrat.** dbt
  accepte un contrat sur une vue (noms et types), mais pas de contraintes ;
  le choix a été de commencer par l'interface lue par le tableau de bord.
- Les tests `unique` et `not_null` sur les clés sont conservés, même s'ils
  doublent la clé primaire : ils apparaissent dans les résultats de
  `dbt build` et dans la documentation.
- La limite exacte (26 h pile) n'a pas été testée côté dbt : à confirmer.
- Données synthétiques : la fraîcheur mesure l'heure du chargement local,
  pas l'activité d'une usine réelle.

## Sources

- dbt, configuration `freshness` (sous `config:`, `loaded_at_field`,
  `freshness: null`) : <https://docs.getdbt.com/reference/resource-configs/freshness>
- dbt, passage à 1.10 (propriétés déplacées sous `config:`) :
  <https://docs.getdbt.com/docs/dbt-versions/dbt-upgrade/upgrading-to-v1.10>
- dbt, commande `dbt source` : <https://docs.getdbt.com/reference/commands/source>
- dbt, `contract` (colonnes typées, matérialisations acceptées) :
  <https://docs.getdbt.com/reference/resource-configs/contract>
- dbt, `constraints` (types de contraintes, comportement sur PostgreSQL) :
  <https://docs.getdbt.com/reference/resource-properties/constraints>
- dbt, contrats de modèles : <https://docs.getdbt.com/docs/mesh/govern/model-contracts>
- Seuil de 26 h du tableau de bord : [page du jour 15](2026-12-04-fraicheur-volumes-rejets.md)
