# Job CI dbt : `dbt build` sur un PostgreSQL vierge

Jour 10 de la feuille de route (fait le 2026-11-29).

## Ce qui a été construit

- Nouveau job `dbt` dans `.github/workflows/ci.yml`, lancé après `lint`, en
  parallèle du job `tests`. Il démarre son propre PostgreSQL 16 de service,
  puis enchaîne :
  1. `python scripts/ingest_sample_data.py` : crée le schéma `raw` et charge
     l'échantillon synthétique de `data/sample/` ;
  2. `dbt debug` : vérifie le profil et la connexion avant de construire ;
  3. `dbt build --project-dir dbt --profiles-dir dbt` : construit les vues
     staging et intermediate, les tables marts, et exécute tous les tests de
     données dans l'ordre du graphe ;
  4. `pytest tests/test_scoring.py::test_score_anomalies_writes_rows_when_marts_exist` :
     le test de scoring qui a besoin des marts. Dans le job `tests`, il est
     toujours ignoré (aucun mart n'existe), il est maintenant réellement exécuté.
- Nouvelle cible `make dbt-build` qui fait les étapes 1 et 3 en local.
- `dbt-core` est désormais épinglé (`1.11.17`) dans `requirements.txt`.

## Pourquoi

- Les modèles dbt et leurs 48 tests de données n'étaient vérifiés nulle part
  automatiquement. Une erreur SQL dans un mart pouvait arriver sur `main` sans
  que la CI le voie.
- Le test de scoring sur les marts était ignoré à chaque exécution : la CI
  affichait « vert » sans avoir testé ce chemin. Les deux jobs couvrent
  maintenant les deux cas (marts absents dans `tests`, marts présents dans `dbt`).
- Épinglage de `dbt-core` : `dbt-postgres 1.11.0` déclare seulement
  `dbt-core>=1.8.0rc1,<2.0`. Comme la contrainte contient une pré-version,
  pip a accepté une bêta : lors d'une installation propre le 2026-11-29, il a
  installé `dbt-core 1.13.0b1`. Une CI qui change de version de dbt sans
  modification du dépôt n'est pas reproductible. La version 1.11.17 est la
  dernière 1.11 publiée sur PyPI à cette date, même version mineure que
  l'adaptateur.

## Vérifications faites

- En local (Python 3.13, PostgreSQL 16, base vide) : ingestion de
  l'échantillon (5 machines, 290 événements de production, 250 contrôles
  qualité, 5 maintenances ; 19 lignes en quarantaine), `dbt debug` « All checks
  passed », `dbt build` : 57 nœuds réussis (6 vues, 3 tables, 48 tests),
  0 erreur, environ 2 secondes ; puis le test de scoring : réussi.
- Suite complète `pytest` sans marts : 26 réussis, 1 ignoré (comportement
  attendu, couvert par le job `dbt`).
- Résolution d'une installation neuve avec `pip install --dry-run` :
  `dbt-core 1.11.17`, `dbt-postgres 1.11.0`.
- Première exécution sur GitHub (run n° 5 du 2026-11-29, commit `9f60c7d`) :
  les trois jobs `lint`, `tests` et `dbt` réussis ; dans le job `dbt`, le test
  de scoring apparaît bien `PASSED` (et non ignoré).

## Limites

- dbt ne tourne que sur l'échantillon de 3 jours : pas de mesure de
  performance sur un volume réaliste.
- Les schémas créés par dbt s'appellent `public_staging`, `public_marts`, etc.
  (comportement par défaut de `generate_schema_name`) ; ce n'est pas modifié ici.
- La fraîcheur des sources (`dbt source freshness`) n'est pas encore testée
  (prévu au jour 18).
- dbt v2 est annoncé par l'outil lui-même comme disponible ; le projet reste
  en dbt Core v1 tant qu'une migration n'a pas été étudiée (à confirmer dans
  un futur ADR).

## Sources

- [About profiles.yml — dbt Docs](https://docs.getdbt.com/docs/local/profiles.yml) (option `--profiles-dir`)
- [dbt Command reference — dbt Docs](https://docs.getdbt.com/reference/dbt-commands) (`dbt build`, `dbt debug`)
- [Connect Postgres to dbt Core — dbt Docs](https://docs.getdbt.com/docs/local/connect-data-platform/postgres-setup)
- [dbt-postgres sur PyPI](https://pypi.org/project/dbt-postgres/)
- [Creating PostgreSQL service containers — GitHub Docs](https://docs.github.com/en/actions/tutorials/use-containerized-services/create-postgresql-service-containers)
