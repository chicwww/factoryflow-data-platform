# Bilan de FactoryFlow, cache du tableau de bord et fiche d'entretien

Jour 25 de la feuille de route (fait le 2026-12-14). Dernier jour consacré
à FactoryFlow avant le projet `lakehouse-spark-medallion`.

## Ce qui a été construit

- **Cache des marts dans le tableau de bord** ([dashboard/app.py](../../dashboard/app.py)) :
  la lecture des sept marts passe par une fonction décorée par
  `st.cache_data(ttl=MARTS_CACHE_TTL)`, avec un `ttl` de dix minutes
  défini dans [dashboard_data.py](../../src/factoryflow/dashboard_data.py).
  L'argument de la fonction est une clé qui identifie la base
  (`hôte:port/base`), pour que deux bases ne partagent jamais la même
  entrée de cache. Cette tâche était inscrite au backlog depuis l'ADR 0005.
- **Deux tests `AppTest`** ([tests/test_dashboard_app.py](../../tests/test_dashboard_app.py)) :
  avec les marts construits, deux exécutions successives n'ouvrent qu'une
  connexion ; avec PostgreSQL injoignable, deux exécutions tentent deux
  connexions, donc l'échec n'est pas mis en cache. Le premier test a été
  vu en échec (`2 == 1`) en retirant le décorateur. Trois tests unitaires
  couvrent `load_marts`, `cache_key` et la règle « durée du cache
  inférieure à la limite de fraîcheur de 26 h ».
- **[Bilan du projet](../bilan.md)** : compétences montrées et fichiers qui
  les prouvent, résultats mesurés, les trois bugs réels trouvés, limites,
  pistes d'amélioration.
- **[Fiche d'entretien](../entretien.md)** : présentation en 30 secondes,
  douze questions probables avec une réponse appuyée sur un fichier du
  dépôt, pièges à éviter à l'oral.
- **[tests/test_review_docs.py](../../tests/test_review_docs.py)** : chaque lien
  relatif de ces deux pages doit exister, et chaque mesure écrite avec une
  unité (« 16,0 s », « 97,1 % », « 13 tables », « 78 tests ») doit figurer
  dans [results.md](../results.md). Vu en échec sur un lien cassé et sur
  une mesure modifiée.

## Pourquoi

Streamlit réexécute tout le script à chaque interaction : sans cache,
chaque rechargement relisait les sept tables. Les marts ne changent
qu'une fois par jour, donc un cache court ne coûte presque rien en
fraîcheur. Le bilan et la fiche d'entretien servent à présenter le projet
à un jury sans exagérer : chaque affirmation renvoie à un fichier ou à une
mesure, et un test vérifie ce lien.

## Mesures du jour

Avec les marts construits dans `factoryflow_test` : 133 tests, 131 réussis,
2 ignorés (Airflow absent de l'environnement, et un test de scoring prévu
pour une base sans marts), couverture des branches de 97,1 %. Le pipeline
n'a pas été chronométré de nouveau. Détails dans [results.md](../results.md).

## Sources

Lues le 2026-12-14.

- [Documentation Streamlit, st.cache_data](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data) :
  `ttl` accepte un nombre de secondes, une chaîne ou un `timedelta` ;
  `fonction.clear()` et `st.cache_data.clear()` vident le cache ; chaque
  appelant reçoit sa propre copie ; le cache est partagé par tous les
  utilisateurs par défaut (portée `global`). La page consultée correspond à
  la version 1.68.0 ; le projet épingle la 1.67.0, sans différence
  constatée pour ces paramètres dans les tests.
- [Documentation Streamlit, Caching overview](https://docs.streamlit.io/develop/concepts/architecture/caching).

La documentation lue ne dit pas si une exception levée dans une fonction
en cache est mise en cache : le comportement (pas de mise en cache) a été
vérifié par un test, pas par la documentation.

## Limites

- Un nouveau lot apparaît au plus dix minutes après son chargement, et
  l'étiquette de fraîcheur est calculée sur une copie qui peut avoir dix
  minutes.
- Aucun bouton pour vider le cache depuis la page.
- Le cache est global : acceptable pour une démonstration locale sans
  utilisateurs différents ; à revoir avant un usage partagé avec des droits.
- Le wiki GitHub n'est toujours pas initialisé : le workflow `Wiki` échoue
  tant que la première page n'est pas créée à la main.
