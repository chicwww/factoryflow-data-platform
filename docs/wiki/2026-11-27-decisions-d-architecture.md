# Décisions d'architecture : ADR 0002 et ADR 0003

Jour 8 de la feuille de route (2026-11-27).

## Ce qui a été construit

- [`docs/decisions/0002-postgresql-over-sqlite.md`](../decisions/0002-postgresql-over-sqlite.md) :
  pourquoi PostgreSQL 16 plutôt que SQLite pour les couches brute et modélisée.
- [`docs/decisions/0003-statistical-baseline-before-isolation-forest.md`](../decisions/0003-statistical-baseline-before-isolation-forest.md) :
  pourquoi la détection d'anomalies commence par une baseline statistique et
  n'ajoute IsolationForest qu'en second signal.

Ces deux ADR consignent des choix déjà faits aux phases 2 et 5 et résumés dans
le tableau de compromis de `docs/architecture.md`. Ils ne décrivent rien de
nouveau dans le code : ils expliquent le code existant, avec les fichiers et
les constantes qui le prouvent.

## Pourquoi

Un relecteur (recruteur, jury de master) voit le code, mais pas les
alternatives écartées. Un ADR (Architecture Decision Record) répond à trois
questions courtes : quel était le problème, quelles options existaient,
quelles conséquences on accepte.

## Faits vérifiés

- PostgreSQL : `ON CONFLICT ... DO NOTHING` est documenté dans la page
  INSERT de PostgreSQL 16, et c'est ce que fait `ingest.py`.
- SQLite : les clés étrangères sont désactivées par défaut et doivent être
  activées pour chaque connexion (`PRAGMA foreign_keys = ON`).
- scikit-learn : `contamination` vaut `'auto'` par défaut ; la documentation
  stable lue indique la version 1.9.1, le projet épingle 1.9.0.
- Les constantes citées (`BASELINE_Z_THRESHOLD = 2.5`,
  `MIN_ROWS_FOR_ISOLATION_FOREST = 20`) ont été relues dans
  `src/factoryflow/scoring.py`.

## Limites

- Aucune mesure de performance PostgreSQL contre SQLite n'a été faite ; l'ADR
  0002 ne prétend donc rien sur la vitesse.
- Le seuil 2,5 et le minimum de 20 lignes sont des choix de conception, pas
  des valeurs calibrées sur des incidents réels (il n'y en a pas : données
  synthétiques).

## Sources

- [PostgreSQL 16, INSERT](https://www.postgresql.org/docs/16//sql-insert.html)
- [SQLite Foreign Key Support](https://www.sqlite.org/foreignkeys.html)
- [scikit-learn, IsolationForest](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.IsolationForest.html)
