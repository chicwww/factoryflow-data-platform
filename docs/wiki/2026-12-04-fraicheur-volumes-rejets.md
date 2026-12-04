# Fraîcheur, volumes et rejets dans le tableau de bord

Jour 15 de la feuille de route (fait le 2026-12-04). Suite de la phase 6.

![Section « Fraîcheur, volumes et rejets », sur l'échantillon synthétique](../img/dashboard-ingestion-health.png)

## Ce qui a été construit

- **`raw.quarantine` devient une source dbt** (`_factoryflow__sources.yml`),
  avec des tests : `id` unique et non nul, `reason` non nul, `table_name`
  limité aux quatre tables brutes.
- **`stg_quarantine`** (vue) : une ligne par ligne rejetée, sans la colonne
  `raw_data` (JSONB) dont le tableau de bord n'a pas besoin.
- **`mart_ingestion_health`** (table) : une ligne par table brute avec
  `loaded_row_count`, `quarantined_row_count`, `rejection_rate`
  (= rejetées ÷ (chargées + rejetées), `null` si la table n'a rien reçu),
  `last_loaded_at` et `last_quarantined_at`.
- **`mart_quarantine_reasons`** (table) : une ligne par table et par motif
  de rejet.
- **Test singulier** `assert_ingestion_health_is_consistent.sql` : le taux
  reste entre 0 et 1, et les deux marts donnent le même total de rejets.
- **Tableau de bord** : les deux marts entrent dans la liste blanche
  `MART_QUERIES`. Nouvelle section avec deux indicateurs (lignes chargées,
  lignes en quarantaine), le tableau par table enrichi de `age_hours` et
  `freshness`, puis le détail par motif. Un `st.warning` liste les tables
  vides ou en retard.
- **`freshness_status`** : « à jour », « en retard » (plus de 26 h depuis le
  dernier chargement) ou « vide ».
- Dictionnaire de données régénéré (17 relations au lieu de 13) et diagramme
  de flux de `docs/architecture.md` mis à jour (`quarantine → staging`).

## Pourquoi

- **Rester sur les marts.** Au jour 13, la règle « le tableau de bord ne lit
  que les marts » avait été posée et testée. Lire `raw.quarantine`
  directement l'aurait cassée. Passer par dbt garde un seul endroit où les
  chiffres sont calculés et testés, et les rejets apparaissent dans le
  dictionnaire de données et le lignage dbt.
- **Taux de rejet sur le total reçu.** Diviser par les seules lignes chargées
  surestimerait le taux. Le dénominateur est « ce que la table a reçu »,
  c'est-à-dire chargées + rejetées.
- **Seuil de 26 heures.** Le DAG Airflow tourne `@daily` ; au-delà de 24 h
  plus une marge de 2 h, au moins une exécution a été manquée. C'est une
  constante (`MAX_DATA_AGE`) facile à changer.
- **Dates avec fuseau.** `ingested_at` est un `TIMESTAMPTZ` ; la page compare
  avec `datetime.now(UTC)`. Comparer une date avec fuseau et une date sans
  fuseau lève une erreur en Python, et un calcul « à la main » pourrait être
  décalé d'une ou deux heures.

## Vérifications faites dans la session

- PostgreSQL 16 local, base `factoryflow_test` : ingestion de l'échantillon
  (290 événements chargés, 10 rejetés ; 250 contrôles chargés, 9 rejetés),
  puis `dbt build` : **72 nœuds réussis** (57 avant ce jour).
- Contenu de `mart_quarantine_reasons` sur l'échantillon : 9 horodatages
  invalides et 1 quantité impossible pour `production_events`, 9 contrôles
  dont l'événement est inconnu pour `quality_checks`.
- `python scripts/build_data_dictionary.py --check` : à jour (17 relations).
- `pytest` : 39 réussis, 2 ignorés (Airflow non installé dans cet
  environnement ; test de scoring « sans marts » alors que les marts
  existent). Le test AppTest « marts construits » a tourné et vérifie
  5 tableaux et un nombre de rejets non nul.
- Ruff (`check` et `format --check`) sans erreur ; diagramme Mermaid rendu
  avec `mmdc` sans erreur.
- Capture prise avec Playwright sur la page lancée par `streamlit run`.

## Limites

- **Les doublons ne sont pas comptés.** L'ingestion les écarte avec
  `ON CONFLICT DO NOTHING` et ne les enregistre nulle part (5 doublons sur
  l'échantillon d'après la sortie du script d'ingestion). Les compter
  demanderait une table de journal des lots : noté pour plus tard.
- **La fraîcheur est celle du chargement**, pas celle des événements métier
  (les données synthétiques sont datées de janvier 2026). Les tests de
  fraîcheur des sources dbt sont prévus au jour 18.
- **Sur l'échantillon, tout est chargé dans la même seconde** : la colonne
  `age_hours` vaut 0 et l'état « en retard » n'apparaît que dans les tests
  unitaires.
- Projet de portfolio sur données synthétiques : les taux affichés décrivent
  l'échantillon généré, pas une usine réelle.

## Sources

- dbt, « Add sources to your DAG » : <https://docs.getdbt.com/docs/build/sources>
- dbt, fonction `source()` : <https://docs.getdbt.com/reference/dbt-jinja-functions/source>
- dbt, tests de données (génériques et singuliers) : <https://docs.getdbt.com/docs/build/data-tests>
- dbt, propriétés des sources : <https://docs.getdbt.com/reference/source-properties>
- Streamlit `st.metric`, `st.dataframe`, `st.warning` : documentation de la
  version 1.67.0 déjà citée au jour 13
  (<https://docs.streamlit.io/develop/api-reference>).
