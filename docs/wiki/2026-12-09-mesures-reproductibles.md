# Des mesures reproductibles : durées, volumes et tests

Jour 20 de la feuille de route (fait le 2026-12-09). Résultats mesurés et
reproductibilité.

## Ce qui a été construit

- **`src/factoryflow/measures.py`** : lit ce que les outils écrivent déjà,
  sans lancer de processus ni ouvrir de base, ce qui le rend testable seul.
  - `summarize_dbt_results` compte les nœuds de `run_results.json` par type
    (premier morceau de `unique_id`, par exemple `model` ou `test`) et par
    statut (`success`, `pass`, `fail`…) ;
  - `merge_dbt_summaries` additionne les deux `dbt build` du pipeline ;
  - `summarize_junit` lit les totaux d'un rapport JUnit XML de pytest et en
    déduit les tests réussis ;
  - `render_markdown` produit les tableaux à coller dans `docs/results.md`.
- **`tests/test_measures.py`** : 5 tests (comptage dbt, addition de deux
  builds, totaux JUnit, contenu du rapport, rapport sans pytest).
- **`scripts/measure_pipeline.py`** : relance les six étapes de
  `make dbt-build` dans le même ordre et chronomètre chacune (horloge
  murale, `time.perf_counter`). Il lit `run_results.json` juste après
  chaque `dbt build`, compte les lignes des tables brutes et de chaque
  mart, et lance pytest avec `--junit-xml` si on lui passe `--pytest`.
  `--reset` supprime d'abord les schémas `raw` et ceux de dbt pour mesurer
  sur une base vide (à réserver à une base locale ou de CI). Le script
  s'arrête avec un message si une étape échoue : une mesure d'un pipeline
  cassé ne serait pas un résultat.
- **`make measure`** : la commande unique pour reproduire les chiffres.
- **CI** : le job `demo` lance le script après les deux `make demo` et
  ajoute les tableaux au résumé du job (fichier `GITHUB_STEP_SUMMARY`),
  visible sur la page de chaque exécution.
- **`docs/results.md`** et **README** : nouvelle section de mesures datée
  et chiffres du README remplacés (ils dataient de la phase 1).

## Résultats mesurés

| | Local, base vide | Local, relance | CI n° 24 (3e passage) |
|---|---|---|---|
| Durée totale | 14,0 s | 12,9 s | 14,0 s |
| Modèles dbt réussis | 17 | 17 | 17 |
| Tests dbt réussis | 78 | 78 | 78 |
| `raw.production_events` | 290 | 290 | 290 |
| `raw.quarantine` | 19 | 19 | 19 |

Environnements : local avec Python 3.13.18 et PostgreSQL 16.15 (paquet
Ubuntu) ; CI avec Python 3.12.16 et PostgreSQL 16.16 en conteneur.
pytest en local : 65 tests, 62 réussis, 3 ignorés (dépendent d'Airflow ou
des marts de la base de test), 0 échec. Exécution CI :
<https://github.com/chicwww/factoryflow-data-platform/actions/runs/48396818911>

Deux constats tirés des mesures, et non supposés à l'avance :

1. **La relance ne change aucun volume.** L'ingestion est idempotente et
   les marts sont reconstruits, pas complétés.
2. **Le temps est surtout du démarrage de dbt.** `dbt parse` seul prend
   2,3 à 2,4 s ; un `dbt build` complet annonce `elapsed_time` = 2,6 s dans
   `run_results.json` pour environ 5 s d'horloge murale. Avec quatre appels
   à dbt, cela fait environ 10 des 13 secondes. L'ingestion et la notation
   prennent 0,1 à 0,2 s chacune sur environ 600 lignes.

Le rapprochement avec les fichiers source est écrit dans `docs/results.md` :
305 événements de production dans le CSV = 290 chargés + 5 doublons ignorés
+ 10 en quarantaine. L'ancien tableau de la phase 2 (294 chargés) portait sur
une version antérieure de l'échantillon.

## Pourquoi

Un portfolio qui affiche « pipeline rapide et fiable » sans chiffres ne
prouve rien. Un script qui reproduit les chiffres, avec la date, le commit et
l'environnement, permet à un relecteur de vérifier et de comparer après un
changement. Lire les artefacts existants (`run_results.json`, JUnit XML)
plutôt qu'analyser la sortie texte des outils évite de dépendre d'un format
d'affichage qui peut changer.

## Limites

- Une seule exécution par environnement : pas encore de médiane ni
  d'écart. Les machines de la CI sont partagées, leur durée varie.
- L'échantillon est petit à dessein ; ces chiffres ne disent rien du
  comportement à grande échelle (sujet du projet Spark qui suit).
- `run_results.json` est réécrit à chaque appel de dbt (constaté en local :
  après le second build il ne contient plus que 8 nœuds). Le script le lit
  donc après chaque build ; la page de documentation de dbt ne le dit pas
  explicitement.
- Le temps de démarrage de dbt n'a pas été optimisé ; c'est une piste
  possible (moins d'appels, ou analyse partielle), à mesurer avant de
  conclure.

## Sources

- dbt, fichier `run_results.json` (champs `unique_id`, `status`,
  `execution_time`, `elapsed_time`), consulté le 2026-12-09 :
  <https://docs.getdbt.com/reference/artifacts/run-results-json>
- pytest, création d'un fichier JUnit XML avec `--junit-xml=path`,
  consulté le 2026-12-09 :
  <https://docs.pytest.org/en/stable/how-to/output.html>
- GitHub Actions, résumé de job avec `GITHUB_STEP_SUMMARY` (Markdown ajouté
  au fichier, 1 Mio au plus par étape), consulté le 2026-12-09 :
  <https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands>
- Commande unique et fraîcheur :
  [page du jour 19](2026-12-08-make-demo-et-fraicheur-airflow.md)
