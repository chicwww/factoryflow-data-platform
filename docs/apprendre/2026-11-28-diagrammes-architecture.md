# Fiche d'apprentissage : dessiner une architecture de données

## Le concept en une phrase

Un diagramme d'architecture montre d'où viennent les données, par quelles
étapes elles passent et où elles arrivent. Mermaid permet de l'écrire en
texte dans un fichier Markdown ; GitHub le transforme en dessin.

## Les trois diagrammes, et ce qu'ils racontent

| Diagramme | Question à laquelle il répond |
|---|---|
| Flux de données (`flowchart LR`) | Par où passe une ligne de donnée, du fichier CSV jusqu'au score d'anomalie ? |
| DAG Airflow (`flowchart LR`) | Dans quel ordre les tâches s'exécutent-elles chaque jour ? |
| Modèle physique (`erDiagram`) | Quelles tables existent, quelles colonnes, et comment sont-elles liées ? |

## Lire la syntaxe Mermaid

```text
flowchart LR                     -> graphe de gauche (Left) à droite (Right)
    ING["ingest.py"]             -> une boîte : identifiant + texte affiché
    Q[("quarantine")]            -> forme de cylindre = une table / un stockage
    ING -->|invalid rows| Q      -> une flèche avec une étiquette
    MART -.-> DASH               -> flèche en pointillés (prévu, pas construit)
    subgraph PG["PostgreSQL"]    -> un cadre qui regroupe des boîtes
    classDef planned stroke-dasharray: 5 5   -> un style « pointillés »
    class DASH planned           -> applique ce style à une boîte
```

```text
erDiagram
    machines ||--o{ production_events : "produces"
```

`||--o{` se lit : **une** machine (`||`) est liée à **zéro, une ou
plusieurs** lignes de production (`o{`). Dans chaque table, `PK` marque la
clé primaire et `FK` la clé étrangère.

## Ce que fait le test `tests/test_architecture_doc.py`

1. `tables_from_sql` cherche chaque `CREATE TABLE IF NOT EXISTS raw.xxx (...)`
   avec une expression régulière et garde le premier mot de chaque ligne :
   le nom de la colonne.
2. `tables_from_diagram` cherche le bloc `erDiagram` dans la doc, puis chaque
   entité `nom { ... }`, et garde le deuxième mot de chaque ligne (la ligne
   s'écrit `type nom PK`).
3. Les tests comparent les deux dictionnaires. Si quelqu'un ajoute une
   colonne dans le SQL sans mettre à jour le dessin, le test échoue en CI.
4. Un petit test sur un exemple minuscule vérifie que les deux fonctions de
   lecture marchent, indépendamment des vrais fichiers.

## Pourquoi c'est dans un portfolio de data engineer

C'est la première chose qu'un jury ou un recruteur regarde : « montrez-moi
votre architecture ». Un data engineer conçoit un système de bout en bout ;
le diagramme prouve qu'on en a une vue d'ensemble. Le test qui garde la doc à
jour montre en plus qu'on traite la documentation comme du code.

## Questions d'entretien et réponses types

**« Présentez-moi l'architecture de votre projet en deux minutes. »**
« Des fichiers synthétiques arrivent chaque jour. Un script Python les valide
ligne par ligne : les lignes correctes vont dans le schéma `raw` de
PostgreSQL, les autres dans une table de quarantaine avec la raison du rejet.
dbt transforme ensuite les données en trois couches : staging, intermediate
et marts. Un module de scoring lit le mart de production journalière, calcule
un z-score puis un IsolationForest, et écrit les résultats dans une table
séparée. Airflow enchaîne tout ça chaque jour, et une CI GitHub Actions
rejoue les tests à chaque push. »

**« Pourquoi les scores d'anomalie ne sont-ils pas dans les marts ? »**
« Parce qu'un score de modèle n'est pas un fait métier vérifié. Je le garde
dans sa propre table pour qu'il ne se mélange jamais aux indicateurs de
reporting ; c'est une piste pour un humain, pas un verdict. »

**« Comment évitez-vous que la documentation devienne fausse ? »**
« Le diagramme est en texte, donc versionné avec le code. Et un test compare
le diagramme entité-relation au fichier `schema.sql` : s'ils divergent, la CI
échoue. »

## À retenir

- Flux de données, orchestration, modèle physique : trois vues différentes.
- Trait plein = existe ; pointillés = prévu. Ne jamais dessiner comme fait ce
  qui ne l'est pas.
- Une doc testée reste vraie plus longtemps qu'une doc relue à la main.
