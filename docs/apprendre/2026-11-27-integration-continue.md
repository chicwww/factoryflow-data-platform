# Fiche d'apprentissage : l'intégration continue (CI)

## Le concept en une phrase

L'intégration continue, c'est un robot qui, à chaque modification envoyée sur
GitHub, récupère le code sur une machine neuve, installe tout et lance les
vérifications (style et tests). Si quelque chose casse, on le voit tout de
suite, avant que l'erreur ne s'installe.

## Ce que fait chaque partie de `.github/workflows/ci.yml`

| Partie | Rôle |
|---|---|
| `on: push / pull_request / workflow_dispatch` | Quand le robot se déclenche : à chaque push sur `main`, sur chaque pull request, ou à la main. |
| `permissions: contents: read` | Le robot peut seulement lire le dépôt (principe du moindre privilège). |
| job `lint` | Vérifie le style avec Ruff : erreurs (`ruff check`) puis mise en forme (`ruff format --check`). |
| `actions/checkout@v7` | Copie le code du dépôt sur la machine du robot. |
| `actions/setup-python@v7` | Installe Python 3.12. |
| job `tests` avec `needs: lint` | Ne démarre que si le style est bon. |
| `services: postgres` | Lance un PostgreSQL 16 dans un conteneur à côté du robot, avec un contrôle de santé (`pg_isready`) : les tests attendent que la base soit prête. |
| `env: POSTGRES_HOST ...` | Indique au code où trouver la base, comme le fichier `.env` en local. |
| `pytest -v` | Lance tous les tests, dont ceux qui écrivent vraiment dans la base. |

## Pourquoi c'est dans un portfolio de data engineer

Un pipeline de données est du logiciel : s'il n'est pas testé automatiquement,
une modification peut casser l'ingestion sans que personne ne le remarque.
Montrer une CI verte avec une vraie base de données prouve que le projet se
reconstruit de zéro, pas seulement « sur mon ordinateur ».

## Question d'entretien et réponse type

**Question :** « Pourquoi lancer PostgreSQL dans la CI au lieu de simuler la
base (mock) ? »

**Réponse type :** « Mon ingestion repose sur des comportements propres à
PostgreSQL : `ON CONFLICT DO NOTHING` pour l'idempotence, les clés étrangères
et une contrainte `CHECK`. Un mock ne vérifierait pas ces comportements. Avec
un conteneur de service, la CI teste exactement ce qui tourne en local, avec la
même image `postgres:16`. Le coût est quelques secondes de démarrage, ce qui
reste raisonnable. »

**Question bonus :** « Que se passe-t-il si un test échoue ? » — Le job est
rouge, le commit est marqué en échec sur GitHub et, sur une pull request, on
voit tout de suite qu'il ne faut pas fusionner.

## À retenir

- CI = vérifier automatiquement à chaque changement.
- Le style d'abord (rapide), les tests ensuite (plus long).
- Tester contre la vraie technologie quand le code dépend de son comportement.
