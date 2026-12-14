# Bilan du projet FactoryFlow (14 décembre 2026)

Projet de portfolio et d'apprentissage. Toutes les données sont synthétiques,
générées par le dépôt (`src/factoryflow/generator.py`, graine 42). Les
chiffres ci-dessous viennent de [results.md](results.md), qui donne la
méthode, l'environnement et le commit de chaque mesure.

## Ce que le projet montre

| Compétence de data engineering | Où la voir dans le dépôt |
| --- | --- |
| Ingestion idempotente et quarantaine | `src/factoryflow/ingest.py`, [ADR 0002](decisions/0002-postgresql-over-sqlite.md) |
| Modélisation en couches et tests de données | `dbt/` (staging, intermediate, marts), contrats sur les marts |
| Fraîcheur des données | `dbt source freshness` (alerte à 26 h, erreur à 48 h) |
| Orchestration | `airflow/dags/factoryflow_pipeline.py`, [ADR 0004](decisions/0004-airflow-rather-than-cron.md) |
| Détection d'anomalies prudente | `src/factoryflow/scoring.py`, [ADR 0003](decisions/0003-statistical-baseline-before-isolation-forest.md) |
| Mise à disposition | `dashboard/app.py`, [ADR 0005](decisions/0005-streamlit-for-the-demo-dashboard.md) |
| Reproductibilité | `make demo` (PostgreSQL en Docker, puis tout le pipeline) |
| Intégration continue | [ci.yml](../.github/workflows/ci.yml), cinq jobs |
| Documentation vérifiée par des tests | `tests/test_readme.py`, `tests/test_decisions.py`, `tests/test_architecture_doc.py` |

## Résultats mesurés

- Ingestion : 305 lignes de production dans le fichier, 290 chargées,
  5 doublons ignorés, 10 lignes invalides en quarantaine ; 19 lignes en
  quarantaine au total, aucune perdue.
- Idempotence : une deuxième exécution ne change le nombre de lignes
  d'aucune des 13 tables mesurées.
- dbt : 17 modèles construits, 78 tests de données réussis.
- Durée : 16,0 s pour le pipeline complet sur base vide (mesure unique du
  13 décembre), dont environ 10 s de démarrage de dbt.
- Tests Python le 14 décembre : 133 tests, 131 réussis, 2 ignorés,
  couverture des branches de `src/factoryflow` de 97,1 % (voir
  [results.md](results.md)).

## Bugs réels trouvés pendant le projet

Ils sont décrits dans [backlog.md](backlog.md) :

1. Le générateur réutilisait les mêmes identifiants chaque jour : le
   deuxième lot était pris pour des doublons et ignoré sans erreur. Corrigé
   par un préfixe daté (`id_prefix`).
2. La moyenne de référence incluait le jour évalué, ce qui diluait les vrais
   écarts. Corrigé par un calcul en leave-one-out.
3. Le DAG ne transmettait pas la date logique au générateur : tous les jours
   simulés portaient la date du 1er janvier 2026. Corrigé en passant la date
   de la tâche.

## Limites assumées

- Données synthétiques, 3 jours et 5 machines : aucune conclusion sur de
  gros volumes. Le passage à l'échelle est l'objet du projet suivant
  (`lakehouse-spark-medallion`, PySpark).
- Détection d'anomalies illustrative, non validée sur de vrais incidents.
- L'ordonnanceur Airflow n'est pas lancé en CI ; le DAG y est testé au
  chargement, et a été exécuté de bout en bout en local avec
  `airflow dags test`.
- Durées issues d'une seule exécution, sans médiane ni dispersion.
- Le wiki GitHub n'est pas encore initialisé : le workflow
  [wiki.yml](../.github/workflows/wiki.yml) échoue tant que la première
  page n'a pas été créée à la main (à faire par Francisca).

## Pistes d'amélioration tirées de ces bugs

- Écrire le test d'idempotence avant le code d'ingestion : le bug des
  identifiants aurait été vu dès le premier jour simulé.
- Mesurer plusieurs exécutions dès le départ pour donner une médiane.
- Garder un journal des lots (doublons ignorés compris) : aujourd'hui le
  tableau de bord ne peut pas compter les doublons, ils ne sont pas stockés.

## Suite

Le travail restant est dans [backlog.md](backlog.md). La préparation à
l'oral est dans [entretien.md](entretien.md).
