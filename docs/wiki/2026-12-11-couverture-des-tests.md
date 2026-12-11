# Couverture des tests avec pytest-cov dans la CI

Jour 22 de la feuille de route (fait le 2026-12-11). Qualité du code et
intégration continue.

## Ce qui a été construit

- **`pytest-cov==7.1.0`** ajouté à `requirements.txt`. Il installe
  coverage.py (7.18.0 le jour de l'installation).
- **Configuration dans `pyproject.toml`** (`[tool.coverage.run]` et
  `[tool.coverage.report]`) :
  - `source = ["src/factoryflow"]` : seul le paquet du pipeline est mesuré ;
  - `branch = true` : la couverture compte aussi les branches (`if` vrai et
    faux), pas seulement les lignes ;
  - `show_missing = true` et `precision = 1` : numéros de lignes manquantes
    et pourcentage à une décimale ;
  - `fail_under = 92` : pytest échoue si la couverture totale passe sous
    92 %.
- **`make coverage`** : `pytest --cov --cov-report=term-missing:skip-covered`
  (les fichiers couverts à 100 % sont masqués pour aller à l'essentiel).
- **Job CI `tests`** : même commande, plus
  `--cov-report=markdown-append:"$GITHUB_STEP_SUMMARY"`, qui ajoute le
  tableau au résumé visible sur la page de chaque exécution.
- **Six nouveaux tests**, écrits après lecture du rapport (voir plus bas).
- `.gitignore` ignore `.coverage`, `coverage.xml` et `htmlcov/` ;
  `make clean` supprime `.coverage`.

## Résultats mesurés (local, Python 3.13.18, PostgreSQL 16)

| | Avant les nouveaux tests | Après |
|---|---|---|
| Tests pytest | 62 réussis, 3 ignorés | 68 réussis, 3 ignorés |
| Couverture totale (lignes + branches) | 89,9 % | 94,7 % |
| `ingest.py` | 88,0 % | 96,2 % |
| `generator.py` | 87,0 % | 100 % |
| `scoring.py` | 73,8 % | 73,8 % |

Vérifié aussi : avec `--cov-fail-under=95`, pytest s'arrête avec le code 1
et le message « Coverage failure: total of 89.9 is less than
fail-under=95.0 ». Le seuil bloque donc vraiment la CI.

## Ce que le rapport a révélé

Le rapport `term-missing` donne les lignes jamais exécutées. Les trous
d'`ingest.py` et de `generator.py` étaient des cas limites réels, sans test :

1. `parse_timestamp` avec une valeur illisible, `None` ou une date
   antérieure à 2000 (traitée comme horodatage corrompu) ;
2. `_row_reference` quand la ligne n'a pas d'identifiant : la référence de
   quarantaine devient une empreinte SHA-256 stable, indépendante de
   l'ordre des colonnes ;
3. une machine sans nom mise en quarantaine, et pas deux fois si le même
   fichier est relu (`ON CONFLICT DO NOTHING`) ;
4. une maintenance sur une machine inconnue ou avec une date de fin
   illisible ;
5. l'aller-retour `write_dataset_to_csv` puis `read_csv` (mêmes lignes,
   mêmes colonnes, même ordre) ;
6. une table vide écrite comme fichier vide et relue comme zéro ligne.

Aucun bogue n'a été trouvé : les six tests passent sur le code existant.
Leur intérêt est de figer ce comportement pour les modifications futures.

## Pourquoi ces choix

- **Branches plutôt que lignes seules** : une ligne `if x:` est « couverte »
  même si le cas `else` n'est jamais testé. La couverture par branches
  montre ces chemins oubliés (colonne `BrPart`).
- **Seuil un peu sous la mesure** (92 % pour 94,7 %) : il empêche une
  baisse nette sans casser la CI pour un petit refactoring. On le relève à
  la main quand de nouveaux tests le permettent (effet cliquet).
- **Pas de `addopts` dans `pyproject.toml`** : le job `airflow` lance pytest
  sans pytest-cov installé ; une option `--cov` globale le ferait échouer.

## Limites

- `scoring.py` reste à 73,8 % dans le job `tests` : la fonction qui lit les
  marts et écrit les scores n'est testée que dans le job `dbt`, après
  `dbt build`, et ce job ne mesure pas la couverture. Combiner les deux
  mesures (`coverage combine`) est possible mais non fait.
- Les scripts de `scripts/`, le DAG et le tableau de bord ne sont pas
  mesurés : ils sont testés par d'autres jobs (`demo`, `airflow`, `dbt`).
- Le premier passage de la CI (run
  n° 27) a échoué à cause d'une panne de Docker Hub (erreurs 500 et 504 au
  téléchargement de l'image `postgres:16`), pas à cause du code ; les jobs
  ont été relancés et la deuxième tentative est verte (5 jobs). Le job
  `tests` y mesure la même couverture qu'en local : 94,7 %, 68 tests
  réussis et 3 ignorés, sous Python 3.12 :
  <https://github.com/chicwww/factoryflow-data-platform/actions/runs/48867950247>
- Une couverture élevée ne prouve pas que les tests vérifient les bons
  résultats : elle dit seulement quel code a été exécuté.

## Sources

- pytest-cov, options et types de rapports :
  <https://pytest-cov.readthedocs.io/en/stable/config.html>
- pytest-cov, journal des versions (7.1.0 du 2026-03-21) :
  <https://pytest-cov.readthedocs.io/en/latest/changelog.html>
- coverage.py, référence de configuration (`[tool.coverage]`, `branch`,
  `source`, `fail_under`, `precision`) :
  <https://coverage.readthedocs.io/en/latest/config.html>
- Résumé d'un job GitHub Actions (`GITHUB_STEP_SUMMARY`) :
  <https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands>
