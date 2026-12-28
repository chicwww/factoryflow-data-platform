> **Le développement continue dans le dépôt dédié
> [chicwww/lakehouse-spark-medallion](https://github.com/chicwww/lakehouse-spark-medallion)**,
> qui reprend depuis le 28 déc. 2026 tout le travail des jours 26 à 38, avec
> son historique et sa CI. Ce sous-dossier est gardé tel qu'il était au
> jour 38 (27 déc. 2026) ; les nouveautés ne sont publiées que dans le dépôt
> dédié.

# lakehouse-spark-medallion

Projet de portfolio et d'apprentissage en data engineering : un lakehouse
en architecture médaillon (bronze, argent, or) construit avec PySpark, sur
des données ouvertes françaises.

> **Statut (2026-12-27) : squelette, choix des données, téléchargement
> vérifié, Spark en Docker, couche bronze avec traçabilité, couche argent
> typée, nettoyée, contrôlée par des règles de qualité (lignes rejetées en
> quarantaine) et dédoublonnée, écrite en Delta Lake avec MERGE incrémental,
> historique, retour arrière et VACUUM.** La couche or n'est pas encore écrite. Bronze et argent
> sont testés sur des fichiers synthétiques ; ils n'ont pas encore tourné
> sur les vrais fichiers BAAC.
> Ce sous-dossier n'est plus développé.

## Problème

Un fichier CSV public publié chaque mois ne suffit pas pour répondre à des
questions fiables : types incertains, doublons, lignes invalides, aucune
trace de ce qui a été chargé et quand. Le projet construit la chaîne qui
transforme ce fichier brut en tables propres et en indicateurs, de façon
reproductible et testée.

## Architecture prévue

```mermaid
flowchart LR
    src[(Données ouvertes<br/>data.gouv.fr ou INSEE)] --> bronze
    bronze[Bronze<br/>copie brute en Parquet<br/>+ traçabilité] --> silver
    silver[Argent<br/>types, nettoyage,<br/>dédoublonnage, quarantaine] --> gold
    gold[Or<br/>agrégats métier] --> q[Requêtes DuckDB]
```

| Couche | Rôle | Format prévu |
|---|---|---|
| bronze | copie fidèle de la source, avec date d'ingestion et fichier d'origine | Parquet |
| argent (`silver`) | schéma typé, nettoyage, dédoublonnage, lignes rejetées en quarantaine | Delta Lake (depuis le jour 36) |
| or (`gold`) | agrégats prêts à l'usage | Delta Lake |

## Données

[« Bases de données annuelles des accidents corporels de la circulation
routière »](https://www.data.gouv.fr/datasets/bases-de-donnees-annuelles-des-accidents-corporels-de-la-circulation-routiere-annees-de-2005-a-2025),
producteur Ministère de l'Intérieur (fichier BAAC de l'ONISR), publié sur
data.gouv.fr sous [Licence Ouverte 2.0](https://www.data.gouv.fr/pages/legal/licences/etalab-2.0).
Quatre fichiers CSV par an (caractéristiques, lieux, véhicules, usagers),
reliés par `Num_Acc` et `id_vehicule`. Périmètre de départ : 2019 à 2025.
Raisons du choix, options écartées et règles de comparabilité :
[ADR 0001](docs/decisions/0001-jeu-de-donnees-accidents-routiers.md).

Les 28 fichiers (7 années, 4 tables) sont listés dans
[`sources/baac-manifest.csv`](sources/baac-manifest.csv) avec leur URL
statique datée, leur taille et leur empreinte SHA-1 publiées par data.gouv.fr.
`make download` ne garde un fichier que si sa taille et son empreinte
correspondent, ne retélécharge pas un fichier déjà valide, et écrit
`data/raw/SHA1SUMS`, vérifiable avec `cd data/raw && sha1sum -c SHA1SUMS`.
Détails : [page du jour 28](docs/wiki/2026-12-17-telechargement-verifie.md).

## Lancer le projet

Deux façons de lancer le projet.

Avec Docker (seul prérequis : Docker) :

```bash
make docker-smoke  # construit l'image (Java 21, Python 3, PySpark 4.3.0) puis lance le test de fumée et les tests dedans
```

Sur le poste (Python 3.11 ou plus, Java 17 ou plus, exigé par Spark 4) :

```bash
make test      # crée .venv, installe les dépendances épinglées, lance les tests
make smoke     # démarre Spark, agrège un petit DataFrame, écrit et relit du Parquet
make lint      # Ruff
make download  # télécharge les 28 fichiers BAAC (environ 223 Mo) dans data/raw
make bronze    # copie data/raw dans data/lake/bronze en Parquet, partitionné par année
make check-hashes  # compare les empreintes gardées en bronze au manifeste (code 1 si écart)
make silver    # bronze typé, nettoyé, contrôlé et dédoublonné dans data/lake/silver, rejets dans data/lake/quarantine (tables Delta)
make history  # historique Delta des tables argent ; make history ARGS="--compare 0 1" ou ARGS=--vacuum (168 h)
make help      # liste des commandes
```

## Versions

| Outil | Version | Vérifiée le |
|---|---|---|
| PySpark | 4.3.0 | 2026-12-15 |
| delta-spark (Delta Lake) | 4.5.0, archive Java `delta-spark_4.3_2.13` | 2026-12-25 |
| pytest | 9.2.0 | 2026-12-15 |
| Ruff | 0.9.4 | 2026-12-15 (même version que FactoryFlow) |
| Image de base Docker | `eclipse-temurin:21-jre-noble` (Java 21, Ubuntu 24.04) | 2026-12-18 |

Sources et compatibilité avec Delta Lake :
[page de doc du jour](docs/wiki/2026-12-15-squelette-du-projet.md).

## Structure

```text
src/lakehouse/layers.py   chemins des couches, seule règle de rangement des tables
src/lakehouse/source.py   description de la source (tables, clés, années, licence)
src/lakehouse/download.py téléchargement vérifié (taille, SHA-1, écriture atomique)
src/lakehouse/spark.py    session Spark du projet et test de fumée
src/lakehouse/bronze.py   couche bronze : CSV en Parquet, colonnes en texte, traçabilité, partition par année
src/lakehouse/silver.py   couche argent : noms en minuscules, types, -1 en NULL, virgule décimale, date et heure
src/lakehouse/dedup.py    dédoublonnage argent : une ligne par clé, la plus récente, doublons comptés
src/lakehouse/quality.py  règles de qualité (rejet ou alerte) et séparation des lignes en quarantaine
src/lakehouse/merge.py    MERGE incrémental en Delta : met à jour ce qui a changé, insère le nouveau, ne supprime rien
src/lakehouse/history.py  historique Delta : lecture d'une ancienne version, comparaison, RESTORE, VACUUM à 7 jours minimum
src/lakehouse/hashcheck.py contrôle des empreintes _source_sha1 de bronze contre le manifeste
scripts/download_baac.py  commande de téléchargement (make download)
scripts/smoke_spark.py    test de fumée en ligne de commande (make smoke)
scripts/ingest_bronze.py  ingestion bronze en ligne de commande (make bronze)
scripts/build_silver.py   construction de la couche argent (make silver)
scripts/delta_history.py  historique, comparaison de versions et VACUUM des tables argent (make history)
scripts/check_bronze_hashes.py  contrôle des empreintes bronze contre le manifeste (make check-hashes)
Dockerfile                image d'exécution : Java 21 + Python 3 + PySpark épinglé
sources/                  manifeste des fichiers sources
tests/                    tests pytest
data/                     données générées (non versionnées)
docs/wiki/                journal technique, une page par jour de travail
docs/apprendre/           fiches d'apprentissage
docs/decisions/           ADR (choix des données, puis choix techniques)
```

## Résultats mesurés

- Test de fumée (`make smoke`) : environ 11 s sur le poste de développement
  automatisé, démarrage de la JVM compris.
- Image Docker construite en 73 s par GitHub Actions (CI n° 38 du
  2026-12-18, sans cache) ; dans le conteneur, test de fumée réussi et
  53 tests réussis.

- Couche bronze sur un fichier **synthétique** de 125 000 lignes et
  8 colonnes (6,8 Mo de CSV) : 3,9 s puis 4,1 s par fichier, démarrage de
  Spark non compris, 2 cœurs ; 1,9 Mo de Parquet en sortie. À refaire sur les
  vrais fichiers ([page du jour 30](docs/wiki/2026-12-19-couche-bronze.md)).

- Couche argent (`make silver`) sur la même table synthétique de 125 000
  lignes, avec une valeur illisible sur 1 000 dans `lum` : 12,5 à 13,0 s
  sur 3 lancements, démarrage de Spark compris ; les 125 valeurs illisibles
  sont toutes comptées ([page du jour 32](docs/wiki/2026-12-21-couche-argent-schema-type.md)).

- Couche argent avec dédoublonnage, table synthétique de 125 000 lignes dont
  5 000 doublons exacts et 1 250 conflits de clé injectés : les deux sortes
  sont comptées exactement et 118 750 lignes sont écrites ; 11,8 s, puis
  6,3 s et 4,6 s sur 3 constructions dans la même session Spark
  ([page du jour 33](docs/wiki/2026-12-22-dedoublonnage-argent.md)).

- Règles de qualité et quarantaine, table synthétique de 125 000 lignes avec
  2 125 lignes fausses injectées (dates, heures, années, latitudes) : chaque
  règle compte exactement ses lignes, 2 125 en quarantaine et 122 875 en
  argent ; `make silver` en 22 à 25 s contre 16 à 17 s sans règles sur le
  même fichier, démarrage de Spark compris
  ([page du jour 34](docs/wiki/2026-12-23-qualite-et-quarantaine.md)).

Le benchmark CSV, Parquet et Delta est prévu après les trois couches.

## Limites

- Historique Delta (jour 38) : VACUUM n'est pas lancé automatiquement et
  refuse moins de 168 heures de rétention ; une version plus ancienne que la
  rétention ne se relit plus après VACUUM. Le journal est gardé 30 jours par
  défaut (doc Delta), non testé ici
  ([page du jour 38](docs/wiki/2026-12-27-historique-et-time-travel.md)).

- Delta Lake : le paquet pip ne contient pas les archives Java, Spark les
  télécharge depuis Maven Central au premier démarrage (puis cache Ivy).
  Sans accès à Maven Central, aucune session Spark du projet ne démarre :
  c'est le cas de l'environnement automatisé de développement, où le code
  Delta n'a été exécuté que par la CI (image Docker, qui télécharge les
  archives à la construction). Détails :
  [page du jour 36](docs/wiki/2026-12-25-argent-en-delta.md).

- L'image Docker n'a été construite que dans la CI : l'environnement
  automatisé de développement n'a pas accès à Docker Hub. Taille de l'image
  non mesurée. L'étiquette de base n'est pas épinglée par empreinte
  (`@sha256:`) : une reconstruction peut recevoir des correctifs de Java ou
  d'Ubuntu.
- Le téléchargement réel n'a pas encore été exécuté : data.gouv.fr est
  bloqué par le réseau de l'environnement automatisé. Le script est testé sur
  des fichiers locaux. Empreintes absentes pour 2024 (non publiées) et pour
  les usagers 2022 (à relever) : elles sont calculées au téléchargement,
  à confirmer.
- Les tests de ce sous-dossier tournent dans la CI de FactoryFlow, mais
  seulement dans le conteneur (job `lakehouse-docker`) : pas encore de Ruff
  ni de rapport de couverture pour ce sous-projet en CI (prévu jour 46).

- Couche bronze : séparateur `;` et encodage UTF-8 des fichiers BAAC sont
  des hypothèses **à confirmer** au premier vrai téléchargement (la
  documentation officielle dit seulement « au format csv ») ; `--encoding`
  permet de les corriger sans changer le code. Une ligne mal formée arrête le
  chargement du fichier. Chaque ligne bronze porte `_ingested_at` (UTC),
  `_source_file` et `_source_sha1` ; l'empreinte relit le fichier une fois de
  plus, surcoût non mesuré séparément
  ([page du jour 31](docs/wiki/2026-12-20-tracabilite-bronze.md)).

- Couche argent : les types viennent de la description ONISR des bases
  (édition du 23 oct. 2024, années 2005 à 2023) ; les formats exacts de
  `hrmn`, `lat` et `long` n'y sont pas écrits, ils sont **à confirmer** sur
  les vrais fichiers. Le nom `Accident_Id` à la place de `Num_Acc` est
  accepté par précaution, **à confirmer**. La table typée est gardée en
  mémoire pendant les règles et les écritures, mais la bronze est encore lue
  trois fois (années traitées, comptage des échecs, typage). L'existence de doublons dans
  les vrais fichiers BAAC est **à confirmer**.

- Qualité : règles et seuils choisis par le projet (pas une norme
  officielle), seuils d'alerte **à revoir** sur les vrais fichiers ; aucune
  règle entre tables pour l'instant. Avant réécriture, les partitions des
  années traitées sont supprimées avec `shutil` : chemin local seulement, et
  une écriture qui échoue juste après laisse l'année vide jusqu'au lancement
  suivant (Delta, au jour 36, rendra l'écriture atomique)
  ([page du jour 34](docs/wiki/2026-12-23-qualite-et-quarantaine.md)).

## Extraire ce dossier dans son propre dépôt

Une fois le dépôt vide `chicwww/lakehouse-spark-medallion` créé sur GitHub
(public, sans README), depuis la racine de `factoryflow-data-platform` :

```bash
git subtree split --prefix=lakehouse-spark-medallion -b lakehouse-export
git push git@github.com:chicwww/lakehouse-spark-medallion.git lakehouse-export:main
```

`git subtree split` garde l'historique des commits de ce dossier.

## Licence

MIT, voir [LICENSE](LICENSE).
