# Un README de niveau recruteur, gardé fidèle par un test

Jour 24 de la feuille de route (fait le 2026-12-13). Documentation finale de
FactoryFlow.

## Ce qui a été construit

- **[README](../../README.md) réécrit** dans l'ordre où un lecteur pressé
  cherche l'information : ce que fait le projet en un paragraphe, le
  problème, l'architecture (un diagramme Mermaid et une ligne par
  composant), les décisions (tableau des ADR), la commande unique
  `make demo`, les résultats mesurés, la CI (les cinq jobs et ce qu'ils
  vérifient), les versions épinglées, des captures du tableau de bord,
  l'arborescence, les limites et la documentation.
- **Lignes de statut retirées** : l'ancien README annonçait encore
  « Phase 1 complete » et « Phase 2 complete » alors que les phases 1 à 6
  sont faites. Le paragraphe « Next steps » renvoyait aussi à la phase 2.
- **Badge CI** en haut de page, au format décrit par la documentation
  GitHub, limité à la branche `main`.
- **Nouvelle mesure** dans [docs/results.md](../results.md) : pipeline
  complet en 16,0 s sur base vide, 17 modèles et 78 tests dbt, mêmes volumes
  que le 9 décembre ; 128 tests pytest après l'ajout du test du README, 125
  réussis et 3 ignorés, couverture de 94,7 %.
- **`tests/test_readme.py`** (39 tests, sans base de données) :
  - les cinq sections obligatoires existent et ne sont pas vides ;
  - aucune ligne « Status: Phase » ne revient ;
  - la section Architecture contient un bloc Mermaid ;
  - chaque lien relatif pointe vers un fichier qui existe ;
  - chaque `make <cible>` citée existe dans le `Makefile` ;
  - le tableau des versions est identique aux épinglages de
    `requirements.txt` et `requirements-airflow.txt` ;
  - chaque nombre de la section « Measured results » figure dans
    `docs/results.md`.

## Pourquoi

Le README est la première page qu'ouvre un jury ou un recruteur. Il doit
répondre en une minute à trois questions : quel problème, comment c'est
construit, comment le lancer. Un README faux est pire qu'un README court :
l'ancien affichait un statut de phase dépassé depuis un mois.

Le dernier contrôle applique un critère du backlog (« All numbers in the
README trace back to docs/results.md ») : un chiffre ne peut entrer dans le
README que s'il a d'abord été mesuré et écrit dans `docs/results.md`.

## Vérifications faites dans la session

- Avant la réécriture, le nouveau test échouait sur l'ancien README (6 échecs :
  sections manquantes, statut de phase, pas de diagramme, pas de tableau des
  versions, pas de section de résultats).
- Après la réécriture, trois erreurs provoquées exprès sont détectées :
  version de pandas changée en 3.1.2, durée changée en 16,4 s, cible
  `make halt` inexistante. README remis ensuite.
- Le diagramme Mermaid du README a été rendu localement avec `mmdc` pour
  vérifier qu'il se lit.
- Mesure `python scripts/measure_pipeline.py --reset --pytest` (Python
  3.13.18, PostgreSQL 16.15 sans Docker) et `pytest --cov` : 125 réussis,
  3 ignorés, 94,7 %. Ruff sans erreur.
- CI GitHub Actions run n° 31 verte (5 jobs) sur le commit du README :
  https://github.com/chicwww/factoryflow-data-platform/actions/runs/49159033850

## Sources (lues le 2026-12-13)

- [GitHub Docs, Adding a workflow status badge](https://docs.github.com/actions/managing-workflow-runs/adding-a-workflow-status-badge) :
  motif `https://github.com/OWNER/REPOSITORY/actions/workflows/WORKFLOW-FILE/badge.svg`
  et paramètre `?branch=`.
- [GitHub Docs, Creating diagrams](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams) :
  GitHub affiche les blocs Mermaid dans les fichiers Markdown (déjà cité dans
  `docs/architecture.md`).

## Limites

- Le test des nombres vérifie qu'un nombre du README apparaît quelque part
  dans `docs/results.md`, pas qu'il y a le même sens. Un petit nombre comme 3
  ou 5 passe presque toujours ; le contrôle est utile surtout pour les
  durées, les volumes et les pourcentages.
- La liste des sections obligatoires est la nôtre ; elle ne garantit pas que
  le texte est clair. Une relecture par une autre personne reste à faire.
- Le README est en anglais, comme le reste de la documentation technique du
  dépôt ; les pages de wiki et les fiches restent en français.
- Le lien du badge n'a pas pu être ouvert depuis la session (github.com
  refusé par le réseau de la session) ; son affichage est à confirmer sur la
  page du dépôt.
- La publication du wiki n'est toujours pas faite : le wiki GitHub n'a pas
  été initialisé (action à faire par Francisca, voir jour 17).
