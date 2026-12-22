# Jour 33 (2026-12-22) : couche argent, dédoublonnage

## Ce qui a été construit

- `src/lakehouse/dedup.py` : une seule ligne par clé métier dans la couche
  argent.
  - `deduplicate(df, keys)` : pour chaque clé, garde la ligne ingérée le plus
    récemment (`_ingested_at` décroissant, puis `_source_file`, puis le
    contenu des colonnes pour départager deux lignes du même instant). Le
    rang est donné par `row_number()` sur une fenêtre `partitionBy(clé)`.
  - `duplicate_report(df, keys)` : bilan `DedupReport` avec
    `exact_duplicates` (toutes les colonnes métier identiques),
    `key_conflicts` (même clé, contenu différent), `null_keys` (une colonne
    de clé vide) et `rows_out`.
  - Les colonnes de traçabilité (`_ingested_at`, `_source_file`,
    `_source_sha1`) ne sont pas comparées : deux lignes qui ne diffèrent que
    par elles sont des doublons exacts.
  - Une ligne à clé vide n'est pas dédoublonnée : elle passe telle quelle et
    elle est comptée. La quarantaine (jour 34) décidera de son sort.
- `silver.py` : `build_silver` applique le dédoublonnage **après** le typage
  et le nettoyage, avec la clé de `TABLE_KEYS` en noms argent
  (`silver_keys`). `SilverResult` porte maintenant le bilan `duplicates`.
- `make silver` affiche une ligne « doublons retirés : n exact(s),
  n conflit(s) de clé ; n ligne(s) à clé vide » quand il y en a.

Clés utilisées (ADR 0001, `source.py`) :

| table | clé |
|---|---|
| `caracteristiques` | `num_acc` |
| `lieux` | `num_acc` |
| `vehicules` | `num_acc`, `id_vehicule` |
| `usagers` | `num_acc`, `id_vehicule`, `id_usager` |

## Pourquoi

- Un doublon fausse tous les agrégats de la couche or (nombre d'accidents,
  de victimes). Il faut le retirer une fois, au bon endroit.
- **Après le nettoyage** : « RUE DES ARÈNES » et « RUE DES ARÈNES » avec
  des espaces autour sont la même valeur une fois le texte nettoyé. Le test
  `test_build_silver_removes_duplicates_and_reports_them` le vérifie.
- **Deux compteurs séparés** : un doublon exact ne fait rien perdre ; un
  conflit de clé veut dire que la source a publié deux versions d'un même
  accident. Ce second chiffre doit être surveillé, pas seulement corrigé.
- **`row_number` plutôt que `dropDuplicates`** : la docstring de
  `DataFrame.dropDuplicates` (PySpark 4.3.0) dit seulement qu'il « drops
  duplicate rows » en ne considérant que certaines colonnes ; elle ne dit
  pas quelle ligne est gardée. Avec une fenêtre ordonnée, le résultat est le
  même à chaque exécution (test qui inverse l'ordre des lignes et
  repartitionne).
- **Compter avec `distinct().count()`** : `distinct()` traite deux NULL
  comme égaux, alors qu'un comptage distinct sur plusieurs colonnes ignore
  les lignes qui contiennent un NULL. Erreur provoquée : en remplaçant le
  calcul par `count_distinct`, le test des NULL dans les colonnes métier
  échoue.

## Vérifications faites

- 10 tests dans `tests/test_dedup.py`, 2 nouveaux dans `test_silver.py`,
  un contrôle de plus dans `test_silver_script.py` : **99 tests réussis**,
  Ruff sans erreur.
- Erreurs provoquées, chacune vue en échec puis annulée : tri ancien
  d'abord (1 test), `count_distinct` (1), lignes à clé vide perdues (1),
  départage sans le contenu (2), `build_silver` sans dédoublonnage (2).
- Mesure synthétique, `caracteristiques`, 125 000 lignes dont 5 000 doublons
  exacts et 1 250 conflits de clé injectés : bilan exact (5 000, 1 250, 0),
  118 750 lignes écrites ; 11,8 s puis 6,3 s et 4,6 s pour trois
  constructions dans la même session (machine de la tâche planifiée,
  2 cœurs, démarrage de Spark non compris). Le premier passage inclut le
  préchauffage de la JVM. Pas de comparaison propre avec la version sans
  dédoublonnage : à faire au benchmark.

## Sources

- Docstrings de PySpark 4.3.0 installé dans le projet (`DataFrame.dropDuplicates`,
  `functions.row_number`, `functions.count_distinct`), lues avec
  `help()`. Les pages correspondantes de spark.apache.org n'ont pas pu être
  ouvertes depuis la tâche planifiée ce jour-là ; à relire :
  <https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.dropDuplicates.html>.
- Clés des tables : ADR 0001 du sous-projet et description ONISR des bases
  BAAC (voir la page du jour 27).

## Limites

- Existence et nature des doublons dans les vrais fichiers BAAC **à
  confirmer** : les vrais fichiers ne sont toujours pas téléchargés.
- La ligne écartée par un conflit n'est conservée nulle part : elle ira en
  quarantaine au jour 34.
- « La plus récente » veut dire « ingérée le plus récemment », pas « la plus
  juste » : rien dans BAAC ne dit quelle version d'un accident est la bonne.
- Le bilan relit la table plusieurs fois (quatre comptages) : coût non
  mesuré à part, cache possible plus tard.
- Pour `usagers` 2019 et 2020, la présence de `id_usager` dans les fichiers
  est **à confirmer** ; s'il manque, `build_silver` refuse la table (règle du
  jour 32) avant même le dédoublonnage.
- Dédoublonnage en lot seulement. En streaming, Spark propose
  `dropDuplicatesWithinWatermark` ; ce sera le sujet du projet Kafka.
