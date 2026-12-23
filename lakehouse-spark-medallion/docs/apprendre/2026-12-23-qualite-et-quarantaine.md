# Les règles de qualité et la quarantaine (jour 34)

## Le concept en deux phrases

Une **règle de qualité** dit à quoi ressemble une ligne correcte : « la date
existe », « la gravité vaut 1, 2, 3 ou 4 ». Une ligne qui ne respecte pas une
règle bloquante ne va pas dans la table propre : elle va dans une **table de
quarantaine**, avec la raison écrite à côté.

Image simple : un contrôle à l'entrée d'un entrepôt. Les colis abîmés ne sont
pas jetés, ils sont posés sur une étagère à part avec une étiquette « carton
déchiré ». On peut les réparer et les remettre dans le circuit.

## Les deux niveaux

- **Rejet** : la ligne est inutilisable (pas de numéro d'accident, date du
  30 février). Elle part en quarantaine.
- **Alerte** : la ligne est bizarre mais sans doute vraie (limitation à
  300 km/h). Elle reste dans la table, on compte seulement le problème.

## Ce que fait chaque partie du code (`src/lakehouse/quality.py`)

- `Rule` : une petite fiche avec un nom (`date_invalide`), un niveau, une
  phrase d'explication et `check`, la condition d'une ligne correcte.
- `keys_present(keys)` : construit la règle « clé renseignée » pour n'importe
  quelle table.
- `TABLE_RULES` : les règles propres à chaque table, rangées dans un
  dictionnaire, faciles à relire.
- `violated(rules)` : pour chaque ligne, fabrique la liste des règles
  violées. `when(non correcte, nom)` donne le nom ou NULL ; `array(...)`
  met tout dans un tableau ; `array_compact` retire les NULL. Une ligne
  correcte a donc un tableau vide.
- `apply_rules(df, rules)` : ajoute cette liste, sépare les lignes au tableau
  vide (table argent) des autres (quarantaine), et compte chaque règle avec
  `explode` puis `groupBy`.

Dans `silver.py`, `build_silver` fait dans l'ordre : typer, appliquer les
règles, dédoublonner les lignes correctes, écrire `silver/` et
`quarantine/`. Les lignes perdues lors d'un conflit de clé (jour 33) vont
aussi en quarantaine, avec le motif `conflit_de_cle`.

## Deux pièges à savoir expliquer

1. **NULL n'est pas faux.** En SQL, `NULL entre -90 et 90` ne vaut ni vrai ni
   faux : il vaut NULL. Si on écrit « si c'est vrai, rien, sinon erreur »,
   toutes les latitudes non renseignées deviennent des erreurs. Le code dit
   explicitement : condition inconnue = règle respectée (`coalesce(..., True)`).
   Un test le vérifie.
2. **L'écrasement dynamique laisse les vieilles partitions.** Spark ne
   remplace que les années qui reçoivent des lignes. Si on corrige les
   erreurs de 2019, la quarantaine de 2019 n'a plus de lignes… et l'ancienne
   reste. On supprime donc d'abord les dossiers des années retraitées.

## Pourquoi c'est dans un portfolio de data engineer

Un data analyst nettoie souvent « à la main » et supprime les lignes
gênantes. Un data engineer construit un pipeline qui tourne seul chaque nuit :
il doit décider **à l'avance** quoi faire d'une mauvaise ligne, ne jamais la
perdre sans trace, et pouvoir dire « cette nuit, 2 125 lignes ont été mises de
côté, voici pourquoi ». C'est ce qu'on appelle l'observabilité de la qualité
des données (comme Great Expectations ou les tests dbt, ici écrit en PySpark
pour comprendre le principe).

## Question d'entretien et réponse type

**« Que fais-tu d'une ligne invalide dans ton pipeline ? »**

> Je ne la supprime pas et je n'arrête pas tout le traitement. Chaque règle a
> un nom et un niveau. Une règle bloquante envoie la ligne dans une table de
> quarantaine, avec toutes ses colonnes et la liste des règles violées, pour
> pouvoir la corriger et la rejouer. Une règle d'alerte laisse la ligne dans
> la table et alimente un compteur. À chaque lancement, j'affiche le nombre de
> lignes par règle : une hausse brutale signale un changement dans la source.
> Je fais attention aux valeurs NULL, qui veulent dire « non renseigné » et
> pas « faux ».

**Question piège : « Pourquoi ne pas simplement filtrer avec `where` ? »**

> Parce que `where` jette les lignes sans laisser de trace : on ne sait plus
> combien il y en avait ni pourquoi. Et si la règle était trop stricte, on ne
> peut pas les récupérer sans relancer depuis la source.
