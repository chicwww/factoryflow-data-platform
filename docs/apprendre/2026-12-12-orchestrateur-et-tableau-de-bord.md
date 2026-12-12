# Fiche d'apprentissage : pourquoi un orchestrateur, pourquoi Streamlit

## Le concept en une phrase

Un **ordonnanceur** (cron) lance une commande à une heure donnée ; un
**orchestrateur** (Airflow) lance une *suite de tâches dépendantes*, sait
laquelle a échoué, la relance, et peut rejouer un jour passé.

## cron et Airflow, côte à côte

| Question | cron | Airflow (notre DAG) |
|---|---|---|
| Ordre des étapes | à écrire dans le script (`set -e`) | `tache_a >> tache_b`, visible dans l'interface |
| Une étape échoue | toute la suite s'arrête, on lit les logs | seules les tâches suivantes ne partent pas |
| Panne passagère | rien, on attend demain | `retries=2`, 5 minutes entre deux essais |
| Rejouer le 3 décembre | il faut modifier le script | backfill sur cette date, `{{ ds }}` vaut `2026-12-03` |
| Machine éteinte la nuit | la tâche est perdue (anacron existe pour ça) | `catchup=False` : on choisit de rattraper ou non |
| Coût | rien à installer | un service lourd, un environnement Python séparé |

## Ce que fait chaque partie du travail du jour

- **ADR 0004** : explique le choix d'Airflow avec des éléments du code. Par
  exemple, les deux contrôles de fraîcheur ont `retries=0` : attendre cinq
  minutes ne rend pas des données plus récentes, donc relancer ne sert à rien.
- **ADR 0005** : Streamlit est un script Python qui devient une page web.
  Il est réexécuté de haut en bas à chaque interaction. Les calculs sont dans
  des fonctions séparées (`dashboard_data.py`), testées sans navigateur, et
  la page ne lit que les marts dbt, jamais les tables brutes.
- **`tests/test_decisions.py`** :
  - `sections()` récupère les titres `## ...` d'un fichier Markdown ;
  - `relative_links()` récupère les liens `](chemin)` qui ne sont pas des
    adresses web ;
  - les tests vérifient la numérotation sans trou, le titre, les quatre
    sections obligatoires, les liens et l'index.
  `@pytest.mark.parametrize` crée un test par ADR : si l'ADR 0004 est
  incomplet, le nom du test en échec le dit directement.

## Pourquoi c'est dans un portfolio de data engineer

Choisir l'outil adapté, et savoir dire ce qu'il coûte, est une compétence
centrale. Un ADR montre ce raisonnement ; le test montre qu'on traite la
documentation comme du code (« docs as code »).

## Questions d'entretien et réponses types

**« Pourquoi Airflow et pas un simple cron ? »**
« Mon pipeline a neuf étapes qui dépendent les unes des autres. Avec Airflow,
chaque étape est une tâche : si les tests dbt échouent, le scoring ne part
pas, les pannes passagères sont relancées deux fois, et je peux rejouer un
jour précis grâce à la date logique et à l'ingestion idempotente. Le prix,
c'est un service lourd ; c'est pour ça que `make demo` exécute les mêmes
étapes sans Airflow. »

**« Qu'est-ce que le catchup et le backfill ? »**
« Le catchup, c'est le fait de lancer automatiquement toutes les exécutions
manquées depuis la date de début. Il est désactivé par défaut dans Airflow 3
et dans mon DAG. Le backfill, c'est rejouer volontairement une période
passée, depuis la ligne de commande ou l'interface. Ça ne marche bien que si
les tâches sont idempotentes. »

**« Votre tableau de bord tiendrait-il avec cent utilisateurs ? »**
« Pas en l'état : Streamlit réexécute le script à chaque interaction et
je n'ai pas encore de cache, donc chaque visite relit la base. J'ajouterais
`st.cache_data` avec une durée de vie, et pour un vrai usage partagé, un
outil de BI avec authentification. Je ne l'ai pas mesuré. »

## À retenir

- Ordonnanceur = « quand » ; orchestrateur = « quand, dans quel ordre, et
  que faire si ça casse ».
- Retry utile pour une panne passagère, inutile pour une donnée en retard.
- Backfill + idempotence = rejouer le passé sans doublons.
- Streamlit : simple et testable, mais pas d'authentification et réexécution
  complète à chaque interaction.
