# lakehouse-spark-medallion

Projet de portfolio et d'apprentissage en data engineering : un lakehouse
en architecture médaillon (bronze, argent, or) construit avec PySpark, sur
des données ouvertes françaises.

> **Statut (2026-12-15) : squelette.** Seuls la structure, le module des
> couches et ses tests existent. Rien ci-dessous n'est encore mesuré.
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

Le jeu de données n'est pas encore choisi : ce choix fera l'objet d'un ADR
(source, licence, volume) avant toute ingestion.

## Lancer le projet

Prérequis : Python 3.11 ou plus, Java 17 ou plus (exigé par Spark 4).

```bash
make test    # crée .venv, installe les dépendances épinglées, lance les tests
make lint    # Ruff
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
tests/                    tests pytest
data/                     données générées (non versionnées)
docs/wiki/                journal technique, une page par jour de travail
docs/apprendre/           fiches d'apprentissage
docs/decisions/           ADR (à venir)
```

## Résultats mesurés

Aucun pour l'instant. Le benchmark CSV, Parquet et Delta est prévu après
les trois couches.

## Limites

- Pas encore de données, de Spark en Docker ni de CI dédiée.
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
