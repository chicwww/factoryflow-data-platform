# Jour 36 (2026-12-25) : couche argent et quarantaine en Delta Lake

## Ce qui a été construit

- `requirements.txt` : `delta-spark==4.5.0` épinglé à côté de `pyspark==4.3.0`.
- `src/lakehouse/spark.py` : `build_session` ajoute les deux réglages de
  Delta (`spark.sql.extensions` et `spark.sql.catalog.spark_catalog`, dans
  `DELTA_CONF`) et passe par `configure_spark_with_delta_pip`, qui ajoute
  l'archive Java `io.delta:delta-spark_4.3_2.13:4.5.0` à `spark.jars.packages`.
  Delta est toujours activé : les archives Java sont chargées au lancement de
  la JVM, et une session ouverte sans elles ne peut plus les ajouter dans le
  même processus Python.
- `scripts/fetch_delta_jars.py` : démarre une session, écrit et relit une
  petite table Delta, s'arrête. Le `Dockerfile` le lance après `USER lakehouse`
  pendant la construction de l'image : les archives sont dans le cache Ivy de
  l'utilisateur qui exécute Spark, et le conteneur démarre ensuite sans réseau.
- `src/lakehouse/silver.py` :
  - `years_predicate(years)` construit la condition `annee IN (2019, 2020)`
    (années triées, sans doublon, liste vide refusée) ;
  - `write_years(spark, df, path, years)` crée la table Delta partitionnée par
    `annee` à la première écriture, puis remplace les années traitées avec
    l'option `replaceWhere` ;
  - `build_silver` écrit `silver/<table>` et `quarantine/<table>` avec
    `write_years`. La suppression des dossiers par `shutil`
    (`clear_partitions`, jour 34) et l'écriture Parquet en écrasement dynamique
    sont retirées ; le cas « table vide sans schéma » de `_count` disparaît,
    car une table Delta vide garde son schéma dans `_delta_log`.
- La couche bronze reste en Parquet (copie brute, réécrite par année).

## Pourquoi

Le jour 34 avait laissé deux faiblesses notées dans les limites :

1. l'écrasement dynamique des partitions ne remplace que les partitions qui
   reçoivent des lignes ; une année devenue sans rejet gardait ses anciens
   fichiers de quarantaine, d'où la suppression des dossiers à la main ;
2. cette suppression puis l'écriture formaient deux étapes : un arrêt entre
   les deux laissait une année vide.

Avec Delta, `mode("overwrite")` et `replaceWhere` forment **une seule
transaction** dans le journal `_delta_log` : les lecteurs voient l'ancienne
version ou la nouvelle, jamais un état intermédiaire. Une année sans ligne est
bien vidée (condition remplie, aucune ligne écrite). Delta vérifie aussi que
chaque ligne écrite respecte la condition : une erreur de filtrage en amont
fait échouer l'écriture au lieu d'écrire une année en trop. Chaque
construction crée une version ; l'ancienne reste lisible (`versionAsOf`), ce
qui prépare le MERGE (jour 37) et le time travel (jour 38).

`replaceWhere` a été préféré à `partitionOverwriteMode=dynamic` sur Delta :
la documentation Databricks présente l'écrasement dynamique comme ancien
(« Legacy », déconseillé pour les nouveaux traitements), il garde le même
défaut sur les années sans ligne, et les deux options ne peuvent pas être
combinées dans une même écriture.

## Vérifications faites

- L'environnement automatisé de développement n'a pas accès à Maven Central
  (`repo1.maven.org` et `repos.spark-packages.org` refusés) : aucune session
  Spark avec Delta n'y démarre (`JAVA_GATEWAY_EXITED`). Seuls Ruff (sans
  erreur) et les tests sans Spark (54 réussis, dont les deux nouveaux tests
  statiques) y ont tourné.
- Les tests Spark ont tourné dans la CI de FactoryFlow, job `lakehouse-docker` :
  - run n° 51 (commit de la session Delta) : 6 jobs verts ; à la construction
    de l'image, Ivy télécharge `delta-spark_4.3_2.13-4.5.0.jar` et ses
    dépendances (29 autres archives : `delta-storage`, `delta-kernel-*`,
    `unitycatalog-*`, `hadoop-client-runtime`…), le script affiche « Delta
    Lake prêt : 3 lignes relues », puis **113 tests réussis** dans le
    conteneur, sans téléchargement au lancement ;
  - run n° 52 (couche argent en Delta) : 6 jobs verts, **116 tests
    réussis** dans le conteneur (113 + 3 nouveaux tests de l'argent).
- Constat : la suite de tests du conteneur passe de 71 s (run n° 51) à 200 s
  (run n° 52). Les tests de l'argent écrivent maintenant des tables Delta
  (journal, transaction, relecture du journal à chaque écriture) ; cause
  exacte non mesurée, **à confirmer** en local quand Maven Central sera
  accessible.
- Tests ajoutés ou adaptés : deux versions d'une table Delta et relecture de
  la version 0 ; une version par construction de l'argent, lignes remplacées
  et non ajoutées, partition `annee` lue dans `DESCRIBE DETAIL` ; quarantaine
  vidée pour une année sans rejet et ancienne version encore lisible ;
  écriture hors des années remplacées refusée sans rien modifier ; condition
  des années ; présence de `_delta_log` après `make silver` ; Dockerfile
  (téléchargement après `USER lakehouse`).

## Sources

- Configuration de la session et écriture Delta en Python :
  [Delta Lake, Quick Start](https://docs.delta.io/quick-start/) (lue le
  2026-12-25 ; la page cite encore la 4.0.0, les deux réglages sont les mêmes).
- Delta 4.5.0 construit pour Spark 4.1, 4.2 et 4.3, Java 17 ou plus,
  Scala 2.13, archives nommées `delta-spark_4.3_2.13` :
  [notes de version 4.5.0](https://newreleases.io/project/github/delta-io/delta/release/v4.5.0)
  (copie des notes GitHub, lue le 2026-12-25). Le tableau de
  [compatibilité officiel](https://docs.delta.io/releases/) s'arrête à la 4.3.x
  ce jour-là. Nom d'archive confirmé par le code de
  `configure_spark_with_delta_pip` dans le paquet 4.5.0 et par le journal de la CI.
- `replaceWhere`, vérification des lignes, écrasement dynamique « Legacy » :
  [Databricks, Selectively overwrite data with Delta Lake](https://docs.databricks.com/aws/delta/selective-overwrite)
  (lue le 2026-12-25). C'est une documentation Databricks : le comportement
  du Delta libre a été vérifié par le test de la CI, pas par une page
  delta.io (**page delta.io à confirmer**).

## Limites

- Sans accès à Maven Central au premier lancement, aucune commande Spark du
  projet ne démarre sur un poste (même `make bronze`) ; l'image Docker n'a ce
  besoin qu'à la construction.
- Taille et temps de l'image avec Delta non mesurés ; surcoût de Delta par
  rapport au Parquet non mesuré (benchmark prévu après la couche or).
- Une demande d'années absentes de la couche bronze, sur une table déjà
  créée, est refusée (`aucune année à remplacer`).
- Les anciens fichiers des versions précédentes restent sur le disque tant
  qu'aucun `VACUUM` n'est lancé (rétention à décider au jour 38).
- La comparaison de `_source_sha1` avec le manifeste, reportée du jour 34,
  n'est pas faite : reportée au jour 37.
- Vrais fichiers BAAC toujours **à télécharger par Francisca** ; dépôt
  dédié `lakehouse-spark-medallion` présent sur GitHub mais pas rattaché à
  la tâche en écriture (à faire par Francisca).
