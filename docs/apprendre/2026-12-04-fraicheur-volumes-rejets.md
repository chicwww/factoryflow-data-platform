# Fiche : surveiller la santé de l'ingestion (fraîcheur, volumes, rejets)

## Le concept en une phrase

Avant de regarder **ce que disent** les données, on vérifie **qu'elles sont
bien arrivées** : récentes (fraîcheur), en quantité normale (volume), et sans
trop de lignes refusées (rejets). C'est ce qu'on appelle l'observabilité des
données.

## Les trois questions

1. **Fraîcheur** : quand la table a-t-elle été chargée pour la dernière fois ?
   Si le pipeline tourne chaque jour et que le dernier chargement date de
   trois jours, les graphiques montrent un passé dépassé sans prévenir.
2. **Volume** : combien de lignes sont arrivées ? Une chute brutale signale
   souvent un fichier tronqué ou une source en panne.
3. **Rejets** : combien de lignes la validation a-t-elle mises en
   quarantaine, et pour quel motif ? Un taux qui monte signale un problème
   chez le producteur des données.

## Ce que fait chaque partie du code

- **Source dbt `quarantine`** : on déclare à dbt que la table
  `raw.quarantine` existe, pour pouvoir l'utiliser avec `source('raw',
  'quarantine')` et la tester.
- **`stg_quarantine.sql`** : renomme `id` en `quarantine_id` et garde les
  colonnes utiles (on laisse de côté le JSON brut).
- **`mart_ingestion_health.sql`** :
  1. `loaded` : pour chaque table de staging, `count(*)` et
     `max(ingested_at)`, empilés avec `union all` ;
  2. `rejected` : nombre de rejets et dernier rejet par table ;
  3. jointure `left join` : une table sans rejet garde sa ligne, avec
     `coalesce(…, 0)` pour afficher 0 au lieu de vide ;
  4. `rejection_rate` = rejetées ÷ (chargées + rejetées), `null` si rien
     n'a été reçu (on ne divise pas par zéro).
- **`mart_quarantine_reasons.sql`** : `group by table_name, reason`.
- **`assert_ingestion_health_is_consistent.sql`** : un test dbt
  « singulier » est une requête qui doit renvoyer **zéro ligne**. Ici elle
  renvoie une ligne si un taux sort de [0, 1] ou si les deux marts ne donnent
  pas le même total.
- **`freshness_status(last_loaded_at, now)`** (Python) : « vide » si jamais
  chargé, « en retard » si plus vieux que 26 h, sinon « à jour ». `now` est
  un paramètre : le test peut choisir l'heure, au lieu de dépendre de
  l'horloge.
- **`add_freshness`** : ajoute deux colonnes (`age_hours`, `freshness`) à une
  **copie** du mart.

## Pourquoi c'est dans un portfolio de data engineer

Un data analyst consomme des tables ; un data engineer garantit qu'elles
sont à jour et complètes. Montrer qu'on mesure la fraîcheur et les rejets,
et qu'on les expose par la même chaîne testée que les autres chiffres
(dbt → marts → tableau de bord), montre qu'on pense « pipeline en
production » et pas seulement « script qui marche une fois ».

## Question d'entretien type

**« Comment savez-vous que les données de votre tableau de bord sont
fiables ? »**

Réponse type : « Je vérifie trois choses avant le contenu. La fraîcheur :
chaque table garde l'heure de chargement, et le tableau de bord signale
une table non chargée depuis plus de 26 heures, puisque le pipeline est
quotidien. Le volume : nombre de lignes chargées par table. Les rejets :
les lignes invalides ne sont pas supprimées mais mises en quarantaine avec
un motif ; je calcule un taux de rejet sur le total reçu. Ces chiffres
passent par dbt comme les autres, avec un test qui vérifie que le taux
reste entre 0 et 1. Limite connue : les doublons écartés ne sont pas encore
comptés. »

**Question piège : « Pourquoi ne pas diviser les rejets par les lignes
chargées ? »** — Parce que le taux doit dire « quelle part de ce qui est
arrivé a été refusée ». Avec 10 rejets et 290 chargées, c'est 10/300 =
3,3 %, pas 10/290 = 3,4 % ; l'écart grandit quand les rejets sont nombreux
(50 rejets sur 100 reçues : 50 %, et non 100 %).

## Mots à savoir expliquer

- **Quarantaine** : table où l'on range les lignes refusées, avec le motif,
  au lieu de les perdre.
- **Fraîcheur (freshness)** : âge de la dernière donnée chargée.
- **Test singulier dbt** : requête SQL qui doit renvoyer zéro ligne.
- **`TIMESTAMPTZ`** : date et heure avec fuseau horaire.
