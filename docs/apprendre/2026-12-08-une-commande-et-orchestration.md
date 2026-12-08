# Fiche : une commande pour tout lancer, et un contrôle dans l'orchestrateur

## Le concept en une phrase

Un pipeline est **reproductible** quand une autre personne peut le lancer
avec une seule commande documentée et obtenir le même résultat ; il est
**surveillé** quand l'orchestrateur s'arrête lui-même si les données
d'entrée sont trop vieilles.

## 1. `make demo`, étape par étape

```make
demo: setup
	docker compose up -d --wait --wait-timeout 120 postgres
	. .venv/bin/activate && python scripts/wait_for_postgres.py --timeout 60
	$(MAKE) dbt-build
```

- `demo: setup` : avant `demo`, Make exécute `setup`.
- `setup: .venv/.installed` : ce fichier vide est un **témoin**. Make
  compare sa date avec celle de `requirements.txt` ; si le témoin est plus
  récent, il ne réinstalle rien. Résultat mesuré : 47 s la première fois,
  15,5 s la deuxième.
- `docker compose up -d` : démarre le conteneur en arrière-plan.
- `--wait` : attend que le **healthcheck** du conteneur soit vert
  (`pg_isready` dans `docker-compose.yml`). `--wait-timeout 120` : abandon
  au bout de 120 s au lieu d'attendre indéfiniment.
- `wait_for_postgres.py` : essaie une **vraie connexion** depuis la machine,
  avec l'utilisateur et le mot de passe du projet.
- `$(MAKE) dbt-build` : relance Make pour la cible qui fait les mêmes
  étapes que la CI.

## 2. La fonction d'attente

```python
def wait_for_postgres(connect, timeout=60.0, interval=1.0,
                      sleep=time.sleep, clock=time.monotonic):
    deadline = clock() + timeout
    attempts = 0
    while True:
        attempts += 1
        try:
            connect().close()          # connexion réussie : on referme
            return attempts
        except Exception as error:
            if clock() + interval > deadline:
                raise TimeoutError(...) from error
            sleep(interval)            # sinon on attend et on recommence
```

- `connect` est **passé en paramètre** : en vrai c'est `get_connection`,
  dans les tests c'est une fausse fonction qui échoue 3 fois puis réussit.
- `sleep` et `clock` aussi : le test remplace le temps réel par une horloge
  simulée. Les 3 tests tournent en 0,01 s au lieu d'attendre vraiment.
  C'est l'**injection de dépendances**.
- `time.monotonic` plutôt que `time.time` : une horloge qui ne recule
  jamais, même si l'heure du système change.

## 3. La fraîcheur dans le DAG Airflow

```python
check_raw_freshness = dbt_task(
    "check_raw_freshness",
    "source freshness --select source:raw --exclude source:raw.anomaly_scores",
    retries=0,
)
```

- `dbt_task` fabrique un `BashOperator` qui lance `dbt <arguments>` dans le
  bon dossier. Avant, trois blocs de 15 lignes se répétaient.
- Si une table dépasse 48 h, dbt sort avec le code 1, la tâche passe à
  `failed`, et **les tâches suivantes ne tournent pas** : les marts ne sont
  pas reconstruits avec des données périmées.
- `retries=0` : les autres tâches ont 2 nouvelles tentatives (utile pour
  une coupure réseau), mais attendre ne rend pas une donnée plus fraîche.
- Ordre du DAG : génération → ingestion → **fraîcheur brute** → dbt run →
  dbt test → notation → **fraîcheur des scores** → mart des anomalies →
  publication.

## Pourquoi c'est dans un portfolio de data engineer

Un data analyst livre un résultat ; un data engineer livre un **système**
que d'autres peuvent relancer et qui signale ses propres pannes. `make
demo` prouve la reproductibilité, le job CI `demo` prouve que la commande
marche sur une machine neuve, et le contrôle dans le DAG montre que la
qualité est pensée en production, pas seulement en test.

## Questions d'entretien et réponses types

**« Comment quelqu'un lance-t-il votre projet ? »**
> « `git clone` puis `make demo`. La commande démarre PostgreSQL avec
> Docker Compose, attend qu'il accepte une vraie connexion, installe les
> dépendances si besoin et exécute tout le pipeline avec ses tests. Un job
> de CI lance cette même commande deux fois à chaque push, donc je sais
> qu'elle marche sur une machine neuve et qu'elle peut être relancée. »

**« Pourquoi attendre la base alors que Docker a un healthcheck ? »**
> « Le healthcheck dit que le serveur répond dans le conteneur. Mon script
> vérifie depuis la machine, avec les vrais identifiants : port publié,
> utilisateur, mot de passe. Si l'un des deux échoue, l'erreur est claire
> au lieu d'un échec au milieu de l'ingestion. »

**« Votre DAG est vert mais les données datent d'il y a trois jours :
comment le voyez-vous ? »**
> « Une tâche `dbt source freshness` juste après l'ingestion compare la
> dernière date de chargement aux seuils déclarés dans dbt : avertissement
> à 26 h, erreur à 48 h. En erreur, la tâche échoue et bloque la suite du
> DAG. Je l'ai testé en vieillissant les données de 72 h : la tâche passe
> en `failed`. »

**« Pourquoi pas de retry sur cette tâche ? »**
> « Un retry sert pour une panne passagère. Ici l'ingestion est terminée :
> relancer le contrôle cinq minutes plus tard donne le même résultat et
> retarde l'alerte. »

## À retenir

- Reproductible = une commande, documentée, vérifiée par la CI, relançable.
- Idempotent = lancer deux fois donne le même état (ingestion avec
  `ON CONFLICT DO NOTHING`, dépendances non réinstallées).
- Un contrôle de qualité dans l'orchestrateur **arrête** la chaîne ; un
  contrôle dans la CI teste seulement le code.
