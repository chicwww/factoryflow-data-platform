# Traçabilité des données (lignage) dans la couche bronze

## Le concept en une phrase

La traçabilité, c'est pouvoir répondre, pour **chaque ligne** du lac :
« d'où viens-tu, et quand es-tu arrivée ? ».

## Les trois colonnes ajoutées

| colonne | question à laquelle elle répond |
|---|---|
| `_ingested_at` | Quand cette ligne a-t-elle été chargée ? (en UTC) |
| `_source_file` | De quel fichier vient-elle ? (`2019/usagers.csv`) |
| `_source_sha1` | Était-ce bien la version attendue du fichier ? |

Le tiret bas au début du nom veut dire « ajouté par le pipeline, pas par la
source ». Si un fichier contenait déjà une colonne de ce nom, l'ingestion
s'arrête au lieu de l'écraser.

## Ce que fait chaque partie du code

- `source_name(chemin)` garde seulement les deux derniers morceaux du chemin
  (`2019/usagers.csv`). Le chemin complet dépend de l'ordinateur, il ne doit
  pas finir dans les données.
- `check_ingested_at(instant)` :
  - sans valeur, prend l'heure actuelle en UTC, arrondie à la seconde ;
  - refuse une date sans fuseau (« 21h15 », mais où ?) ;
  - convertit une heure de Paris en UTC.
- `add_lineage(df, …)` ajoute les trois colonnes avec `F.lit` (une valeur
  constante pour toutes les lignes) et vérifie les noms réservés.
- `ingest_file` calcule l'empreinte du fichier avec `sha1_of`, la même
  fonction que le téléchargement : on peut comparer avec le manifeste.
- `ingest_all` et le script fixent **un seul instant pour tout le lot** : tous
  les fichiers chargés ensemble portent la même date.

## Le piège du fuseau horaire (vu en vrai aujourd'hui)

La session Spark est en UTC. Pourtant, le premier test échouait d'une heure.
Raison : quand on fait `collect()`, PySpark rend un `datetime` Python **sans
fuseau**, converti à l'heure locale de l'ordinateur (Paris). La donnée
stockée était juste, c'est la lecture qui trompait. Solution : demander à
Spark de formater la date lui-même (`date_format`), dans le fuseau de la
session, et comparer du texte (`"2026-12-20T20:15:00Z"`).

À retenir : **stocker en UTC, convertir seulement à l'affichage**, et se
méfier des conversions implicites entre deux systèmes (ici Spark et Python).

## Pourquoi c'est dans un portfolio de data engineer

Quand un chiffre du tableau de bord est faux, la première question est
« quelle donnée a servi ? ». Sans traçabilité, on ne peut pas répondre. Avec
ces colonnes, on remonte d'une ligne à un fichier précis, à son empreinte et
à son lot de chargement. C'est la base du *data lineage* (lignage des
données), une notion qu'on retrouve dans tous les outils de catalogue et de
gouvernance des données.

## Question d'entretien et réponse type

**« Comment savez-vous d'où vient une ligne de votre lakehouse ? »**

> Chaque ligne de ma couche bronze porte trois colonnes ajoutées à
> l'ingestion : l'instant du chargement en UTC, le chemin relatif du fichier
> source et son empreinte SHA-1. L'instant est le même pour tout un lot, donc
> je sais ce qui a été chargé ensemble. L'empreinte est calculée avec la même
> fonction que mon script de téléchargement, ce qui permet de la comparer au
> manifeste des sources. Si une année est rechargée, seule sa partition
> change de date et d'empreinte, et un test le vérifie.

**Question piège : « Pourquoi ne pas utiliser `current_timestamp()` ? »**

> Parce qu'il donne l'instant d'exécution de chaque requête : deux fichiers
> d'un même lot auraient deux dates différentes, et un test ne pourrait pas
> prévoir la valeur. Je fixe l'instant une fois au lancement et je le passe en
> paramètre : c'est reproductible et testable.

**Question piège : « Votre date est en UTC, mais l'affichage montre une heure
de plus. Bug ? »**

> Pas forcément : PySpark convertit les timestamps à l'heure locale de Python
> au `collect()`. Je vérifie en formatant la date côté Spark, dans le fuseau
> de la session.
