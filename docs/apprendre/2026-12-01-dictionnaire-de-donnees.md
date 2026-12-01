# Fiche : un dictionnaire de données qui ne ment pas

## Le concept en une phrase

Un dictionnaire de données dit, pour chaque table et chaque colonne, son type
et sa signification ; on le **génère** à partir du code (ici dbt) au lieu de
l'écrire à la main, pour qu'il reste vrai quand le code change.

## Ce que fait chaque partie

- **Les fichiers YAML dbt** (`dbt/models/*/_factoryflow__*.yml`) : c'est la
  source de vérité des descriptions. Chaque colonne a une ligne
  `description:`. Les tests (`unique`, `not_null`…) restent au même endroit.
- **`dbt docs generate`** : dbt écrit deux fichiers dans `dbt/target/`.
  - `manifest.json` : tout le projet tel que dbt le comprend (modèles, YAML,
    descriptions, couche de chaque modèle).
  - `catalog.json` : ce que la base contient vraiment, lu dans PostgreSQL
    (nom, type et position de chaque colonne).
- **`collect_relations`** : pour chaque table ou vue du catalogue, prend les
  colonnes **dans l'ordre de la base** et va chercher leur description dans
  le manifeste. Le type vient donc de la base, pas d'une saisie.
- **`find_problems`** : deux erreurs possibles.
  1. une colonne existe en base mais n'a pas de description ;
  2. une colonne est décrite dans le YAML mais n'existe plus en base
     (renommée ou supprimée dans le SQL).
- **`render`** : transforme le tout en tableaux Markdown, par couche :
  sources, staging, intermediate, marts.
- **`--check` en CI** : régénère le texte en mémoire et le compare au fichier
  commité. S'ils diffèrent, le job échoue avec le message « lancer
  make data-dictionary ».

## Pourquoi c'est dans un portfolio de data engineer

- Un data engineer livre des tables à d'autres personnes (analystes, data
  scientists). Sans dictionnaire, chacun devine ce que veut dire une colonne,
  et deux personnes calculent deux taux de défaut différents.
- Montrer un dictionnaire **vérifié automatiquement** prouve qu'on pense à la
  documentation comme à du code : versionnée, testée, en CI.
- Exemple concret du projet : `defect_rate` vaut null quand il n'y a eu aucun
  contrôle. Ce n'est pas 0. Le dictionnaire le dit, et un tableau de bord qui
  afficherait 0 % serait faux.

## Question d'entretien ou de jury, et réponse type

**Question :** « Comment garantissez-vous que la documentation de vos tables
reste à jour ? »

**Réponse type :** « Je ne l'écris pas à côté du code, je la génère depuis le
code. Dans mon projet FactoryFlow, les descriptions sont dans les fichiers YAML
de dbt, à côté des tests. Un script croise le manifeste de dbt, qui contient
les descriptions, et le catalogue, qui contient les colonnes réelles de
PostgreSQL. La CI échoue si une colonne n'a pas de description, si une colonne
décrite n'existe plus, ou si le fichier commité n'est plus identique au
résultat généré. La documentation ne peut donc pas dériver sans que la CI le
signale. »

**Question de relance possible :** « Quelle est la différence entre
`manifest.json` et `catalog.json` ? »

**Réponse :** « Le manifeste décrit le projet tel qu'il est écrit : modèles,
dépendances, YAML. Le catalogue décrit la base telle qu'elle est après
exécution : colonnes et types réels. Le manifeste existe sans base ; le
catalogue a besoin d'une base construite. »

## À retenir

- Source de vérité unique : le YAML dbt.
- Types : lus dans la base, jamais recopiés.
- La CI casse si la doc ment.
