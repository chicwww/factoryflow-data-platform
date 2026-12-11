# Fiche : la couverture des tests

## Le concept en une phrase

La **couverture** mesure la part du code qui a été exécutée pendant les
tests. Elle ne dit pas si le code est juste ; elle dit quel code n'a
**jamais** été essayé.

## 1. Lignes et branches

```python
def parse_timestamp(value):
    try:
        ts = datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None              # exécutée seulement si la valeur est illisible
    if ts.year < 2000:
        return None              # exécutée seulement pour une date trop ancienne
    return ts
```

- **Couverture des lignes** : chaque ligne a-t-elle tourné au moins une fois ?
- **Couverture des branches** : chaque `if` a-t-il été vu **vrai et faux** ?

Un test avec une seule date valide exécute la plupart des lignes mais
laisse deux chemins de côté. Le rapport les montre.

## 2. Lire le rapport

```
Name                     Stmts   Miss Branch BrPart  Cover   Missing
src/factoryflow/ingest.py  162     16     46      9  88.0%   62-63, 116-127, ...
```

| Colonne | Sens |
|---|---|
| `Stmts` / `Miss` | instructions au total / jamais exécutées |
| `Branch` / `BrPart` | branches au total / branches dont un seul côté a été vu |
| `Missing` | numéros des lignes à regarder |

On ouvre le fichier aux lignes indiquées et on se demande : « ce cas
peut-il arriver en vrai ? ». Si oui, on écrit un test.

## 3. Ce que fait chaque partie de la configuration

Dans `pyproject.toml` :

```toml
[tool.coverage.run]
source = ["src/factoryflow"]   # ce qu'on mesure : le code du pipeline
branch = true                  # compter aussi les branches

[tool.coverage.report]
show_missing = true            # afficher les lignes manquantes
precision = 1                  # 94.7 % au lieu de 95 %
fail_under = 92                # en dessous : échec
```

Dans la CI :

```bash
pytest -v --cov \
  --cov-report=term-missing:skip-covered \
  --cov-report=markdown-append:"$GITHUB_STEP_SUMMARY"
```

- `--cov` seul : utiliser la `source` de la configuration ;
- `term-missing:skip-covered` : tableau dans le journal, sans les fichiers
  déjà à 100 % ;
- `markdown-append:...` : le même tableau ajouté au résumé de l'exécution
  GitHub, lisible sans ouvrir les journaux.

## 4. Le seuil et l'effet cliquet

Le jour même : 89,9 %. Après six tests ciblés : 94,7 %. Le seuil est
passé de 88 % à 92 %. Il ne descend jamais ; il monte quand on ajoute des
tests. Ainsi une modification qui supprime des tests ou ajoute beaucoup de
code non testé fait échouer la CI.

## 5. Pourquoi c'est dans un portfolio de data engineer

Un pipeline de données tourne sans personne devant l'écran. Les cas rares
(date corrompue, fichier vide, machine inconnue) sont justement ceux qui
cassent la nuit. Montrer qu'on mesure la couverture, qu'on la lit pour
trouver des cas oubliés et qu'on la protège dans la CI, c'est montrer une
démarche d'ingénierie, pas seulement du code qui marche une fois.

## 6. Question d'entretien et réponse type

**« Viser 100 % de couverture, c'est une bonne idée ? »**

> Pas forcément. La couverture dit quel code a tourné, pas si les tests
> vérifient le bon résultat : un test sans `assert` peut couvrir 100 % du
> code. Dans FactoryFlow, je mesure les lignes **et** les branches de
> `src/factoryflow`, j'ai fixé un seuil à 92 % pour 94,7 % mesurés, et
> surtout je lis le rapport pour trouver les cas limites non testés.
> C'est comme ça que j'ai ajouté des tests sur les horodatages corrompus,
> les fichiers vides et la quarantaine. La partie restante la moins
> couverte, la notation des anomalies, est testée dans un autre job de CI
> qui a besoin des tables dbt ; je l'assume comme limite plutôt que
> d'écrire des tests artificiels.

**Question de suivi possible : « Quelle différence entre couverture des
lignes et des branches ? »** Voir la partie 1 : une branche compte les deux
issues d'un `if`.

## 7. Pour aller plus loin

- `coverage combine` : additionner les mesures de plusieurs jobs.
- Les tests de mutation (outil `mutmut`) : on modifie volontairement le
  code et on vérifie qu'un test échoue. C'est ce qui mesure vraiment la
  qualité des `assert`.
