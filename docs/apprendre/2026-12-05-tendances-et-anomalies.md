# Fiche : tendance d'un taux et revue des anomalies

## Le concept en une phrase

Un chiffre isolé ne dit pas grand-chose : on veut savoir **s'il monte ou
baisse** (tendance, calculée avec une fonction de fenêtre SQL) et **quels
jours sortent de l'ordinaire** (anomalies), en gardant bien séparés les
faits mesurés et les signaux d'un modèle.

## 1. Le taux pondéré

Deux jours : 2 défauts sur 2 contrôles (100 %) et 0 sur 198 (0 %).
- Moyenne des taux : (100 % + 0 %) ÷ 2 = 50 %. Faux.
- Taux pondéré : (2 + 0) ÷ (2 + 198) = 1 %. Juste.

On additionne toujours les numérateurs et les dénominateurs **avant** de
diviser.

## 2. La fonction de fenêtre (window function)

```sql
sum(fail_count) over (
    order by production_date
    range between interval '6 days' preceding and current row
)
```

- `over (...)` : on calcule une somme **sans regrouper** les lignes ;
  chaque jour garde sa ligne et reçoit la somme de « sa » fenêtre.
- `order by production_date` : la fenêtre avance dans le temps.
- `range between interval '6 days' preceding and current row` : la
  fenêtre contient les jours compris entre J−6 et J, soit 7 jours de
  calendrier.
- Différence avec `rows between 6 preceding and current row` : `rows`
  prend les 6 **lignes** précédentes. S'il manque un jour, `rows` irait
  chercher un 8e jour en arrière ; `range` ne le fait pas.

Puis : taux sur 7 jours = défauts sur 7 jours ÷ contrôles sur 7 jours.

## 3. Ce que fait chaque partie du code

- **`stg_anomaly_scores.sql`** : lit `raw.anomaly_scores` et renomme la
  clé pour qu'elle ait le même nom que dans `mart_production_daily`.
- **`mart_defect_trend.sql`** : regroupe par jour, puis applique la
  fenêtre de 7 jours, puis calcule les deux taux (`null` si aucun contrôle).
- **`mart_anomaly_review.sql`** : joint chaque score aux chiffres du même
  jour et de la même machine ; `flagged_by` dit quelle méthode a signalé.
- **Tests singuliers** (une requête qui doit rendre zéro ligne) :
  - la tendance a les mêmes totaux que le mart journalier ;
  - un score n'est pas « périmé » (journée disparue ou quantité changée).
- **DAG Airflow** : `dbt run --exclude stg_anomaly_scores+` — le `+` veut
  dire « et tout ce qui en dépend ». On construit d'abord les faits, on
  note, puis `dbt build --select stg_anomaly_scores+` construit la partie
  qui dépend des scores.
- **`defect_trend_series`** (Python) : PostgreSQL renvoie les `numeric`
  sous forme de `Decimal` ; on les convertit en nombres pour la courbe, et
  un taux manquant reste manquant (pas 0 %).
- **`flagged_for_review`** : garde les jours signalés, triés du plus
  éloigné de la normale au moins éloigné.

## Pourquoi c'est dans un portfolio de data engineer

Cela montre trois réflexes attendus : savoir écrire du SQL analytique
(fenêtres), savoir **ordonner un pipeline** quand deux étapes dépendent
l'une de l'autre, et tester la **cohérence entre tables** (pas seulement
« la colonne n'est pas vide »).

## Questions d'entretien types

**« Quelle différence entre `GROUP BY` et une fonction de fenêtre ? »**

Réponse type : « `GROUP BY` réduit plusieurs lignes en une seule. Une
fonction de fenêtre calcule un agrégat sur un ensemble de lignes voisines
mais garde chaque ligne. Je m'en sers pour un taux glissant sur 7 jours :
chaque jour garde sa ligne et reçoit la somme des 7 derniers jours. J'utilise
`RANGE` avec un intervalle pour compter des jours de calendrier, pas des
lignes. »

**« Votre scoring lit un mart, et un autre mart lit le scoring. Comment
évitez-vous la boucle ? »**

Réponse type : « Je coupe en deux passages. Le premier `dbt run` exclut le
modèle qui lit les scores et tout ce qui en dépend. Ensuite le script de
scoring écrit ses résultats. Enfin `dbt build --select
stg_anomaly_scores+` construit et teste la partie restante. Un test vérifie
qu'aucun score n'est périmé, et il ne tourne qu'après le scoring pour ne
pas bloquer le pipeline. »

**Question piège : « Votre tableau montre 5 anomalies sur 15 jours, votre
usine a-t-elle un problème ? »** — Non : ce sont des données synthétiques,
et avec 3 jours par machine la moyenne de référence repose sur 2 valeurs,
donc le z-score devient énorme pour de petits écarts. C'est une démonstration
de la méthode ; il faudrait des semaines d'historique pour une référence
fiable.

## Mots à savoir expliquer

- **Fonction de fenêtre** : calcul sur des lignes voisines, sans les
  regrouper.
- **Taux pondéré** : on additionne avant de diviser.
- **Score périmé** : résultat calculé sur des données qui ont changé depuis.
- **Sélecteur dbt `modele+`** : le modèle et tout ce qui en dépend.
