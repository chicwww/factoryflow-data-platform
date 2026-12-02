# Fiche : un tableau de bord qui ne lit que les marts

## Le concept en une phrase

Le tableau de bord est le dernier maillon du pipeline : il **affiche** des
tables déjà calculées et testées (les marts dbt) et ne refait aucun calcul
métier sur les données brutes.

## Rappel : les couches du projet

1. `raw` : les lignes ingérées telles quelles (après validation).
2. `staging` : nettoyage et renommage, une vue par table brute.
3. `intermediate` : jointures et agrégats intermédiaires.
4. `marts` : les tables finales, une ligne = une chose claire (une machine
   un jour, un produit, une machine). C'est ce que lit le tableau de bord.

## Ce que fait chaque partie du code

- **`MART_QUERIES`** (dans `dashboard_data.py`) : un dictionnaire
  `nom du mart → requête SQL`. C'est la liste blanche : le tableau de bord ne
  peut rien lire d'autre.
- **`load_mart(conn, name)`** :
  1. si `name` n'est pas dans la liste, erreur `KeyError` ;
  2. sinon exécute la requête et met le résultat dans un DataFrame pandas ;
  3. si la table n'existe pas encore, lève `MartsNotBuiltError` (message :
     lancer dbt build).
- **`summarize_production(daily)`** : calcule les 4 chiffres du haut de page.
  Le taux de défauts global = total des échecs ÷ total des contrôles.
- **`dashboard/app.py`** : la page. Elle se connecte, charge les trois marts,
  affiche les indicateurs (`st.metric`) et les tableaux (`st.dataframe`).
  Si la base ne répond pas : `st.error` ; si les marts manquent :
  `st.warning`. Dans les deux cas, `st.stop()` arrête la page proprement.
- **`AppTest`** (dans `tests/test_dashboard_app.py`) : outil de Streamlit qui
  exécute la page **sans navigateur** et permet de lire ce qu'elle a affiché
  (`at.metric[0].value`, `at.error[0].value`…).

## Un piège évité : la moyenne des taux

Deux journées : 2 contrôles dont 2 échecs (100 %), puis 198 contrôles sans
échec (0 %). La moyenne des deux taux donne 50 %. Le vrai taux est
2 ÷ 200 = 1 %. On additionne donc d'abord les compteurs, puis on divise.
Un test vérifie exactement cet exemple.

## Pourquoi c'est dans un portfolio de data engineer

- Cela montre la **séparation des responsabilités** : dbt calcule, le tableau
  de bord affiche. Un chiffre a une seule définition, au même endroit.
- La règle « marts uniquement » est **vérifiée par un test**, pas seulement
  écrite dans le README.
- Le tableau de bord est **testé en CI** comme du code, y compris ses cas
  d'erreur. Beaucoup de projets de portfolio n'ont aucun test sur la partie
  visualisation.

## Question d'entretien ou de jury, et réponse type

**Question :** « Pourquoi votre tableau de bord ne lit-il pas directement les
tables brutes ? Ce serait plus simple. »

**Réponse type :** « Parce que les règles métier, comme le calcul du taux de
défauts ou le traitement des jours sans contrôle, sont écrites une seule fois
dans les modèles dbt, testées et documentées. Si le tableau de bord relisait
les tables brutes, il refairait ces calculs à sa façon et on finirait avec
deux chiffres différents pour le même indicateur. Dans FactoryFlow, la couche
d'accès du tableau de bord a une liste blanche des trois marts, et un test
vérifie que chaque requête vise uniquement le schéma des marts. »

**Question de relance possible :** « Comment testez-vous une application
Streamlit ? »

**Réponse :** « Avec `AppTest`, fourni par Streamlit : il exécute le script
sans navigateur et donne accès aux éléments affichés. Je teste trois cas :
base injoignable, marts absents, marts construits. Les deux premiers doivent
afficher un message clair au lieu d'une erreur ; le dernier doit afficher les
indicateurs et les trois tableaux. Le cas « marts construits » tourne en CI
juste après `dbt build`. »

## À retenir

- Le tableau de bord affiche, il ne calcule pas les règles métier.
- Un taux global se calcule à partir des totaux, pas en moyennant des taux.
- Inconnu n'est pas zéro : sans contrôle, on affiche « n/d ».
