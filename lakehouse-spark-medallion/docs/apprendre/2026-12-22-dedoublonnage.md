# Le dédoublonnage (jour 33)

## Le concept en deux phrases

Un doublon, c'est la même chose enregistrée deux fois. Dans une table où
chaque accident a un numéro (`num_acc`), on veut **une seule ligne par
numéro** : c'est la **clé métier**.

Il y a deux cas très différents :

1. **Doublon exact** : deux lignes identiques. On en garde une, on ne perd
   rien.
2. **Conflit de clé** : même numéro, mais une valeur change (par exemple la
   luminosité vaut 1 dans une ligne et 5 dans l'autre). Il faut **choisir**
   une version. Ici, on garde la plus récemment ingérée, et on **compte** ces
   cas, parce qu'ils révèlent un problème dans la source.

## Ce que fait chaque partie du code (`src/lakehouse/dedup.py`)

- `business_columns(df)` : la liste des colonnes à comparer. Elle exclut la
  traçabilité (`_ingested_at`, `_source_file`, `_source_sha1`) : charger deux
  fois le même accident ne doit pas créer deux accidents.
- `_keys_present(keys)` : une condition « toutes les colonnes de clé sont
  renseignées ».
- `_latest_first(df, keys)` : une **fenêtre** Spark. `partitionBy(clé)` forme
  un petit groupe par numéro d'accident ; `orderBy(...)` trie chaque groupe :
  la ligne la plus récente d'abord, puis un ordre fixe sur le contenu pour
  départager deux lignes chargées au même instant.
- `deduplicate(df, keys)` : numérote les lignes de chaque groupe avec
  `row_number()` (1, 2, 3…) et garde le numéro 1. Les lignes sans clé sont
  remises à la fin, sans changement (`unionByName`).
- `duplicate_report(df, keys)` : quatre comptages qui donnent le bilan.
  Par exemple, doublons exacts = lignes avec clé moins lignes distinctes.

Dans `silver.py`, `build_silver` appelle le dédoublonnage **après** le
nettoyage : « RUE DES ARÈNES » avec ou sans espaces autour devient la même
valeur, donc le même doublon.

## Deux pièges à savoir expliquer

- **`dropDuplicates` ne dit pas quelle ligne il garde.** Si on relance le
  traitement, on pourrait garder une autre version d'un accident en conflit.
  Avec `row_number` sur une fenêtre triée, le résultat est toujours le même :
  le traitement est **déterministe**.
- **Les NULL.** `distinct()` considère que deux NULL sont égaux (deux lignes
  avec une luminosité inconnue peuvent être des doublons). Un comptage
  distinct sur plusieurs colonnes, lui, **ignore** les lignes qui
  contiennent un NULL : il aurait donné un faux bilan. Un test l'a montré.

## Pourquoi c'est dans un portfolio de data engineer

Un data analyst constate qu'un chiffre est faux ; un data engineer fait en
sorte qu'il ne puisse pas l'être. Le dédoublonnage montre trois réflexes :
définir une clé, rendre le résultat reproductible, et mesurer ce qu'on
retire au lieu de le cacher.

## Question d'entretien et réponse type

**« Comment dédoublonnez-vous une table dans Spark, et quelle ligne
gardez-vous ? »**

> « Je pars de la clé métier, par exemple le numéro d'accident. Je sépare
> les doublons exacts, que je retire sans perte, des conflits de clé, où le
> contenu diffère. Pour choisir, j'utilise `row_number()` sur une fenêtre
> partitionnée par la clé et triée par date d'ingestion décroissante, avec
> un ordre de départage fixe : le résultat est le même à chaque exécution,
> ce que `dropDuplicates` ne garantit pas. Je compte les deux sortes de
> doublons et je laisse les clés vides à la quarantaine. Dans mon projet de
> portfolio, je l'ai testé sur des données synthétiques ; sur les vrais
> fichiers, le nombre de doublons reste à mesurer. »

**Question de relance possible** : « Et en streaming ? » Réponse courte :
Spark garde en mémoire les clés déjà vues ; `dropDuplicatesWithinWatermark`
limite cette mémoire à une fenêtre de temps (le *watermark*). Ce sera le
sujet du projet Kafka.
