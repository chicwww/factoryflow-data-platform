# Delta Lake et le remplacement d'une année avec `replaceWhere` (jour 36)

## Le concept en deux phrases

Une table Delta, c'est des fichiers Parquet **plus un journal** (`_delta_log/`)
qui dit, version par version, quels fichiers font partie de la table. Écrire
dans la table, c'est ajouter une entrée au journal : soit l'entrée est écrite
et la nouvelle version existe, soit elle ne l'est pas et rien n'a changé.

## Pourquoi on en avait besoin

Au jour 34, pour reconstruire l'année 2019, le code faisait deux gestes :
supprimer le dossier `annee=2019`, puis écrire les nouveaux fichiers. Si le
programme s'arrête entre les deux, l'année 2019 est vide. Avec Delta, les
deux gestes deviennent une seule transaction.

## Ce que fait chaque partie du code

- `spark.py`, `DELTA_CONF` : deux réglages copiés de la page « Quick Start »
  de Delta. Le premier ajoute à Spark les commandes Delta (MERGE, HISTORY…),
  le second lui apprend à reconnaître une table Delta.
- `configure_spark_with_delta_pip(builder)` : le paquet pip ne contient que
  le Python. Cette fonction demande à Spark de télécharger la partie Java
  (`delta-spark_4.3_2.13`, version 4.5.0) au démarrage.
- `scripts/fetch_delta_jars.py` : lancé une fois pendant la construction de
  l'image Docker, pour que ce téléchargement soit fait d'avance.
- `years_predicate([2020, 2019])` rend le texte `annee IN (2019, 2020)`.
- `write_years(...)` : si la table n'existe pas, elle est créée et rangée par
  année (`partitionBy("annee")`) ; sinon, `mode("overwrite")` avec
  `replaceWhere` remplace **seulement** les lignes de ces années.

```python
df.write.format("delta").mode("overwrite") \
  .option("replaceWhere", "annee IN (2019)") \
  .save("data/lake/silver/caracteristiques")
```

## Deux comportements à savoir expliquer

1. **Une année sans ligne est vidée.** Si la quarantaine 2019 n'a plus aucun
   rejet, on écrit zéro ligne avec la condition `annee IN (2019)` : les
   anciennes lignes 2019 disparaissent. L'écrasement dynamique du Parquet ne
   le faisait pas (il ne touche que les partitions qui reçoivent des lignes).
2. **Une ligne hors condition fait échouer l'écriture.** Si par erreur le
   DataFrame contient une ligne 2020 alors qu'on remplace 2019, Delta refuse
   et la table reste comme avant. Le test
   `test_write_years_refuses_rows_outside_the_replaced_years` le vérifie.

Bonus : l'ancienne version reste lisible avec
`spark.read.format("delta").option("versionAsOf", 0).load(chemin)`.

## Pourquoi c'est dans un portfolio de data engineer

Les écoles et les recruteurs attendent qu'on sache pourquoi un « lakehouse »
existe : avoir sur de simples fichiers les garanties d'une base de données
(transactions ACID, historique, schéma imposé). Montrer un vrai problème
(l'année vidée à moitié) puis sa correction par une transaction est plus
parlant que dire « j'ai utilisé Delta ».

## Question d'entretien et réponse type

**« Quelle différence entre un dossier de fichiers Parquet et une table
Delta ? »**

Réponse type : « Les deux stockent les données en Parquet. Delta ajoute un
journal de transactions, `_delta_log`, qui liste les fichiers de chaque
version. Cela donne l'atomicité : une écriture est visible entière ou pas du
tout, donc un lecteur ne voit jamais une table à moitié écrite. Cela donne
aussi l'historique : on peut relire une ancienne version, et les commandes
MERGE, UPDATE et DELETE. Dans mon projet, la couche argent remplace une année
avec `replaceWhere` en une seule transaction, alors qu'en Parquet je devais
supprimer le dossier puis réécrire, en deux étapes. »

**Question de relance possible : « Que coûte cet historique ? »** Les anciens
fichiers restent sur le disque tant qu'on ne lance pas `VACUUM` ; il faut
choisir une durée de conservation (prévu au jour 38 du projet).
