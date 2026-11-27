# Intégration continue (CI) avec GitHub Actions

Jour 7 de la feuille de route (rattrapé le 2026-11-27).

## Ce qui a été construit

- `.github/workflows/ci.yml` : un workflow déclenché à chaque push sur `main`,
  à chaque pull request et à la demande (`workflow_dispatch`).
- Job `lint` : `ruff check` (règles E, F, I, UP de `pyproject.toml`) puis
  `ruff format --check` sur `src`, `tests`, `scripts` et `airflow`.
- Job `tests` (lancé seulement si `lint` réussit) : PostgreSQL 16 démarre en
  conteneur de service, puis `pytest -v` exécute toute la suite, y compris les
  tests d'ingestion qui écrivent dans une vraie base `factoryflow_test`.
- Correction préalable : 14 erreurs Ruff existaient (13 lignes trop longues,
  1 variable inutilisée dans un test). Elles ont été corrigées avant d'ajouter
  la CI, sinon le premier passage aurait été rouge.
- `make lint` vérifie maintenant les mêmes dossiers que la CI, avec le
  contrôle de formatage.

## Pourquoi

- Les tests d'ingestion n'avaient de valeur que sur la machine où PostgreSQL
  tournait. La CI les rejoue sur un environnement vierge à chaque changement.
- Le conteneur de service reproduit le `docker-compose.yml` local (même image
  `postgres:16`, mêmes identifiants de développement), ce qui évite d'avoir un
  comportement différent en CI et en local.
- Le job `lint` passe en premier : il est rapide et évite de lancer
  l'installation de dbt et scikit-learn pour une simple erreur de style.

## Vérifications faites

- En local (Python 3.13, PostgreSQL 16) : `make lint` sans erreur,
  `pytest` : 23 tests réussis, 1 ignoré.
- Première exécution sur GitHub (run n° 1 du 2026-11-27, commit `832b53f`) :
  succès des deux jobs `lint` et `tests`, en un peu plus d'une minute.

## Limites

- Les identifiants PostgreSQL de la CI sont les valeurs de développement
  déjà présentes dans `docker-compose.yml` ; ce ne sont pas des secrets et ils
  ne doivent jamais servir ailleurs.
- La CI n'exécute pas encore dbt ni le DAG Airflow (prévu aux jours 10 et 11).
- Une seule version de Python (3.12) est testée.

## Sources

- [Creating PostgreSQL service containers — GitHub Docs](https://docs.github.com/en/actions/tutorials/use-containerized-services/create-postgresql-service-containers)
- [actions/checkout — releases (v7)](https://github.com/actions/checkout/releases)
- [actions/setup-python — releases (v7)](https://github.com/actions/setup-python/releases)
