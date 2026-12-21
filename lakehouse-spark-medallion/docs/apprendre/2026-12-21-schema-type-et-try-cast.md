# La couche argent : donner un vrai type à chaque colonne

## Le concept en une phrase

En bronze, tout est du texte, copié tel quel. En argent, chaque colonne
reçoit **le type qui correspond à son sens** : un nombre pour une latitude,
un entier pour un code, une date pour une date, et du texte pour ce qui
n'est pas un nombre, même si ça y ressemble.

## Trois pièges que le code évite

1. **Tout ce qui ressemble à un nombre n'en est pas un.** Le département
   `2A` (Corse-du-Sud) ou la commune `01001` sont des **codes**. En entier,
   `01001` devient `1001` et ne correspond plus à rien. Ils restent en texte.
2. **La virgule décimale.** Les fichiers français écrivent `47,0920`. Pour
   Spark, ce n'est pas un nombre. On remplace la virgule par un point avant
   de convertir.
3. **Les « faux » nombres.** `-1` veut dire « non renseigné » dans les
   fichiers BAAC. Si on le garde, une moyenne ou un comptage par catégorie est
   faux. On le remplace par NULL, qui veut dire « valeur inconnue ».

## `cast` contre `try_cast`

Depuis Spark 4, le **mode ANSI** est activé par défaut. Avec ce mode,
`cast("int")` sur la valeur `x` **arrête tout le traitement** avec une
erreur `CAST_INVALID_INPUT` (vérifié dans la session). `try_cast("int")`
rend NULL à la place.

Mais un NULL silencieux cache le problème. Le code fait donc les deux :
il convertit avec `try_cast`, et la fonction `cast_failures` compte, colonne
par colonne, les valeurs qui **n'étaient pas vides** et sont devenues NULL.
`make silver` affiche par exemple :

```text
OK     caracteristiques  125000 lignes, 13.0 s
       lum : 125 valeur(s) illisible(s) devenue(s) NULL
```

## Ce que fait chaque partie du code

| partie | rôle |
|---|---|
| `SILVER_COLUMNS` | la « fiche » de chaque table : nom de colonne et type voulu |
| `normalize_name` | met les noms en minuscules (`Num_Acc` devient `num_acc`) |
| `clean_text` | retire les espaces au début et à la fin, chaîne vide en NULL |
| `to_decimal` | virgule en point, puis nombre à virgule |
| `to_code` | entier, puis `-1` en NULL |
| `typed` | choisit la bonne conversion selon le type |
| `_time_columns` | fabrique `date_accident`, `heure` et `minute` ; un 30 février donne NULL |
| `to_silver` | applique tout ça à une table, refuse une colonne manquante |
| `cast_failures` | compte les valeurs illisibles |
| `build_silver` | lit bronze, écrit argent par année, rend le bilan |

## Pourquoi c'est dans un portfolio de data engineer

Un data analyst reçoit souvent des données déjà propres. Un data engineer
décide **comment** elles deviennent propres, et doit pouvoir le justifier :
quel type, pourquoi, que fait-on d'une valeur fausse, comment on le sait.
Le schéma écrit dans le code (et testé) est la réponse.

## Question d'entretien

**« Dans un pipeline Spark, une colonne numérique contient quelques valeurs
mal saisies. Que faites-vous ? »**

Réponse type : « Je ne laisse ni le job planter ni les valeurs disparaître
en silence. J'utilise `try_cast`, qui rend NULL au lieu d'une erreur, et je
compte par colonne les valeurs non vides devenues NULL. Ce compteur sort dans
le journal du job. L'étape suivante est une quarantaine : les lignes
concernées partent dans une table à part, avec la raison du rejet, pour être
corrigées ou signalées à la source. Dans mon projet lakehouse, `cast` arrêtait
tout le traitement sur une seule valeur « x » parce que Spark 4 active le
mode ANSI par défaut ; un test le montre. »

**Question piège : « Pourquoi ne pas stocker le code commune en entier ? »**
Parce que c'est un identifiant, pas une quantité : on ne fait pas de somme de
codes communes, et l'entier perd les zéros au début (`01001`) et ne peut pas
représenter la Corse (`2A004`).
