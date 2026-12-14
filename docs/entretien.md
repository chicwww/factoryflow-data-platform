# Fiche d'entretien : FactoryFlow

Questions probables en entretien d'admission (master, école d'ingénieurs)
ou en entretien technique, avec une réponse appuyée sur le dépôt. Chaque
réponse renvoie au fichier qui la prouve. Projet de portfolio sur données
synthétiques : le dire d'emblée.

## Présenter le projet en 30 secondes

« FactoryFlow est un pipeline batch de bout en bout sur des données
d'usine synthétiques. Les fichiers quotidiens sont validés et chargés dans
PostgreSQL de façon idempotente, les lignes invalides vont en quarantaine
avec leur motif, dbt construit et teste sept tables finales, Airflow
enchaîne les étapes chaque jour, un score d'anomalie signale les journées
inhabituelles et un tableau de bord Streamlit lit uniquement les tables
finales. Une commande, `make demo`, lance tout, et la CI rejoue les mêmes
étapes à chaque push. » Voir [README](../README.md).

## Questions et réponses types

**1. Que se passe-t-il si le même fichier est chargé deux fois ?**
Rien n'est inséré en double. Chaque table brute a une clé primaire et
l'insertion utilise `INSERT ... ON CONFLICT DO NOTHING`. Mesure : une
deuxième exécution ne change le nombre de lignes d'aucune des 13 tables
([results.md](results.md), `src/factoryflow/ingest.py`).

**2. Pourquoi ne pas simplement supprimer les lignes invalides ?**
Parce qu'une donnée supprimée en silence ne peut plus être expliquée ni
corrigée. Elles vont dans `raw.quarantine` avec la raison du rejet ; le
mart `mart_quarantine_reasons` les compte par motif et le tableau de bord
les affiche.

**3. Pourquoi PostgreSQL et pas SQLite ?**
Contraintes toujours actives côté serveur (clés étrangères, `CHECK`),
accès simultané par Airflow, dbt et le script de scoring, adaptateur
`dbt-postgres`. Dans SQLite, les clés étrangères doivent être activées à
chaque connexion. Voir [ADR 0002](decisions/0002-postgresql-over-sqlite.md).

**4. Pourquoi Airflow plutôt qu'une tâche cron ?**
Dépendances explicites entre neuf tâches, reprises par tâche (`retries=2`,
mais `retries=0` pour les contrôles de fraîcheur, car attendre ne rend pas
les données plus fraîches), date logique `{{ ds }}` qui permet de rejouer
un jour passé. Limite à dire : l'ordonnanceur n'est pas lancé en CI. Voir
[ADR 0004](decisions/0004-airflow-rather-than-cron.md).

**5. Comment savez-vous que les données sont à jour ?**
`dbt source freshness` avertit après 26 h et échoue après 48 h, avant le
`dbt build` ; le DAG fait le même contrôle. Le tableau de bord affiche les
tables en retard.

**6. Pourquoi une ligne de base statistique avant IsolationForest ?**
Avec 3 jours par machine, un modèle n'a presque rien pour apprendre. Le
z-score calculé en leave-one-out est explicable ; IsolationForest n'est
ajouté qu'à partir de 20 journées-machines. Les jours signalés sont des
candidats à vérifier, pas des pannes. Voir
[ADR 0003](decisions/0003-statistical-baseline-before-isolation-forest.md).

**7. Racontez un bug que vous avez trouvé.**
Le générateur réutilisait les mêmes identifiants chaque jour : le lot du
deuxième jour était pris pour des doublons et ignoré, sans erreur. C'est
une perte de données silencieuse. Correction : un préfixe daté sur les
identifiants d'événements. Voir [backlog.md](backlog.md).

**8. Qu'est-ce que vos tests vérifient ?**
La logique Python (générateur, ingestion contre un vrai PostgreSQL,
scoring), les données avec dbt (78 tests, contrats de colonnes), le DAG au
chargement, le tableau de bord avec `AppTest`, et la documentation
elle-même (README, ADR, diagramme). Voir [results.md](results.md).

**9. Que fait la CI ?**
Cinq jobs : lint, tests avec un service PostgreSQL et seuil de couverture,
`dbt build` avec fraîcheur et dictionnaire de données, chargement du DAG
dans Airflow 3, et `make demo` deux fois avec le vrai Docker. Voir
[ci.yml](../.github/workflows/ci.yml).

**10. Pourquoi mettre en cache le tableau de bord, et quel est le coût ?**
Streamlit réexécute tout le script à chaque interaction. Les marts sont
lus avec `st.cache_data` et un `ttl` de dix minutes : un rechargement ne
relit pas les sept tables. Coût : un nouveau lot apparaît au plus dix
minutes plus tard. Un échec de lecture n'est pas mis en cache (testé).

**11. Comment passeriez-vous à 1 000 machines et un an de données ?**
Réponse honnête : ce n'est pas mesuré ici. Pistes : chargement en masse
(`COPY`) au lieu d'insertions ligne à ligne, tables partitionnées par
date, modèles dbt incrémentaux, traitement distribué avec Spark pour les
gros fichiers. C'est le sujet du projet suivant du portfolio.

**12. Quelles sont les limites du projet ?**
Données synthétiques et petites, détection d'anomalies non validée sur de
vrais incidents, durées mesurées une seule fois, ordonnanceur non lancé en
CI, doublons ignorés non conservés. Voir [bilan.md](bilan.md).

## Pièges à éviter à l'oral

- Ne pas présenter les chiffres comme des performances industrielles :
  ils décrivent un échantillon de 3 jours et 5 machines.
- Ne pas dire que le modèle « détecte les pannes » : il signale des
  journées à examiner.
- Savoir ouvrir le dépôt et montrer `make demo`, un ADR et un test.
