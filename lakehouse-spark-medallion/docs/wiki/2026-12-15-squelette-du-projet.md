# Jour 26 (2026-12-15) : squelette du lakehouse médaillon

## Ce qui a été construit

- Un sous-projet Python autonome `lakehouse-spark-medallion/` : `pyproject.toml`,
  dépendances épinglées (`requirements.txt`), licence MIT, `.gitignore` qui
  exclut les données générées et les fichiers de Spark (`spark-warehouse/`,
  `metastore_db/`, `derby.log`).
- Le module `src/lakehouse/layers.py` : la liste ordonnée des couches
  (`bronze`, `silver`, `gold`), le chemin d'une table (`<racine>/<couche>/<table>`)
  et la couche suivante dans le flux. Un nom de couche inconnu ou un nom de
  table qui n'est pas en snake_case (par exemple `../secret`) lève une erreur.
- 12 tests pytest (`tests/test_layers.py`), sans Spark, donc instantanés.
- Un `Makefile` : `setup`, `test`, `lint`, `format`, `clean`, `help`.
- Un README : problème, architecture prévue (diagramme Mermaid), versions,
  limites, procédure d'extraction en dépôt autonome.

## Vérifié dans la session

- `make test` depuis un dossier sans `.venv` : 12 tests réussis.
- `make lint` : Ruff sans erreur, code déjà formaté.
- `make clean` supprime un fichier de `data/` et garde `data/.gitkeep`.
- Une session Spark locale démarre : `spark 4.3.0`, `spark.range(5).count() == 5`,
  avec OpenJDK 21. Ce contrôle n'est pas encore un test versionné : le test de
  fumée Spark est prévu au jour 29.
- `git subtree split --prefix=lakehouse-spark-medallion` produit une branche
  qui contient uniquement les fichiers du sous-projet et ses deux commits ;
  la branche de vérification a été supprimée ensuite.

## Pourquoi un sous-dossier et pas un dépôt

La feuille de route prévoit un dépôt `chicwww/lakehouse-spark-medallion`.
La tâche planifiée n'a pas le droit de créer un dépôt ni d'en rattacher un
nouveau (refus de l'API GitHub). Plutôt que d'attendre, le projet démarre dans
un dossier autonome de FactoryFlow, sans dépendance vers le reste du dépôt,
pour pouvoir l'extraire avec son historique. **Action à faire par Francisca** :
créer le dépôt public vide, puis suivre la section « Extraire ce dossier »
du README du sous-projet, et rattacher le nouveau dépôt à la tâche planifiée.

## Choix des versions

- **PySpark 4.3.0** : dernière version listée par `pip index versions pyspark`
  le 2026-12-15. Apache Spark 4.3.0 a été annoncé le 30 octobre 2026
  (article secondaire ci-dessous ; l'annonce officielle n'a pas été lue).
- **Delta Lake** (pas encore installé, prévu au jour 36) : les notes de version
  de Delta 4.5.0 indiquent « built for Apache Spark 4.3.0, Apache Spark 4.2.0,
  and Apache Spark 4.1.0 », avec « Java 17+, Scala 2.13 » et
  `pyspark>=4.1.0,<=4.3.0`. PySpark 4.3.0 reste donc compatible.
  Attention : le tableau de compatibilité de docs.delta.io s'arrête à Delta
  4.3.x (Spark 4.0 et 4.1) et n'était pas encore à jour le jour de la lecture.
- **Java** : Delta 4.5.0 demande Java 17 ou plus ; la session a OpenJDK 21.
  La version minimale de Java exigée par Spark 4.3 lui-même reste
  **à confirmer** sur la documentation officielle de Spark.

## Sources

- [Notes de version Delta Lake 4.5.0 (copie newreleases.io des releases GitHub)](https://newreleases.io/project/github/delta-io/delta/release/v4.5.0)
- [Tableau de compatibilité Delta Lake et Spark](https://docs.delta.io/releases/)
- [Annonce d'Apache Spark 4.3.0 (letsdatascience.com, article secondaire)](https://letsdatascience.com/news/apache-spark-project-releases-version-430-978a19cf)
- [PySpark sur PyPI](https://pypi.org/project/pyspark/)

## Limites

- Aucune donnée, aucun job Spark versionné : le squelette prépare le terrain.
- Les tests du sous-projet ne tournent pas dans la CI de FactoryFlow ; une CI
  dédiée est prévue au jour 46.
- Le jeu de données reste à choisir (ADR du jour 27).
