# MERGE (« upsert ») et contrôle des empreintes (jour 37)

## Le concept en deux phrases

MERGE compare un lot de lignes à une table : si la clé existe déjà, on met
à jour ; si elle n'existe pas, on insère. Le contrôle des empreintes vérifie
que le fichier chargé en bronze est bien celui annoncé par le producteur.

## L'image à retenir

Pense à un carnet d'adresses. Tu reçois une nouvelle liste de contacts :
- un contact déjà présent, avec un nouveau numéro : tu corriges la ligne ;
- un contact déjà présent, sans changement : tu ne touches à rien ;
- un contact inconnu : tu l'ajoutes ;
- un contact du carnet absent de la liste : tu le gardes (la liste peut être
  incomplète).

C'est exactement ce que fait `merge_into`.

## Ce que fait chaque partie du code

- `match_condition(["num_acc"])` rend le texte
  `cible.annee = lot.annee AND cible.num_acc = lot.num_acc`. L'année est
  mise en premier pour que Delta ne lise que les dossiers de ces années.
- `business_columns` : les colonnes qu'on compare. On ne compare pas la clé
  (elle est égale par définition), ni l'année, ni la traçabilité (la date
  d'ingestion change à chaque lot, elle ferait croire à un changement).
- `changed_condition` : `NOT (cible.catr <=> lot.catr) OR ...`. L'opérateur
  `<=>` est « égal, même avec NULL » : `NULL = NULL` donne NULL (inconnu),
  alors que `NULL <=> NULL` donne vrai. Sans lui, une colonne vide des deux
  côtés serait vue comme un changement.
- `check_batch_keys` : refuse un lot avec deux fois la même clé. Delta
  refuse aussi, mais avec un message moins clair ; et on ne saurait pas
  laquelle des deux lignes garder.
- `merge_into` : l'appel Delta tient en quelques lignes :

```python
table.alias("cible").merge(lot.alias("lot"), condition_de_rapprochement) \
     .whenMatchedUpdateAll(condition=une_colonne_a_change) \
     .whenNotMatchedInsertAll() \
     .execute()
```

  Puis on lit la dernière ligne de `table.history(1)` : ses
  `operationMetrics` disent combien de lignes ont été insérées et mises à jour.
- `hashcheck.compare_hashes` : pour chaque fichier vu en bronze, compare
  l'empreinte `_source_sha1` à celle du manifeste. Le cas « deux empreintes
  pour un seul fichier » attrape un mélange de deux lots dans une partition.

## Pourquoi c'est dans un portfolio de data engineer

Le chargement incrémental est au cœur du métier : on ne recharge pas tout
chaque nuit quand quelques lignes changent. Savoir écrire un MERGE, choisir
la clé, décider ce qu'on fait des lignes absentes et prouver le résultat par
un test montre qu'on pense « production ». Le contrôle des empreintes montre
qu'on sait prouver d'où vient chaque donnée (le lignage).

## Question d'entretien et réponse type

**« Comment chargez-vous une table de façon incrémentale ? Que se passe-t-il
si le lot contient des doublons ? »**

Réponse type : « J'utilise un MERGE sur la clé métier. Les lignes dont la
clé existe sont mises à jour, mais seulement si une colonne a vraiment
changé : je compare avec `<=>` pour que deux NULL soient égaux. Les clés
nouvelles sont insérées. Je ne supprime pas les lignes absentes du lot, car
un lot peut être partiel ; les suppressions passent par un remplacement
complet de l'année. Avant le MERGE je vérifie que le lot n'a pas deux fois
la même clé : sinon le résultat serait ambigu, et Delta refuse d'ailleurs
qu'une ligne de la table corresponde à plusieurs lignes du lot. Le nombre de
lignes insérées et mises à jour vient de l'historique de la table, et mes
tests le vérifient. »

**Relance possible : « Et si vous deviez garder l'historique des anciennes
valeurs ? »** Ce serait une dimension à évolution lente de type 2 : au lieu
de remplacer la ligne, on ferme l'ancienne (date de fin) et on insère la
nouvelle. Ce n'est pas fait dans le projet ; ici, l'historique de Delta
(time travel, jour 38) permet seulement de relire une ancienne version de
toute la table.
