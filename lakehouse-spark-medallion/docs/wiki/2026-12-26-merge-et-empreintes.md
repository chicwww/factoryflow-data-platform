# Jour 37 (2026-12-26) : MERGE incrémental en Delta et contrôle des empreintes bronze

## Ce qui a été construit

### Contrôle des empreintes (reporté des jours 34 et 36)

- `src/lakehouse/hashcheck.py` :
  - `bronze_hashes(spark, lake, tables)` lit dans `bronze/<table>` (Parquet)
    les couples distincts `_source_file`, `_source_sha1` gardés depuis le jour 31 ;
  - `compare_hashes(observés, manifeste)` rend un `HashReport` avec quatre listes :
    fichiers vérifiés, écarts, fichiers sans empreinte publiée, fichiers du
    manifeste pas encore chargés.
- Trois sortes d'écart, chacune une erreur :
  - `empreinte_differente` : le fichier chargé n'est pas celui du manifeste ;
  - `plusieurs_empreintes` : un même fichier a deux empreintes dans bronze ;
  - `hors_manifeste` : un fichier chargé absent du manifeste.
- Une empreinte vide dans le manifeste (2024 et usagers 2022, relevé du 2026-12-17)
  n'est pas une erreur : le fichier est compté « sans empreinte publiée ».
- `scripts/check_bronze_hashes.py` et `make check-hashes` : affiche le bilan,
  code de sortie 1 s'il y a un écart.

### MERGE incrémental

- `src/lakehouse/merge.py`, fonction `merge_into(spark, lot, chemin, clés)` :
  - rapproche le lot et la table sur `annee` puis sur la clé métier
    (`match_condition`) ;
  - met à jour une ligne trouvée **seulement si** une colonne métier a changé
    (`changed_condition`, avec l'opérateur `<=>` pour lequel NULL est égal à NULL) ;
  - insère les clés nouvelles ;
  - ne supprime rien : une ligne de la table absente du lot reste en place ;
  - refuse avant l'écriture un lot qui a une clé vide ou une clé en double
    dans la même année (`check_batch_keys`) ;
  - rend un `MergeResult` (insérées, mises à jour, laissées telles quelles,
    version) à partir des métriques de la dernière entrée de l'historique
    Delta (`numTargetRowsInserted`, `numTargetRowsUpdated`).
- Les colonnes de traçabilité ne sont pas comparées : une ligne identique
  garde son `_ingested_at` et son `_source_file` d'origine.

## Pourquoi

- **Empreintes** : le téléchargement vérifiait déjà le SHA-1 publié par
  data.gouv.fr. Mais un fichier remplacé à la main dans `data/raw` après le
  téléchargement pouvait être chargé en bronze sans qu'on le voie. La
  traçabilité ligne par ligne permet maintenant de le détecter après coup.
- **MERGE** : `write_years` (jour 36) remplace une année entière. Quand un
  producteur republie un fichier corrigé, MERGE ne réécrit que les lignes
  qui ont changé, et l'historique Delta dit combien. La condition « une
  colonne a changé » évite de compter (et de réécrire logiquement) des lignes
  identiques comme mises à jour.
- **Ne rien supprimer** : un lot partiel (une seule table, quelques lignes)
  ne doit jamais effacer le reste. La suppression reste le travail du
  remplacement complet d'une année.

## Vérifications

- Tests : `tests/test_hashcheck.py` (9 tests, dont un fichier modifié à la
  main puis rechargé et le script avec un code de sortie 1 puis 0) et
  `tests/test_merge.py` (8 tests : condition, colonnes comparées, lot refusé,
  création, mise à jour avec insertion, NULL contre NULL, même clé dans une
  autre année, table intacte après un lot refusé).
- **CI n° 55 verte (6 jobs) : 133 tests réussis dans le conteneur
  `lakehouse-docker`** (116 la veille, 17 nouveaux), en 185 s.
- Dans l'environnement de la tâche, Maven Central est toujours inaccessible :
  les tests qui n'utilisent pas Delta ont été lancés localement avec une
  session Spark sans Delta (9 tests de `test_hashcheck.py` et 3 de
  `test_merge.py` réussis), les tests Delta seulement par la CI.
- Erreur provoquée en local : sans la branche « plusieurs empreintes », le
  test correspondant échoue. Aucune erreur n'a été provoquée sur le code
  Delta (impossible à exécuter localement).
- Ruff sans erreur.

## Sources

- Documentation Delta Lake, « Table deletes, updates, and merges » :
  https://docs.delta.io/2.3.0/delta-update.html (un seul rapprochement par
  ligne cible, ligne cible laissée telle quelle si aucune condition
  `whenMatched` n'est vraie). Page d'une ancienne version ouverte faute de
  mieux ; l'API a été relue dans les docstrings du paquet `delta-spark` 4.5.0
  installé (`DeltaTable.merge`, `whenMatchedUpdateAll(condition=...)`,
  `execute()`).
- Databricks, « Upsert into a Delta Lake table using merge » :
  https://docs.databricks.com/aws/en/delta/merge (« Only a single row from
  the source table can match a given row in the target table »).
- Noms des métriques de l'historique (`numTargetRowsInserted`,
  `numTargetRowsUpdated`) : non trouvés sur ces deux pages ; leur valeur est
  vérifiée par les tests de la CI, page de doc à confirmer.

## Limites

- `merge_into` n'est pas encore branché dans `build_silver` ni dans
  `make silver` : la couche argent est toujours reconstruite par année.
- Les lignes supprimées par le producteur dans un fichier republié ne sont
  pas retirées par MERGE (choix assumé, voir plus haut).
- Le contrôle des empreintes lit toute la couche bronze ; non mesuré sur les
  vrais fichiers, toujours **à télécharger par Francisca**.
- Les fichiers sans empreinte publiée (2024, usagers 2022) ne peuvent pas
  être vérifiés.
- Pas de `VACUUM` : prévu au jour 38 avec l'historique et le time travel.
