# Jour 30 (2026-12-19) : couche bronze, ingestion brute en Parquet

## Ce qui a été construit

- `src/lakehouse/bronze.py` :
  - `CSV_OPTIONS` : lecture avec en-tête, séparateur `;`, encodage UTF-8,
    guillemets `"`, **sans** inférence de type (`inferSchema=false`) et en
    mode `FAILFAST` ;
  - `read_raw_csv` : lit un CSV, toutes les colonnes en chaînes ; les options
    peuvent être surchargées (par exemple `encoding=ISO-8859-1`) ;
  - `ingest_file` : écrit un fichier dans `<lac>/bronze/<table>/annee=<année>/`
    en Parquet, avec l'écrasement **dynamique** des partitions, et renvoie un
    `IngestResult` (table, année, lignes, colonnes, fichier source) ;
  - `ingest_all` : boucle sur les années et les tables ;
  - `BronzeIngestError` : erreur qui nomme le fichier, la table et l'année,
    avec l'erreur Spark d'origine en cause (`__cause__`).
- `scripts/ingest_bronze.py` et `make bronze` : une ligne `OK` (lignes,
  colonnes, durée) ou `ÉCHEC` par fichier, code de sortie 1 si au moins un
  fichier n'a pas pu être chargé. Options `--years`, `--tables`, `--encoding`,
  `--raw`, `--lake`.
- `tests/test_bronze.py` (11 tests) et `tests/test_ingest_script.py` (1 test),
  sur de petits fichiers synthétiques écrits pendant le test.

## Pourquoi ces choix

- **Tout en texte.** La couche bronze est une copie fidèle. Avec l'inférence
  de type, Spark lirait le code commune `01001` comme l'entier `1001` et
  perdrait le zéro ; `2A` (Corse-du-Sud) ferait échouer ou basculer la
  colonne. Le typage est fait une fois, de façon explicite et testée, dans la
  couche argent (jour 32).
- **FAILFAST plutôt que PERMISSIVE.** En mode `PERMISSIVE` (défaut de Spark),
  une ligne qui a trop peu de champs est complétée par des valeurs nulles sans
  rien signaler. Pour une couche brute, on préfère s'arrêter et savoir quel
  fichier pose problème. La mise en quarantaine ligne par ligne est prévue
  dans la couche argent (jour 34).
- **Partition par année et écrasement dynamique.** Chaque année est publiée
  séparément ; recharger 2025 ne doit pas effacer 2019 à 2024. En mode
  statique (défaut), `mode("overwrite")` remplace toute la table.
- **Noms de colonnes d'origine.** Aucun renommage en bronze : si un fichier
  change de nom de colonne d'une année à l'autre, on le verra en comparant les
  partitions, et l'harmonisation sera faite en argent.

## Vérifications faites

- 65 tests réussis sur le poste automatisé (Java 21, Python 3.13,
  PySpark 4.3.0), dont les 12 nouveaux ; Ruff sans erreur.
- Chaque test important a été vu en échec en retirant ce qu'il protège :
  - `inferSchema` passé à `true` : `test_every_column_stays_a_string_and_keeps_leading_zeros` échoue ;
  - `FAILFAST` remplacé par `PERMISSIVE` : le test de la ligne mal formée échoue ;
  - option `partitionOverwriteMode` retirée : le test « réingérer une année
    garde les autres » échoue, **et** le test de la ligne mal formée aussi.
    Ce second échec est un vrai résultat : en mode statique, Spark efface
    l'ancienne table avant de découvrir l'erreur, donc un fichier mal formé
    fait perdre les données déjà chargées. En mode dynamique, l'ancienne
    partition reste intacte (vérifié par le test).
- `make bronze` lancé sans données : 28 lignes `ÉCHEC … fichier source absent`
  et code de sortie 1, comme prévu (les fichiers BAAC ne sont pas
  téléchargeables depuis l'environnement automatisé).
- Mesure sur un fichier **synthétique** de 125 000 lignes et 8 colonnes
  (6,8 Mo, forme proche d'un fichier `usagers`) : 3,9 s puis 4,1 s pour la
  ligne `OK` (démarrage de Spark non compris), sur 2 cœurs ; 1,9 Mo de
  Parquet en sortie. Une seule mesure par essai, pas de médiane ; à refaire
  sur les vrais fichiers.

## Sources

- Options de lecture CSV (`sep`, `encoding`, `header`, `inferSchema`,
  `quote`, `mode`) et leurs valeurs par défaut : documentation Spark 4.3.0,
  « CSV Files »,
  https://spark.apache.org/docs/4.3.0/sql-data-sources-csv.html (consultée le
  2026-12-19 ; la page `latest` désigne aussi la 4.3.0).
- Écrasement dynamique : texte de `spark.sql.sources.partitionOverwriteMode`
  lu dans Spark 4.3.0 lui-même (`SET -v`) : par défaut `STATIC` ; en mode
  dynamique, Spark « only overwrite those partitions that have data written
  into it at runtime » ; peut aussi se passer comme option d'écriture
  `partitionOverwriteMode`, prioritaire sur le réglage de session.
- Fichiers BAAC : la page data.gouv.fr du jeu de données et la description
  officielle des bases (ONISR, octobre 2024, années 2005 à 2023) disent
  seulement « au format csv », sans préciser séparateur ni encodage :
  https://www.onisr.securite-routiere.gouv.fr/sites/default/files/2024-10/Description%20des%20bases%20de%20donn%C3%A9es%20annuelles.pdf

## Limites

- Séparateur `;`, encodage UTF-8 et absence de lignes sur plusieurs lignes
  (`multiLine=false`) sont des hypothèses **à confirmer** sur les vrais
  fichiers. L'option `--encoding` permet de corriger un fichier sans changer
  le code, mais elle s'applique à tous les fichiers d'un même lancement.
- Pas encore de colonnes de traçabilité (date d'ingestion, fichier source) :
  prévu au jour 31.
- `IngestResult.rows` compte les lignes lues dans le CSV, pas celles relues
  dans le Parquet ; une comparaison entre les deux serait un contrôle de plus.
- Le fichier est lu deux fois (écriture puis comptage). Acceptable pour des
  fichiers de quelques Mo ; à revoir si les volumes grandissent.
