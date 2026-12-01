# Dictionnaire de données généré depuis dbt

Jour 12 de la feuille de route (fait le 2026-12-01).

## Ce qui a été construit

- Les quatre fichiers YAML de `dbt/models/` décrivent maintenant **chaque
  colonne** des 4 sources (`raw.*`) et des 9 modèles dbt (staging,
  intermediate, marts), et plus seulement les colonnes qui portaient un test.
  Les descriptions ont été écrites en lisant le SQL de chaque modèle et le
  générateur de données (valeurs possibles de `machine_type`, `shift`,
  `defect_type`, `maintenance_type`).
- `src/factoryflow/data_dictionary.py` : trois fonctions courtes.
  - `collect_relations` croise `manifest.json` (ce que disent les YAML) et
    `catalog.json` (ce que PostgreSQL contient vraiment : colonnes, types,
    ordre) ;
  - `find_problems` liste les colonnes sans description et les colonnes
    décrites dans le YAML mais absentes de la base ;
  - `render` écrit le Markdown, regroupé par couche.
- `scripts/build_data_dictionary.py` : écrit `docs/data-dictionary.md`, ou,
  avec `--check`, échoue si le fichier n'est plus à jour.
- `docs/data-dictionary.md` : 13 relations, chaque colonne avec son type réel.
- `tests/test_data_dictionary.py` : 3 tests sur de faux artefacts minuscules
  (ordre des colonnes, détection des oublis, échappement du caractère `|`).
- CI, job `dbt` : après `dbt build`, `dbt docs generate` puis
  `python scripts/build_data_dictionary.py --check`.
- `make data-dictionary` pour régénérer le fichier en local, et un lien
  depuis le README.

## Pourquoi

- Un dictionnaire écrit à la main dérive dès qu'on renomme une colonne. Ici,
  il est **dérivé** des artefacts dbt : la CI casse si une colonne apparaît
  sans description, si une colonne décrite disparaît, ou si le fichier commité
  ne correspond plus au résultat généré.
- Les types viennent de `catalog.json`, donc de la base réelle, et non d'une
  saisie manuelle : `defect_rate` est bien `numeric`, les compteurs sont des
  `bigint` (résultat de `count(*)` dans PostgreSQL).
- Le futur tableau de bord (jour 13) ne lit que les marts : le dictionnaire
  dit précisément ce que veut dire chaque colonne, par exemple que
  `defect_rate` vaut null (et non 0) quand aucun contrôle n'a eu lieu.

## Vérifications faites dans la session

- `dbt build` sur une base vierge : 57 nœuds réussis (PostgreSQL 16 local,
  dbt-core 1.11.17, dbt-postgres 1.11.0).
- `dbt docs generate` puis `build_data_dictionary.py --check` : à jour,
  13 relations, aucune colonne sans description.
- `pytest` : 29 tests réussis, 2 ignorés (les mêmes qu'avant : ils demandent
  des marts construits ou une installation d'Airflow).
- `ruff check` et `ruff format --check` : aucun problème.
- Résultat de la CI GitHub : voir la feuille de route du jour 12.

## Sources

- Commande `dbt docs generate` : <https://docs.getdbt.com/reference/commands/cmd-docs>
- Structure de `catalog.json` : <https://docs.getdbt.com/reference/artifacts/catalog-json>

Remarque : ces pages affichent par défaut la documentation de dbt v2, où
`columns` est décrit comme une liste. Avec dbt-core 1.11.17, épinglé dans ce
projet, le `catalog.json` réellement produit dans la session contient
`columns` sous forme de dictionnaire `{nom: {name, type, index, comment}}`.
Le code suit le format observé ; il faudra l'adapter en cas de passage à dbt v2.

## Limites

- Les descriptions sont en anglais, comme le reste des fichiers dbt ; seuls
  les titres du dictionnaire sont en français.
- `raw.quarantine` et `raw.anomaly_scores` ne sont pas des sources dbt : elles
  n'apparaissent pas dans le dictionnaire. Leur structure est dans le
  diagramme entité-relation de `docs/architecture.md`.
- Le dictionnaire ne donne ni les valeurs nulles réelles, ni les
  distributions : c'est de la documentation de schéma, pas du profilage.
- Les données sont synthétiques (générées par `src/factoryflow/generator.py`).
