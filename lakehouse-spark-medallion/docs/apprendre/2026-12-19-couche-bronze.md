# Fiche : la couche bronze

## Le concept en deux phrases

La **couche bronze** est la première étape du lakehouse : une copie fidèle
des fichiers reçus, rangée dans un format efficace (Parquet), sans rien
corriger. Si une étape suivante se trompe, on peut tout recalculer depuis le
bronze sans retélécharger la source.

## Ce que fait chaque partie du code

| Élément | Rôle, en clair |
|---|---|
| `CSV_OPTIONS` | Comment lire le fichier : la 1re ligne donne les noms de colonnes, les champs sont séparés par `;`, le texte est en UTF-8, on **ne devine pas** les types, et on s'arrête à la première ligne cassée. |
| `read_raw_csv` | Lit un CSV avec ces options. Toutes les colonnes sortent en texte. |
| `ingest_file` | Lit un fichier, ajoute la colonne `annee`, écrit en Parquet dans `bronze/<table>/annee=<année>/`, renvoie combien de lignes et de colonnes ont été chargées. |
| `partitionOverwriteMode = dynamic` | Quand on recharge 2019, seul le dossier `annee=2019` est remplacé ; 2020 à 2025 ne bougent pas. |
| `BronzeIngestError` | Si Spark échoue, on relance une erreur qui dit **quel fichier** est en cause, au lieu d'une longue trace Java. |
| `scripts/ingest_bronze.py` | La commande `make bronze` : un fichier par ligne, `OK` ou `ÉCHEC`, code 1 s'il y a eu un échec (utile pour un orchestrateur). |

## Trois idées à retenir

1. **Pas de type en bronze.** Si Spark devine les types, `01001` (code d'une
   commune de l'Ain) devient `1001`. Le zéro est perdu pour toujours. On garde
   donc du texte, et on typera plus tard, volontairement.
2. **Échouer bruyamment.** Par défaut, Spark remplit une ligne incomplète avec
   des vides, sans prévenir. On préfère `FAILFAST` : mieux vaut un arrêt clair
   qu'une donnée fausse silencieuse.
3. **Idempotence.** Lancer deux fois la même commande donne le même résultat
   (pas de lignes en double). C'est ce qui permet de relancer un pipeline
   après une panne sans réfléchir.

## Ce que le test a appris

En retirant l'écrasement dynamique, deux tests échouent. Le second est le
plus instructif : en mode statique, Spark **vide d'abord** la table, puis lit
le fichier ; si le fichier est cassé, les anciennes données sont déjà
perdues. En mode dynamique, l'ancienne partition reste en place.

## Pourquoi c'est dans un portfolio de data engineer

Ingérer proprement est la base de tout pipeline : une copie brute
reproductible, rangée par partition, rechargeable sans doublon, qui signale
ses erreurs. C'est la différence entre « j'ai lu un CSV avec pandas » et
« j'ai construit une couche d'ingestion fiable ».

## Question d'entretien et réponse type

**« Pourquoi garder une couche bronze au lieu de nettoyer directement ? »**

> La couche bronze garde la donnée telle qu'elle est arrivée. Si ma règle de
> nettoyage est fausse, je corrige la règle et je recalcule l'argent et l'or
> depuis le bronze, sans dépendre de la source, qui a pu changer ou
> disparaître. Dans mon projet, le bronze garde même les colonnes en texte :
> par exemple, les codes commune gardent leur zéro initial. Je l'ai
> partitionné par année avec un écrasement dynamique : recharger une année
> ne touche pas les autres, et j'ai vérifié par un test qu'un fichier cassé
> ne détruit pas les données déjà chargées.

**Question piège : « Que fait `mode("overwrite")` sur une table partitionnée ? »**

> Par défaut (mode statique), il remplace toute la table. Avec
> `partitionOverwriteMode=dynamic`, il ne remplace que les partitions
> présentes dans les données écrites.
