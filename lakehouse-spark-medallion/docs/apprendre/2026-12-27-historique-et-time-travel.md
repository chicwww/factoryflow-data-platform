# Historique Delta, time travel, RESTORE et VACUUM (jour 38)

## Le concept en deux phrases

Une table Delta garde un journal de toutes ses écritures : chaque écriture
crée une version numérotée, et on peut relire la table telle qu'elle était à
une version ou à une date (« time travel »). VACUUM fait le ménage dans les
vieux fichiers, et c'est le seul moment où l'on perd des versions.

## L'image à retenir

Pense à l'historique des versions d'un document partagé en ligne :
- chaque enregistrement crée une version (le journal `_delta_log`) ;
- tu peux afficher la version d'hier sans rien modifier (`versionAsOf`) ;
- tu peux revenir à la version d'hier : le logiciel crée une **nouvelle**
  version identique à celle d'hier, il n'efface pas ce qui s'est passé entre
  les deux (RESTORE) ;
- si tu vides la corbeille des vieilles versions, tu gagnes de la place mais
  tu ne peux plus y revenir (VACUUM).

## Ce que fait chaque partie du code

- `table_history` appelle `DeltaTable.forPath(...).history()`, garde quatre
  colonnes (version, instant, opération, métriques) et trie du plus ancien au
  plus récent pour qu'on lise l'histoire dans l'ordre.
- `as_of_option` choisit l'option de lecture : `versionAsOf` ou
  `timestampAsOf`. Donner les deux, ou aucune, est une erreur : on ne saurait
  pas laquelle croire.
- `read_as_of` fait simplement :

```python
spark.read.format("delta").option("versionAsOf", "0").load(chemin)
```

- `compare_versions` relit deux versions et compte :
  - les clés de la nouvelle absentes de l'ancienne (ajoutées, `left_anti`) ;
  - les clés de l'ancienne absentes de la nouvelle (retirées) ;
  - les clés présentes des deux côtés dont une colonne métier diffère,
    comparée avec `eqNullSafe` (l'équivalent Python de `<=>` : NULL égal à NULL).
- `restore_version` vérifie que la version existe, puis appelle
  `restoreToVersion`. Le test montre que l'historique passe de
  `WRITE, MERGE` à `WRITE, MERGE, RESTORE` : rien n'est effacé.
- `vacuum` refuse par défaut une rétention de moins de 7 jours. Pour forcer
  (dans un test par exemple), il faut `allow_short=True` ; le réglage de
  sécurité de Delta est alors levé puis remis dans un bloc `try/finally`, pour
  qu'une erreur ne laisse jamais la session sans garde-fou.

## Pourquoi c'est dans un portfolio de data engineer

Un pipeline casse un jour ou l'autre : mauvais fichier, bug de règle. Savoir
dire « voici ce qui a changé entre hier et aujourd'hui » et « je reviens à
l'état d'hier en une commande » est ce qu'on attend d'une plateforme de
données fiable. Comprendre que VACUUM supprime cette possibilité montre qu'on
pense aux compromis entre coût de stockage et capacité de retour arrière.

## Question d'entretien et réponse type

**« Une construction a écrit de mauvaises données dans une table Delta cette
nuit. Que faites-vous ? »**

Réponse type : « Je regarde d'abord l'historique (`DESCRIBE HISTORY` ou
`history()`) pour trouver la version écrite cette nuit et celle d'avant. Je
compare les deux versions pour mesurer l'étendue du problème. Si la version
précédente est saine, je fais un RESTORE vers elle : Delta crée une nouvelle
version, l'historique reste complet et je peux encore analyser la version
fautive. Ça ne marche que si VACUUM n'a pas supprimé les fichiers de la
version visée : par défaut Delta garde 7 jours et refuse une rétention plus
courte, c'est pour ça que je ne lève pas ce garde-fou en production. Ensuite
je corrige la cause et je relance. »

**Question piège : « Le time travel remplace-t-il une sauvegarde ? »**

Non : il dépend des fichiers de la même table et du même stockage. Si le
dossier est supprimé, ou après VACUUM, il n'y a plus rien. C'est un filet de
sécurité contre les erreurs de traitement, pas une sauvegarde.

## Pour aller plus loin

- Doc Delta, commandes utilitaires : https://docs.delta.io/delta-utility/
- Doc Delta, lectures et écritures (time travel) : https://docs.delta.io/delta-batch/
