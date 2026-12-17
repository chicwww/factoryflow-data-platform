# lakehouse-spark-medallion

Projet de portfolio et d'apprentissage en data engineering : un lakehouse
en architecture médaillon (bronze, argent, or) construit avec PySpark, sur
des données ouvertes françaises.

> **Statut (2026-12-17) : squelette, choix des données et téléchargement
> vérifié.** Seuls la structure, le module des couches, la description de la
> source, le téléchargement vérifié et leurs tests existent. Rien ci-dessous n'est encore mesuré.
> Le projet vit pour l'instant dans un sous-dossier de
> [`factoryflow-data-platform`](https://github.com/chicwww/factoryflow-data-platform) : le dépôt dédié
> `chicwww/lakehouse-spark-medallion` reste **à créer par Francisca**
> (voir « Extraire ce dossier dans son propre dépôt »).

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
| argent (`silver`) | schéma typé, nettoyage, dédoublonnage, lignes rejetées en quarantaine | Delta Lake |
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

Prérequis : Python 3.11 ou plus, Java 17 ou plus (exigé par Spark 4).

```bash
make test      # crée .venv, installe les dépendances épinglées, lance les tests
make lint      # Ruff
make download  # télécharge les 28 fichiers BAAC (environ 223 Mo) dans data/raw
make help    # liste des commandes
```

## Versions

| Outil | Version | Vérifiée le |
|---|---|---|
| PySpark | 4.3.0 | 2026-12-15 |
| pytest | 9.2.0 | 2026-12-15 |
| Ruff | 0.9.4 | 2026-12-15 (même version que FactoryFlow) |

Sources et compatibilité avec Delta Lake :
[page de doc du jour](docs/wiki/2026-12-15-squelette-du-projet.md).

## Structure

```text
src/lakehouse/layers.py   chemins des couches, seule règle de rangement des tables
src/lakehouse/source.py   description de la source (tables, clés, années, licence)
src/lakehouse/download.py téléchargement vérifié (taille, SHA-1, écriture atomique)
scripts/download_baac.py  commande de téléchargement (make download)
sources/                  manifeste des fichiers sources
tests/                    tests pytest
data/                     données générées (non versionnées)
docs/wiki/                journal technique, une page par jour de travail
docs/apprendre/           fiches d'apprentissage
docs/decisions/           ADR (choix des données, puis choix techniques)
```

## Résultats mesurés

Aucun pour l'instant. Le benchmark CSV, Parquet et Delta est prévu après
les trois couches.

## Limites

- Pas encore de Spark en Docker ni de CI dédiée.
- Le téléchargement réel n'a pas encore été exécuté : data.gouv.fr est
  bloqué par le réseau de l'environnement automatisé. Le script est testé sur
  des fichiers locaux. Empreintes absentes pour 2024 (non publiées) et pour
  les usagers 2022 (à relever) : elles sont calculées au téléchargement,
  à confirmer.
- Les tests de ce sous-dossier ne tournent pas encore dans la CI de
  FactoryFlow : ils se lancent avec `make test` dans ce dossier.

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
