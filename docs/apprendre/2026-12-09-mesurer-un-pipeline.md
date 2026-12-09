# Fiche : mesurer un pipeline de façon reproductible

## Le concept en une phrase

Un résultat est **reproductible** quand une commande documentée le
recalcule, avec la date, la version du code et l'environnement, et qu'une
autre personne obtient les mêmes volumes (les durées, elles, varient un
peu selon la machine).

## 1. Les trois familles de mesures

| Mesure | D'où elle vient | Ce qu'elle prouve |
|---|---|---|
| Durées | chronomètre autour de chaque étape | où passe le temps |
| Volumes | `SELECT count(*)` sur chaque table | rien n'est perdu ni dupliqué |
| Tests | `run_results.json` (dbt) et JUnit XML (pytest) | le résultat est correct |

## 2. Ce que fait chaque partie du code

**Chronométrer une étape** (`scripts/measure_pipeline.py`) :

```python
start = time.perf_counter()
completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
seconds = time.perf_counter() - start
if completed.returncode != 0:
    raise SystemExit(f"Step failed: {' '.join(command)}")
```

`perf_counter` est l'horloge de Python faite pour mesurer des durées. Si
l'étape échoue, on s'arrête : mesurer un pipeline cassé n'a pas de sens.

**Compter les nœuds dbt** (`src/factoryflow/measures.py`) :

```python
for result in run_results.get("results", []):
    node_type = result["unique_id"].split(".", 1)[0]   # "model", "test"…
    summary.setdefault(node_type, Counter())[result["status"]] += 1
```

dbt écrit un fichier `run_results.json` après chaque commande. Chaque
nœud a un identifiant comme `model.factoryflow.stg_machines` ; le premier
morceau donne son type. `Counter` compte les statuts (`success`, `pass`,
`fail`).

**Lire le rapport de pytest** : `pytest --junit-xml=fichier.xml` écrit un
XML dont la balise `testsuite` porte `tests`, `failures`, `errors`,
`skipped`. Réussis = tests − échecs − erreurs − ignorés.

**Pourquoi séparer le module et le script** : le module ne fait que des
calculs sur des données en entrée, on le teste avec de faux
`run_results.json` en quelques millisecondes. Le script, lui, lance les
outils et parle à la base.

## 3. Ce que les mesures ont appris

- Relancer le pipeline ne change aucun nombre de lignes : l'ingestion est
  **idempotente**.
- Sur 13 secondes, environ 10 sont le démarrage de dbt (chaque appel relit
  le projet). Avec 600 lignes, le traitement des données est négligeable.
  Il faut donc mesurer avant d'optimiser : accélérer la requête SQL ne
  gagnerait presque rien ici.
- Les chiffres de 290 lignes chargées se rapprochent du fichier source :
  305 = 290 + 5 doublons + 10 en quarantaine. Un chiffre qui ne se
  rapproche pas est un signal d'alerte.

## 4. Pourquoi c'est dans un portfolio de data engineer

Les écoles et les recruteurs demandent « quels résultats as-tu mesurés ? ».
Montrer un tableau daté, la commande qui le recalcule, et la CI qui le
republie à chaque modification, c'est la différence entre affirmer et
prouver.

## 5. Question d'entretien et réponse type

**Question : « Ton pipeline est lent. Comment t'y prends-tu ? »**

Réponse type : « Je commence par mesurer étape par étape, sur une base
connue, et je note l'environnement. Dans FactoryFlow, la mesure a montré
que l'essentiel du temps venait du démarrage de dbt, pas des requêtes :
4 appels à environ 2,4 s chacun. La piste est donc de réduire le nombre
d'appels ou le temps d'analyse du projet, pas de réécrire le SQL. Je
vérifie aussi que les volumes ne changent pas après l'optimisation, pour
ne pas gagner du temps en perdant des données. »

**Question piège : « Une seule mesure suffit ? »**

Non : une durée varie d'une exécution à l'autre, surtout sur une machine de
CI partagée. Il faut plusieurs exécutions et la médiane. C'est noté comme
limite dans `docs/results.md`.
