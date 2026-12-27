# Jour 38 (2026-12-27) : historique Delta, time travel, RESTORE et VACUUM

## Ce qui a été construit

- `src/lakehouse/history.py` :
  - `table_history(spark, chemin)` : liste des commits de la table, du plus
    ancien au plus récent (Delta les rend du plus récent au plus ancien), avec
    version, instant UTC à la milliseconde, opération et `operationMetrics` ;
  - `read_as_of(spark, chemin, version=… | timestamp=…)` : relit la table
    telle qu'elle était ; `as_of_option` exige exactement une des deux
    références et refuse une version négative ;
  - `compare_versions(spark, chemin, ancienne, nouvelle, clés)` : compte les
    clés ajoutées, retirées et modifiées entre deux versions ; la partition
    `annee` fait partie de la clé et les colonnes de traçabilité ne comptent
    pas (même règle que le MERGE du jour 37, fonction `business_columns`) ;
  - `restore_version(spark, chemin, version)` : `restoreToVersion` après avoir
    vérifié que la version est dans l'historique ; renvoie le numéro du commit
    RESTORE ajouté ;
  - `vacuum(spark, chemin, retention_hours=168, allow_short=False)` : refuse
    une rétention de moins de 168 heures (7 jours) sauf `allow_short=True` ;
    dans ce cas le contrôle `spark.databricks.delta.retentionDurationCheck.enabled`
    est levé le temps de l'appel puis remis à sa valeur précédente.
- `scripts/delta_history.py` et `make history` : affiche l'historique des
  tables argent (`--tables`), compare deux versions (`--compare 0 1`) et lance
  VACUUM (`make history ARGS=--vacuum`, 168 h par défaut). Code de sortie 1 si
  une table demandée n'est pas une table Delta. La ligne de commande ne permet
  pas de forcer une rétention courte : seul le code Python le peut.
- Tests : `tests/test_history.py` (8 tests) et `tests/test_history_script.py`
  (1 test de bout en bout : bronze, deux constructions argent, historique,
  comparaison, VACUUM, table absente).

## Pourquoi

Depuis le jour 36, chaque construction de l'argent crée une version Delta.
Sans outil pour les lire, cette garantie reste invisible. Avec l'historique,
on peut répondre à « qu'est-ce qui a changé hier ? » (comparaison), annuler
une mauvaise construction (RESTORE) et maîtriser la place disque (VACUUM)
en sachant ce qu'on perd.

## Ce que montrent les tests

- Une table créée puis mise à jour par MERGE a deux commits, `WRITE` puis
  `MERGE`, et la métrique `numTargetRowsInserted` du MERGE vaut 1.
- Lecture par version et par instant : la version 0 et la version 1 rendent
  chacune leur contenu ; l'instant d'un commit relu dans l'historique ramène
  bien cette version.
- Comparaison 0 → 1 : 1 ajoutée, 0 retirée, 1 modifiée ; 1 → 0 : l'inverse ;
  une version comparée à elle-même : rien.
- RESTORE vers la version 0 crée la version 2 (`RESTORE`), remet le contenu de
  la version 0 et laisse la version 1 lisible. Une version inconnue est refusée.
- VACUUM à 168 h laisse la version 0 lisible.
- VACUUM à 0 h est refusé sans `allow_short` ; forcé, il garde la version
  courante, rend la version 0 illisible (fichiers supprimés) et le contrôle de
  rétention revient à `true` après l'appel.

## Vérification

- Localement : Ruff sans erreur ; les 2 tests sans Delta réussis, et vus en
  échec sur deux erreurs provoquées (garde-fou de rétention retiré, version et
  instant acceptés ensemble). Les tests avec Delta ne tournent pas localement :
  Maven Central est toujours refusé par le proxy de la tâche planifiée.
- CI n° 57 (commit `62f4357`) : 6 jobs verts, **141 tests réussis dans le
  conteneur `lakehouse-docker`** (133 avant ce jour, plus les 8 de
  `test_history.py`).
- CI n° 58 (commit `042736f`, script et `make history`) : 6 jobs verts,
  **142 tests réussis dans le conteneur**, dont le test de bout en bout du script.

## Sources

- Delta Lake, « Table utility commands » : VACUUM (rétention par défaut de
  7 jours, contrôle `retentionDurationCheck`, perte du time travel au-delà de
  la rétention), `history()` et ses colonnes, métriques de RESTORE —
  https://docs.delta.io/delta-utility/ (lue le 2026-12-27, version de Delta
  non indiquée sur la page).
- Delta Lake, « Table batch reads and writes » : options `versionAsOf` et
  `timestampAsOf`, `delta.logRetentionDuration` (30 jours par défaut) et
  `delta.deletedFileRetentionDuration` (7 jours par défaut) —
  https://docs.delta.io/delta-batch/ (lue le 2026-12-27).
- Docstrings de `delta-spark` 4.5.0 installé : signatures `vacuum(retentionHours)`,
  `history(limit)`, `restoreToVersion(version)`, `restoreToTimestamp(timestamp)`.

## Limites

- Durées de conservation : les fichiers supprimés restent 7 jours et le
  journal 30 jours par défaut (doc Delta). Au-delà de 30 jours, une version
  peut disparaître de l'historique même sans VACUUM : non testé ici.
- Le comportement d'une lecture `timestampAsOf` avant le premier commit ou
  après le dernier n'est pas décrit sur la page lue : **à confirmer**, non testé.
- `compare_versions` lit les deux versions en entier et fait deux anti-jointures
  et une jointure : coût non mesuré, à surveiller sur les vrais fichiers.
- `restore_version` relit tout l'historique pour vérifier la version.
- VACUUM n'est pas lancé automatiquement : c'est un choix (un oubli coûte de la
  place, un VACUUM trop agressif coûte l'historique). La quarantaine n'est pas
  couverte par `make history` (argent seulement).
- Code Delta exécuté seulement par la CI, Maven Central étant refusé depuis
  l'environnement de la tâche planifiée.
