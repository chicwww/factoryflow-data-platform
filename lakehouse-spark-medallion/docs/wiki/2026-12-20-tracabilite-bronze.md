# Jour 31 (2026-12-20) : traçabilité de la couche bronze

## Ce qui a été construit

- `src/lakehouse/bronze.py` : trois colonnes ajoutées à chaque ligne bronze,
  après les colonnes d'origine et avant la partition `annee` :

  | colonne | type | contenu |
  |---|---|---|
  | `_ingested_at` | `timestamp` | instant du lancement, en UTC, à la seconde ; le même pour tous les fichiers d'un lot |
  | `_source_file` | `string` | chemin relatif `<année>/<table>.csv`, sans le chemin de la machine |
  | `_source_sha1` | `string` | empreinte SHA-1 du fichier lu, calculée avec `sha1_of` (la même fonction que pour le manifeste et `SHA1SUMS`) |

  Nouvelles fonctions courtes : `source_name`, `check_ingested_at`
  (instant par défaut en UTC, date sans fuseau refusée, autre fuseau converti
  en UTC) et `add_lineage` (refuse une source qui contiendrait déjà une
  colonne réservée). `IngestResult` donne aussi `sha1` et `ingested_at`.
  `ingest_file` et `ingest_all` acceptent `ingested_at` pour les tests et les
  relances.
- `scripts/ingest_bronze.py` (`make bronze`) : calcule l'instant une seule
  fois, l'affiche (`Lot du 2026-12-20T20:24:37+00:00`) et ajoute le début de
  l'empreinte à chaque ligne `OK`.
- 8 nouveaux tests (6 dans `test_bronze.py`, 2 dans `test_ingest_script.py`),
  plus un test existant adapté à l'ordre des colonnes.

## Pourquoi ces choix

- **Préfixe `_`.** Les fichiers BAAC n'ont aucune colonne qui commence par un
  tiret bas ; le préfixe sépare clairement ce qui vient de la source de ce
  que le pipeline ajoute. Une collision est refusée plutôt qu'écrasée.
- **Un instant par lot, pas par ligne.** `current_timestamp()` dans Spark
  aurait donné l'instant d'exécution de la requête, différent pour chaque
  fichier. Avec un instant fixé au lancement et transmis par `F.lit`, on peut
  demander « qu'est-ce qui a été chargé ensemble ? » et rejouer un test avec
  une valeur connue.
- **UTC obligatoire.** Une heure « 21:15 » sans fuseau est ambiguë (Paris
  change d'heure deux fois par an). La session Spark est déjà en UTC
  (`spark.sql.session.timeZone`, jour 29) ; on refuse donc les dates naïves.
- **Empreinte plutôt que date de modification.** Une date de modification
  change si on copie le fichier ; l'empreinte ne change que si le contenu
  change. Elle relie chaque ligne bronze à une entrée de
  `sources/baac-manifest.csv` et permet de savoir si une partition a été
  chargée depuis le fichier attendu.
- **Chemin relatif.** `/home/…/data/raw/2019/lieux.csv` dépend du poste ou du
  conteneur ; `2019/lieux.csv` reste le même partout.
- **Alternative écartée pour l'instant : la colonne cachée `_metadata`.**
  Spark expose pour les sources fichiers une colonne cachée `_metadata`
  (`file_path`, `file_name`, `file_size`, `file_modification_time`), à
  sélectionner explicitement. Elle sera utile quand un seul `read` lira
  plusieurs fichiers ; ici, chaque appel lit un seul fichier dont on connaît
  déjà le nom, et la seule documentation trouvée est celle de Databricks et un
  ticket Apache (voir Sources) : disponibilité exacte dans Spark 4.3 **à
  confirmer**.

## Vérifications faites

- 73 tests réussis (Java 21, Python 3.13, PySpark 4.3.0), dont les 8
  nouveaux ; Ruff sans erreur. Les tests de `test_bronze.py` réussissent
  aussi avec `TZ=UTC` (18 réussis), pas seulement avec `TZ=Europe/Paris`.
- Tests vus en échec en retirant ce qu'ils protègent :
  - sans conversion en UTC : `test_ingestion_instant_is_stored_in_utc` échoue ;
  - chemin absolu au lieu du chemin relatif : le test de traçabilité échoue ;
  - un instant différent pour chaque fichier dans `ingest_all` : 2 tests
    échouent.
- **Piège rencontré et documenté** : la première version des tests comparait
  les `datetime` renvoyés par `collect()`. Ils échouaient d'une heure : PySpark
  rend un `datetime` sans fuseau, converti à l'heure locale du processus
  Python (Europe/Paris sur le poste), alors que la valeur stockée est bien
  20:15 UTC. Les tests comparent maintenant le texte produit par Spark avec
  `date_format(…, "yyyy-MM-dd'T'HH:mm:ssXXX")`, qui utilise le fuseau de la
  session.
- Démonstration sur un fichier **synthétique** de 125 000 lignes (6,7 Mo,
  forme d'un fichier `usagers`) avec `scripts/ingest_bronze.py` : 6,1 s puis
  5,7 s, 1,8 Mo de Parquet ; `_source_sha1` égal à la sortie de `sha1sum` sur
  le même fichier ; schéma relu : `_ingested_at: timestamp`,
  `_source_file: string`, `_source_sha1: string`, `annee: integer`.
  Ces durées ne sont pas comparables à celles du jour 30 (autre machine,
  durée de démarrage du lot comprise) : le surcoût de la traçabilité n'est
  **pas mesuré séparément**.

## Limites

- Toujours pas exécuté sur les vrais fichiers BAAC (téléchargement bloqué
  par le réseau de l'environnement automatisé, **à faire par Francisca**).
- L'empreinte relit le fichier une seconde fois (une lecture pour le
  SHA-1, une pour Spark). Négligeable sur 223 Mo au total, à revoir si les
  fichiers deviennent très gros.
- `_ingested_at` est l'instant du lot, pas celui de l'écriture effective de
  chaque fichier.
- On ne vérifie pas encore que `_source_sha1` correspond à l'empreinte du
  manifeste : ce contrôle pourra faire partie des règles de qualité
  (jour 34).

## Sources

- Documentation Spark 4.3.0, « CSV Files » (options de lecture, vérifiée au
  jour 30) : https://spark.apache.org/docs/4.3.0/sql-data-sources-csv.html
- API PySpark, `pyspark.sql.functions.lit` (4.1.0, dernière page de référence
  trouvée ; le contenu de la page n'a pas pu être lu par l'outil, le
  comportement avec un `datetime` a été vérifié par les tests) :
  https://spark.apache.org/docs/4.1.0/api/python/reference/pyspark.sql/api/pyspark.sql.functions.lit.html
- Colonne cachée `_metadata` (documentation Databricks) :
  https://docs.databricks.com/aws/en/ingestion/file-metadata-column
- Ticket Apache Spark SPARK-43226, « Define extractors for file-constant
  metadata columns » (versions 3.4.0 et 3.5.0) :
  https://issues.apache.org/jira/browse/SPARK-43226
- Données : accidents corporels de la circulation (BAAC), Ministère de
  l'Intérieur et ONISR, data.gouv.fr, Licence Ouverte 2.0 (voir ADR 0001) ;
  les tests utilisent uniquement des fichiers synthétiques.
