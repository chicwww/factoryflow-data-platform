# Feuille de route 200 jours — portfolio Data Engineering

Jour 1 = 2026-11-20, jour 200 = 2027-06-07 (fuseau Europe/Paris).
Objectif : un portfolio Data Engineering crédible pour candidater à un master
en école d'ingénieurs (data engineering, big data, IA).

Règles : un jour = du vrai travail (2 à 4 commits logiques), une page
`docs/wiki/` et une fiche `docs/apprendre/` par jour, données publiques ou
synthétiques uniquement, aucune information d'entreprise, rien d'inventé
(« à confirmer » en cas de doute). Les jours sont indicatifs : une tâche non
terminée est reportée au jour suivant et notée ici.

Légende : `[x]` fait (date réelle du travail), `[ ]` à faire.

## Journal des écarts

- Jours 1 à 6 (2026-11-20 au 2026-11-25) : aucun travail poussé, l'ancienne
  tâche planifiée n'a jamais rien publié. Ces jours ne sont pas rattrapés
  rétroactivement ; leur contenu est déjà réparti dans les jours suivants.
- Jour 7 : rattrapé le 27 nov. 2026, en même temps que le jour 8.
- Jours 26 à 38 : `lakehouse-spark-medallion` a été développé dans le sous-dossier du même nom de ce dépôt ;
  travail repris dans le dépôt dédié `chicwww/lakehouse-spark-medallion` le 28 déc. 2026, avec son historique
  et sa CI. À partir du jour 39, tout le travail lakehouse se fait uniquement dans ce dépôt dédié ; le
  sous-dossier reste en l'état (ni ajout ni suppression sans l'accord de Francisca).
- Jour 40 (29 déc. 2026) : non réalisé, faute d'accès en écriture au dépôt `chicwww/lakehouse-spark-medallion`.
  Aucun commit antidaté. Sa tâche « Or : premiers agrégats métier » a été faite le jour 41, une fois l'accès
  rétabli ; les tâches des jours 41 à 44 sont décalées d'un jour, et les tests avec fixtures sont regroupés avec
  la CI au jour 46 (un job Docker existe déjà dans le dépôt dédié).

## Jours 1-25 — finir `factoryflow-data-platform`

- [ ] Jour 1 — non réalisé (voir journal des écarts)
- [ ] Jour 2 — non réalisé
- [ ] Jour 3 — non réalisé
- [ ] Jour 4 — non réalisé
- [ ] Jour 5 — non réalisé
- [ ] Jour 6 — non réalisé
- [x] Jour 7 — Corriger les erreurs Ruff et ajouter la CI GitHub Actions (lint + pytest avec PostgreSQL de service) — jour 7 rattrapé le 27 nov. 2026 ; 14 erreurs Ruff corrigées, première exécution de la CI verte (run n° 1)
- [x] Jour 8 — ADR 0002 (PostgreSQL plutôt que SQLite) et ADR 0003 (baseline statistique avant IsolationForest) — fait le 27 nov. 2026
- [x] Jour 9 — Diagramme d'architecture Mermaid dans `docs/architecture.md` — fait le 28 nov. 2026 ; flux de données, DAG Airflow et diagramme entité-relation du schéma `raw`, avec un test qui le compare à `schema.sql`
- [x] Jour 10 — CI : job dbt (`dbt build` sur le PostgreSQL de service) — fait le 29 nov. 2026 ; 57 nœuds dbt réussis, test de scoring sur les marts enfin exécuté en CI (run n° 5 vert), dbt-core épinglé en 1.11.17 car pip installait une bêta
- [x] Jour 11 — Test d'import du DAG Airflow (aucune erreur d'import, ordre des tâches) — fait le 30 nov. 2026 ; DAG migré aux imports d'Airflow 3 (3.4.0), 5 tests de chargement, job CI `airflow` (run n° 7 vert, 4 jobs) ; bogue réel corrigé : les lots générés étaient toujours datés du 2026-01-01 ; exécution complète `airflow dags test` réussie en local
- [x] Jour 12 — Dictionnaire de données (`docs/data-dictionary.md`) aligné sur les schémas dbt — fait le 1er déc. 2026 ; chaque colonne des 4 sources et 9 modèles décrite dans les YAML dbt, dictionnaire généré depuis `manifest.json` et `catalog.json` (13 relations, types réels), `--check` ajouté au job CI `dbt` (run n° 9 vert, 4 jobs) ; `raw.quarantine` et `raw.anomaly_scores` hors dictionnaire car ce ne sont pas des sources dbt
- [x] Jour 13 — Phase 6 : squelette du tableau de bord Streamlit lisant uniquement les marts, avec test — fait le 2 déc. 2026 ; `dashboard/app.py` (4 indicateurs, 3 marts en tableaux), liste blanche des marts dans `dashboard_data.py`, 8 tests dont 3 avec `AppTest` (base injoignable, marts absents, marts construits), `make dashboard`, Streamlit 1.67.0 et pandas 3.1.1 épinglés ; CI run n° 11 verte (4 jobs, test « marts construits » réussi dans le job `dbt`)
- [x] Jour 14 — Data-Science-Project- : amélioration réelle (respecter ses règles, ne pas toucher `preparation-preuves` ni `etapes/`) — fait le 3 déc. 2026 ; nouveau test qui vérifie que chaque capture, certificat ou PDF cité dans la base est servi par le site (9 tests), workflow GitHub Actions « Tests de l'API » avec PostgreSQL 16 en conteneur de service et aucun mot de passe versionné, badge et section dans le README ; run n° 1 vert ; doc dans `docs/wiki/2026-12-03-ci-portfolio-visualisation.md` (le dépôt de cours n'a pas de dossier de doc) ; `package-lock.json` non versionné, à décider avec les règles du projet
- [x] Jour 15 — Tableau de bord : fraîcheur, volumes, rejets — fait le 4 déc. 2026 ; `raw.quarantine` exposée comme source dbt, `stg_quarantine`, `mart_ingestion_health` et `mart_quarantine_reasons` avec un test singulier de cohérence (72 nœuds dbt réussis), section du tableau de bord avec seuil de fraîcheur de 26 h et 2 tests unitaires, dictionnaire régénéré (17 relations) ; CI run n° 14 verte (4 jobs) ; limite : les doublons écartés à l'ingestion ne sont stockés nulle part, donc non comptés (journal des lots à prévoir)
- [x] Jour 16 — Tableau de bord : taux de défauts, tendances, anomalies (idem pour `raw.anomaly_scores`) — fait le 5 déc. 2026 ; `raw.anomaly_scores` exposée comme source dbt, `stg_anomaly_scores`, `mart_defect_trend` (taux pondéré du jour et sur 7 jours calendaires, fenêtre `RANGE`) et `mart_anomaly_review`, 2 tests singuliers dont un qui détecte les scores périmés (87 nœuds dbt réussis) ; DAG à 7 tâches (`dbt_build_anomaly_review` après la notation, `airflow dags test` réussi en local), même ordre dans `make dbt-build` et la CI ; section du tableau de bord avec courbe et journées signalées, 3 tests unitaires ; dictionnaire régénéré (21 relations) ; CI run n° 16 verte (4 jobs) ; limites : référence statistique instable avec 3 jours par machine (5 signalements sur 15, démonstration de la méthode), axe du graphique en heures à améliorer
- [x] Jour 17 — Workflow GitHub Actions qui publie `docs/wiki/` dans le wiki GitHub — fait le 6 déc. 2026 ; générateur `src/factoryflow/wiki.py` (liens relatifs réécrits en liens absolus figés sur le commit, liens entre pages, `Home.md` et `_Sidebar.md`, pied de page vers la source) avec 8 tests dont 2 sur les vraies pages, `scripts/build_wiki.py`, `make wiki-preview`, workflow `wiki.yml` validé par actionlint ; CI run n° 18 verte ; workflow Wiki run n° 1 en échec attendu car le wiki n'est pas initialisé. **Action à faire par Francisca** : onglet Wiki du dépôt, créer une première page, puis relancer le workflow « Wiki » depuis l'onglet Actions ; la publication réelle reste à confirmer
- [x] Jour 18 — Qualité : tests de fraîcheur des sources dbt et contrats de colonnes — fait le 7 déc. 2026 ; fraîcheur sur `ingested_at` (avertissement 26 h, erreur 48 h ; `scored_at` pour les scores ; `machines` et `quarantine` exclues), vérifiée en deux temps dans la CI et `make dbt-build` ; codes de sortie mesurés (WARN = 0, ERROR STALE = 1) ; contrat imposé sur les 7 marts (types de chaque colonne, clé primaire, `check` sur les taux), testé en provoquant un type faux et un taux hors bornes : dbt échoue et garde l'ancienne table ; 5 tests statiques ; CI run n° 20 verte (4 jobs). **Reporté** : lancer `dbt source freshness` dans le DAG Airflow (avec le jour 19)
- [x] Jour 19 — Commande unique `make demo` (services + pipeline complet) ; reprendre la tâche `dbt source freshness` dans le DAG Airflow reportée du jour 18 — fait le 8 déc. 2026 ; `make demo` (docker compose `--wait`, attente d'une vraie connexion avec `wait_for_postgres.py` et 3 tests, dépendances réinstallées seulement si `requirements.txt` change, puis `make dbt-build`), `NO_DOCKER=1` pour une base existante ; mesuré en local : 47 s sur base vide, 15,5 s à la relance ; DAG à 9 tâches avec `check_raw_freshness` et `check_scores_freshness` (`retries=0`), fonction `dbt_task`, `airflow dags test` réussi et tâche en `failed` sur des données vieillies de 72 h ; nouveau job CI `demo` qui lance `make demo` deux fois avec le vrai Docker : CI run n° 22 verte (5 jobs, 65 s puis 16 s) ; README et CONTRIBUTING ne citent plus `.env.example`, qui n'existe pas ; `docker compose up` non exécutable dans la session (Docker Hub injoignable), vérifié par la CI uniquement
- [x] Jour 20 — Mesures reproductibles (durées, volumes, tests) dans `docs/results.md` — fait le 9 déc. 2026 ; module `measures.py` (lecture de `run_results.json` et du JUnit XML de pytest, 5 tests), script `measure_pipeline.py` (six étapes chronométrées, volumes de 6 tables brutes et 7 marts, `--reset` pour une base vide) et cible `make measure` ; mesuré en local : 14,0 s sur base vide, 12,9 s à la relance, 17 modèles et 78 tests dbt réussis, volumes identiques (idempotence), pytest 62 réussis et 3 ignorés ; environ 10 s sur 13 viennent du démarrage de dbt (`dbt parse` 2,3 à 2,4 s) ; job CI `demo` publie les mesures dans le résumé : CI run n° 24 verte (5 jobs, 14,0 s, mêmes volumes) ; chiffres du README remplacés. Limite : une seule exécution par environnement, pas de médiane
- [x] Jour 21 — Data-Science-Project- : amélioration réelle — fait le 10 déc. 2026 ; vrai bogue corrigé : `/api/preuve/:id` et `/api/projet/:id` répondaient 500 pour `1.5`, `1e3`, `99999999999` ou une espace (validation `isNaN(Number(id))` trop permissive), désormais 400 via `identifiantValide` (entier de 1 à 2147483647, plage de `serial`) ; `/api/competence/C9/preuves` renvoie 404 au lieu d'une liste vide ; 5 nouveaux tests (14 sur 14 en local, les 2 tests d'identifiants échouent sur l'ancien code) ; workflow « Tests de l'API » run n° 5 vert ; doc dans `docs/wiki/2026-12-10-validation-des-entrees-api-portfolio.md`. Limite : pages non ouvertes dans un navigateur (CDN de Chart.js inaccessible depuis la session), à confirmer sur la page Compétences
- [x] Jour 22 — Couverture de tests (pytest-cov) en CI — fait le 11 déc. 2026 ; pytest-cov 7.1.0, couverture lignes et branches de `src/factoryflow` configurée dans `pyproject.toml`, `make coverage`, job CI `tests` qui ajoute le tableau au résumé de l'exécution et échoue sous le seuil (échec vérifié en local avec un seuil de 95 %) ; le rapport a montré des cas limites non testés : 6 nouveaux tests (horodatages invalides, référence par empreinte, quarantaine des machines et des maintenances, aller-retour CSV, tables vides), couverture de 89,9 % à 94,7 %, seuil relevé de 88 % à 92 % ; aucun bogue trouvé ; README mis à jour (71 tests, 68 réussis, 3 ignorés) ; CI run n° 27 en échec au premier passage à cause d'une panne de Docker Hub (erreurs 500/504 sur `postgres:16`), verte après relance des jobs (5 jobs, 94,7 % en CI). Limite : `scoring.py` à 73,8 % car sa partie base de données n'est testée que dans le job `dbt`, qui ne mesure pas la couverture (`coverage combine` à envisager)
- [x] Jour 23 — ADR 0004 (Airflow plutôt que cron) et ADR 0005 (Streamlit pour la démo) — fait le 12 déc. 2026 ; ADR 0004 appuyé sur le code du DAG (neuf tâches chaînées, `retries=2`, `retries=0` pour les contrôles de fraîcheur, date logique `{{ ds }}`, `catchup=False`, backfill) et sur la documentation Airflow 3.4.1 et cron(8) ; ADR 0005 (Streamlit comparé à un outil de BI en Docker et à un rapport HTML statique) ; index `docs/decisions/README.md` lié depuis le README ; `tests/test_decisions.py` (18 tests sans base : numérotation sans trou, titre, sections obligatoires, liens relatifs, index complet), chaque test vu en échec sur une erreur provoquée ; suite locale 86 réussis et 3 ignorés ; CI run n° 29 verte. Limites : aucune mesure Airflow contre cron, ordonnanceur Airflow non lancé en CI (à confirmer avec `airflow standalone`), pas de `st.cache_data` dans le tableau de bord (à ajouter, reporté au backlog)
- [x] Jour 24 — README de niveau recruteur (problème, architecture, une commande, résultats mesurés, limites) — fait le 13 déc. 2026 ; README réécrit (résumé, problème, diagramme Mermaid, tableau des ADR, `make demo`, résultats mesurés, 5 jobs CI, versions épinglées, captures, limites), anciennes lignes « Status: Phase » retirées, badge CI ; nouvelle mesure dans `docs/results.md` (16,0 s sur base vide, 17 modèles et 78 tests dbt, volumes identiques) ; `tests/test_readme.py` (39 tests : sections, liens, cibles make, versions contre requirements, chaque nombre des résultats présent dans `docs/results.md`), échec vérifié sur l'ancien README et sur 3 erreurs provoquées ; suite locale 125 réussis et 3 ignorés, couverture 94,7 % ; CI run n° 31 verte (5 jobs) ; backlog mis à jour (phase 7 cochée sauf la publication du wiki). Limites : le test des nombres ne vérifie pas leur sens, affichage du badge à confirmer sur GitHub, wiki toujours non initialisé
- [x] Jour 25 — Bilan FactoryFlow, fiche d'entretien, mise à jour du backlog — fait le 14 déc. 2026 ; cache des marts du tableau de bord (`st.cache_data`, `ttl` de 10 min, clé par base ; tâche reportée du jour 23), 2 tests `AppTest` (une seule connexion pour deux exécutions, vu en échec `2 == 1` sans le décorateur ; un échec de lecture n'est pas mis en cache) et 3 tests unitaires ; ADR 0005 et README mis à jour ; `docs/bilan.md` (compétences et fichiers qui les prouvent, mesures, 3 bugs réels, limites) et `docs/entretien.md` (présentation en 30 s, 12 questions avec réponse appuyée sur le dépôt) ; `tests/test_review_docs.py` (liens et mesures contre `docs/results.md`, vu en échec sur 2 erreurs provoquées) ; suite locale 133 tests, 131 réussis et 2 ignorés, couverture 97,1 % (marts construits avant), puis 138 réussis avec les nouveaux tests ; CI run n° 33 verte ; backlog : phase 6 terminée. Limites : cache global sans bouton pour le vider, workflow Wiki run n° 10 toujours en échec car le wiki n'est pas initialisé (**action à faire par Francisca**, voir jour 17)

## Jours 26-55 — `lakehouse-spark-medallion` (PySpark, bronze/argent/or, Parquet, Delta)

- [x] Jour 26 — Créer le dépôt (README, licence, structure, Makefile) — fait le 15 déc. 2026 dans le sous-dossier `lakehouse-spark-medallion/` de ce dépôt : **dépôt à créer par Francisca** (la tâche planifiée ne peut ni créer ni rattacher un dépôt, refus de l'API GitHub) ; sous-projet autonome (pyproject, PySpark 4.3.0 épinglé après vérification, licence MIT, Makefile `setup`/`test`/`lint`/`format`/`clean`/`help`, README avec diagramme et procédure d'extraction), module `layers.py` et 12 tests réussis, Ruff sans erreur ; session Spark 4.3.0 locale démarrée avec Java 21 (contrôle manuel, pas encore un test) ; `git subtree split` vérifié : la branche extraite garde les fichiers et l'historique du sous-projet ; doc dans `lakehouse-spark-medallion/docs/wiki/` et `docs/apprendre/`. Limites : tests du sous-projet hors CI (prévu jour 46), version minimale de Java pour Spark 4.3 à confirmer. **Action à faire par Francisca** : créer le dépôt public vide `chicwww/lakehouse-spark-medallion`, l'alimenter avec la section « Extraire ce dossier » du README du sous-projet, puis le rattacher à la tâche planifiée
- [x] Jour 27 — ADR : choix du jeu de données ouvert (data.gouv.fr ou INSEE), source et licence — fait le 16 déc. 2026 ; ADR 0001 du sous-projet : accidents corporels de la circulation (BAAC, Ministère de l'Intérieur et ONISR, data.gouv.fr, Licence Ouverte 2.0), 4 tables par an reliées par `Num_Acc` et `id_vehicule`, périmètre 2019 à 2025 (structure changée en 2019), options écartées (carburants gardés pour le streaming, DVF) ; `src/lakehouse/source.py` (tables, clés, années, mention de source) et 13 tests dont un de cohérence code, ADR et README vu en échec sur une erreur provoquée ; 25 tests réussis, Ruff sans erreur ; README section « Données », page de wiki et fiche d'apprentissage. Limites : séparateur, encodage et décimales à confirmer sur les fichiers ; **`www.data.gouv.fr` est refusé par le proxy réseau de la tâche planifiée** : le jour 28 testera le script sur un fichier d'exemple, le vrai téléchargement est à faire par Francisca ou après autorisation du domaine dans les réglages réseau ; dépôt dédié toujours à créer par Francisca
- [x] Jour 28 — Script de téléchargement reproductible avec somme de contrôle — fait le 17 déc. 2026 dans `lakehouse-spark-medallion/` ; manifeste `sources/baac-manifest.csv` (28 fichiers 2019 à 2025, URL statiques datées, tailles et SHA-1 relevés sur l'API data.gouv.fr, 223 337 286 octets au total), module `download.py` (écriture dans un `.part`, SHA-1 calculé au fil de l'eau, `os.replace` atomique, fichier valide non retéléchargé, `SHA1SUMS` lisible par `sha1sum -c`), `scripts/download_baac.py` et `make download` (`--years`, `--tables`, `--dry-run`, code 1 en cas d'échec) ; 20 nouveaux tests sans réseau (URL `file://`), 45 réussis, Ruff sans erreur, test `mauvaise-empreinte` vu en échec quand la vérification est retirée ; `make download` lancé : refusé par le proxy (HTTP 403 sur `static.data.gouv.fr`), sortie 1 et aucun fichier partiel. Limites : téléchargement réel **à faire par Francisca** (`make download` dans le sous-dossier) ou après autorisation de `www.data.gouv.fr` et `static.data.gouv.fr` dans les réglages réseau ; valeurs du manifeste à confirmer à ce premier téléchargement ; empreintes absentes pour 2024 (non publiées) et usagers 2022 (à relever) ; dépôt dédié toujours à créer par Francisca
- [x] Jour 29 — Environnement PySpark en Docker et test de fumée — fait le 18 déc. 2026 dans `lakehouse-spark-medallion/` ; `src/lakehouse/spark.py` (`build_session` avec réglages communs : UTC, 4 partitions de shuffle, interface web coupée ; `smoke_check` : agrégat et aller-retour Parquet), `scripts/smoke_spark.py` et `make smoke` (environ 11 s, code 1 en cas d'échec), 3 tests de fumée et 5 contrôles statiques du Dockerfile ; `Dockerfile` sur `eclipse-temurin:21-jre-noble` (Java 21, Ubuntu 24.04, venv, dépendances avant le code, utilisateur non root), `.dockerignore`, `make docker-build` et `make docker-smoke` ; job `lakehouse-docker` ajouté à la CI de FactoryFlow ; 53 tests réussis en local, Ruff sans erreur, tests vus en échec sur données modifiées et sur `USER root` ; **image construite par GitHub Actions (CI n° 38, 73 s), test de fumée et 53 tests réussis dans le conteneur** ; page de wiki et fiche d'apprentissage. Limites : Docker Hub refusé par le proxy de la tâche planifiée, donc image non construite localement ; base non épinglée par empreinte ; taille de l'image non mesurée ; exigence Java de Spark 4.3 lue sur la doc 4.2.0 (Java 17 ou plus), à confirmer ; dépôt dédié toujours à créer par Francisca
- [x] Jour 30 — Bronze : ingestion brute en Parquet, avec test — fait le 19 déc. 2026 dans `lakehouse-spark-medallion/` ; `src/lakehouse/bronze.py` (lecture CSV avec en-tête, `;`, UTF-8, sans inférence de type donc toutes les colonnes en texte, mode `FAILFAST` ; écriture Parquet dans `bronze/<table>/annee=<année>/` avec `partitionOverwriteMode=dynamic` ; `BronzeIngestError` qui nomme le fichier), `scripts/ingest_bronze.py` et `make bronze` (`--years`, `--tables`, `--encoding`, code 1 en cas d'échec) ; 12 nouveaux tests sur fichiers synthétiques (zéros initiaux et `2A` conservés, réingestion d'une année sans toucher les autres, idempotence, latin-1, ligne mal formée, fichier absent), 65 réussis, Ruff sans erreur ; tests vus en échec avec `inferSchema=true`, `PERMISSIVE` et sans écrasement dynamique ; **constat : en écrasement statique, un fichier mal formé efface les données déjà chargées**, en dynamique l'ancienne partition reste intacte (testé) ; mesure synthétique : 125 000 lignes en 3,9 à 4,1 s hors démarrage de Spark ; options CSV vérifiées sur la doc Spark 4.3.0 ; CI n° 40 verte (6 jobs), 65 tests réussis dans le conteneur `lakehouse-docker`. Limites : `make bronze` non exécuté sur les vrais fichiers (téléchargement toujours bloqué, **à faire par Francisca**), séparateur et encodage BAAC à confirmer, comptage sur le CSV et non sur le Parquet relu ; dépôt dédié toujours à créer par Francisca
- [x] Jour 31 — Bronze : colonnes de traçabilité (date d'ingestion, fichier source) — fait le 20 déc. 2026 dans `lakehouse-spark-medallion/` ; `bronze.py` ajoute `_ingested_at` (timestamp UTC à la seconde, un seul instant par lot, date sans fuseau refusée), `_source_file` (chemin relatif `<année>/<table>.csv`) et `_source_sha1` (même fonction `sha1_of` que le manifeste), noms réservés refusés dans la source ; `make bronze` affiche l'instant du lot et le début de l'empreinte ; 8 nouveaux tests, 73 réussis (aussi avec `TZ=UTC`), Ruff sans erreur, tests vus en échec sans conversion UTC, avec chemin absolu et avec un instant par fichier ; **piège constaté** : `collect()` rend les timestamps à l'heure locale de Python, les tests comparent donc le texte formaté par Spark ; démonstration synthétique 125 000 lignes en 5,7 à 6,1 s, empreinte identique à `sha1sum` ; colonne cachée `_metadata` écartée (doc Apache non trouvée, à confirmer) ; **CI n° 42 verte (6 jobs), 73 tests réussis dans le conteneur `lakehouse-docker`** ; page de wiki et fiche d'apprentissage. Limites : surcoût de la traçabilité non mesuré séparément, empreinte pas encore comparée au manifeste (prévu avec la qualité, jour 34), vrais fichiers toujours **à télécharger par Francisca** ; dépôt dédié toujours à créer par Francisca
- [x] Jour 32 — Argent : schéma typé et nettoyage — fait le 21 déc. 2026 dans `lakehouse-spark-medallion/` ; `src/lakehouse/silver.py` (schéma des 4 tables d'après la description ONISR du 23 oct. 2024 : identifiants, `dep`, `com` et `actp` en texte, codes et entiers par `try_cast`, `-1` en NULL et aussi `0` pour `trajet`, virgule décimale pour `lat`, `long`, `lartpc`, `larrout` ; noms en minuscules ; `date_accident`, `heure`, `minute` pour `caracteristiques`, date impossible en NULL ; `cast_failures` compte par colonne les valeurs illisibles ; colonne manquante refusée ; écriture `silver/<table>/annee=<année>/` en écrasement dynamique ; traçabilité bronze gardée), `scripts/build_silver.py` et `make silver` (code 1 si une table manque) ; 14 nouveaux tests, 87 réussis, Ruff sans erreur ; tests vus en échec avec `cast` (7), sans `-1` en NULL (1) et sans virgule décimale (4) ; **constat vérifié avec PySpark 4.3.0 : le mode ANSI est actif par défaut et `cast` arrête le job sur une seule valeur `x`** ; mesure synthétique 125 000 lignes en 12,5 à 13,0 s, 125 valeurs illisibles sur 125 comptées ; **CI n° 44 verte (6 jobs), 87 tests réussis dans le conteneur `lakehouse-docker`** ; page de wiki et fiche d'apprentissage. Limites : formats de `hrmn`, `lat`, `long` et contenu de `actp` à confirmer sur les vrais fichiers, alias `Accident_Id` accepté par précaution (à confirmer), « . » non traité comme non renseigné, bronze lue trois fois sans cache, lignes invalides pas encore en quarantaine (jour 34), vrais fichiers toujours **à télécharger par Francisca** ; dépôt dédié toujours à créer par Francisca
- [x] Jour 33 — Argent : dédoublonnage, avec test — fait le 22 déc. 2026 dans `lakehouse-spark-medallion/` ; `src/lakehouse/dedup.py` (`deduplicate` : une ligne par clé métier de `TABLE_KEYS`, la plus récemment ingérée, départage fixe par `_source_file` puis le contenu, `row_number` sur fenêtre au lieu de `dropDuplicates` dont la ligne gardée n'est pas documentée ; `duplicate_report` : doublons exacts, conflits de clé et clés vides comptés séparément, traçabilité non comparée, lignes à clé vide laissées pour la quarantaine) ; `build_silver` dédoublonne après le nettoyage et `make silver` affiche le bilan ; 12 nouveaux tests et un contrôle de script, 99 réussis, Ruff sans erreur ; tests vus en échec sur 5 erreurs provoquées (tri inversé, `count_distinct` qui ignore les NULL, clés vides perdues, départage sans contenu, argent sans dédoublonnage) ; mesure synthétique 125 000 lignes avec 5 000 doublons exacts et 1 250 conflits injectés : bilan exact, 118 750 lignes écrites, 11,8 s puis 6,3 et 4,6 s ; doc Spark lue dans les docstrings de PySpark 4.3.0 (pages spark.apache.org non ouvertes depuis la tâche, à relire) ; **CI n° 46 verte (6 jobs), 99 tests réussis dans le conteneur `lakehouse-docker`** ; page de wiki et fiche d'apprentissage. Limites : doublons des vrais fichiers BAAC à confirmer, ligne écartée d'un conflit pas encore conservée (quarantaine, jour 34), coût du bilan non mesuré à part, `id_usager` en 2019-2020 à confirmer, vrais fichiers toujours **à télécharger par Francisca** ; dépôt dédié toujours à créer par Francisca
- [x] Jour 34 — Argent : règles de qualité et quarantaine — fait le 23 déc. 2026 dans `lakehouse-spark-medallion/` ; `src/lakehouse/quality.py` (règles nommées à deux niveaux : rejet vers la quarantaine, alerte comptée ; clé, date, cohérence `an`/année du fichier, heure, bornes lat/long, `nbv`, `occutc`, codes `grav` et `sexe` en rejet ; `vma` et `an_nais` en alerte ; NULL considéré comme respecté ; motifs dans `_motifs` via `array_compact`) ; `dedup.conflict_losers` (lignes écartées d'un conflit, une fois chacune, autant que `key_conflicts`) ; `quarantine_path` hors des couches ; `build_silver` : typage, règles, dédoublonnage, écriture `silver/` et `quarantine/` (motif `conflit_de_cle`), partitions des années traitées vidées avant réécriture, table typée gardée en mémoire ; `make silver` affiche la quarantaine et chaque règle ; 111 tests réussis, Ruff sans erreur, 4 erreurs provoquées vues en échec (NULL traité comme erreur, `grav > 0`, partitions non vidées, rejets non dédoublonnés) ; **piège constaté : l'écrasement dynamique laisse l'ancienne partition d'une année qui n'a plus de rejet** ; mesure synthétique 125 000 lignes avec 2 125 lignes fausses : comptes exacts, 122 875 en argent, 22 à 25 s avec cache contre 33 s sans cache et 16 à 17 s pour le code du jour 33 ; doc `array_compact` lue sur spark.apache.org (PySpark 4.3.0) ; **CI n° 48 verte (6 jobs), 111 tests réussis dans le conteneur `lakehouse-docker`** ; page de wiki et fiche d'apprentissage. Limites : seuils choisis par le projet, à revoir sur les vrais fichiers ; suppression des partitions par `shutil` (local seulement, non atomique, remplacée par Delta au jour 36) ; empreinte `_source_sha1` pas encore comparée au manifeste, **reportée au jour 36** ; aucune règle entre tables ; vrais fichiers toujours **à télécharger par Francisca** ; dépôt dédié toujours à créer par Francisca
- [x] Jour 35 — Data-Science-Project- : amélioration réelle — fait le 24 déc. 2026 ; vrai défaut corrigé : une adresse mal encodée (`/api/preuve/%E0%A4%A`) renvoyait la page HTML d'Express avec la pile d'appels et les chemins absolus du serveur (gestionnaire par défaut, `NODE_ENV` non posé), reproduit avec Express 4.22.3 et PostgreSQL 16 en local ; gestionnaire d'erreurs à quatre arguments après toutes les routes (JSON `Requête mal formée` en 400 sous `/api`, 500 sans détail, détail dans le terminal, `res.headersSent` délégué à Express) et `app.disable("x-powered-by")` ; 2 nouveaux tests (20 au total), vus en échec sur l'ancien code (18 réussis, 2 en échec), 20 sur 20 après ; README mis à jour ; workflow « Tests de l'API » run n° 7 vert ; doc Express lue (guide des erreurs 5.x, liste de sécurité) ; doc dans `docs/wiki/2026-12-24-erreurs-sans-pile-api-portfolio.md`. Limites : autres en-têtes de sécurité (Helmet) non ajoutés, page de doc non lue (à confirmer) ; pages du site non ouvertes dans un navigateur ; refonte visuelle du site non touchée
- [x] Jour 36 — Delta Lake : écriture de la couche argent en Delta — fait le 25 déc. 2026 dans `lakehouse-spark-medallion/` ; `delta-spark==4.5.0` épinglé (construit pour Spark 4.1 à 4.3, archive Java `delta-spark_4.3_2.13`) ; `build_session` active toujours Delta (`DELTA_CONF` de la page Quick Start et `configure_spark_with_delta_pip`, archives chargées au lancement de la JVM) ; `scripts/fetch_delta_jars.py` lancé dans le Dockerfile après `USER lakehouse` (30 archives téléchargées à la construction, conteneur sans réseau ensuite) ; `silver.py` : `years_predicate` et `write_years` (création partitionnée par `annee`, puis `replaceWhere` en une transaction), `shutil` et écrasement dynamique retirés ; argent et quarantaine en tables Delta, bronze reste en Parquet ; tests : deux versions et relecture `versionAsOf`, une version par construction, quarantaine vidée avec ancienne version lisible, écriture hors des années refusée sans modification, Dockerfile ; **CI n° 51 (113 tests) et n° 52 (116 tests réussis dans le conteneur `lakehouse-docker`) vertes, 6 jobs** ; Ruff sans erreur ; page de wiki et fiche d'apprentissage. Limites : **Maven Central inaccessible depuis l'environnement de la tâche, donc code Delta exécuté seulement par la CI** ; tests du conteneur de 71 s à 200 s, cause à confirmer ; `replaceWhere` documenté par Databricks, page delta.io à confirmer ; pas de `VACUUM` (jour 38) ; comparaison `_source_sha1` et manifeste **reportée au jour 37** ; vrais fichiers toujours **à télécharger par Francisca** ; dépôt `chicwww/lakehouse-spark-medallion` présent sur GitHub (commit initial seul) mais non rattaché à la tâche, **à rattacher par Francisca** (nouvelle tâche à créer depuis une conversation où les dépôts sont ajoutés)
- [x] Jour 37 — Delta : MERGE incrémental, avec test ; plus la comparaison de `_source_sha1` avec le manifeste (reportée du jour 36) — fait le 26 déc. 2026 dans `lakehouse-spark-medallion/` ; `src/lakehouse/hashcheck.py` (`bronze_hashes` lit les couples `_source_file`/`_source_sha1` de bronze, `compare_hashes` signale `empreinte_differente`, `plusieurs_empreintes` et `hors_manifeste`, compte à part les fichiers sans empreinte publiée et liste ceux pas encore chargés), `scripts/check_bronze_hashes.py` et `make check-hashes` (code 1 en cas d'écart) ; `src/lakehouse/merge.py` (`merge_into` : rapprochement sur `annee` puis la clé métier, mise à jour seulement si une colonne métier change avec `<=>`, insertion des clés nouvelles, aucune suppression, lot à clé vide ou en double refusé avant l'écriture, bilan tiré de `operationMetrics` de l'historique Delta) ; 17 nouveaux tests (9 + 8) ; **CI n° 55 verte (6 jobs), 133 tests réussis dans le conteneur `lakehouse-docker`** ; Ruff sans erreur ; tests sans Delta lancés aussi localement (12 réussis), une erreur provoquée vue en échec sur `hashcheck` ; doc Delta lue (page `delta-update` 2.3.0, page merge de Databricks, docstrings de `delta-spark` 4.5.0) ; page de wiki et fiche d'apprentissage. Limites : **Maven Central toujours inaccessible depuis la tâche, code Delta exécuté seulement par la CI** ; noms des métriques de MERGE vérifiés par les tests mais page de doc à confirmer ; `merge_into` pas encore branché dans `build_silver` (à faire avec l'or ou au jour 41) ; vrais fichiers toujours **à télécharger par Francisca** ; dépôt `chicwww/lakehouse-spark-medallion` toujours **à rattacher par Francisca**
- [x] Jour 38 — Delta : historique et time travel, documentation ; plus VACUUM (prévu au jour 36) — fait le 27 déc. 2026 dans `lakehouse-spark-medallion/` ; `src/lakehouse/history.py` (`table_history` du plus ancien au plus récent avec instant UTC à la milliseconde et métriques, `read_as_of` par `versionAsOf` ou `timestampAsOf` avec une seule référence exigée, `compare_versions` qui compte clés ajoutées, retirées et modifiées sans tenir compte de la traçabilité, `restore_version` qui refuse une version inconnue et renvoie le commit RESTORE, `vacuum` qui refuse moins de 168 h sauf `allow_short` et remet le contrôle `retentionDurationCheck` après l'appel) ; `scripts/delta_history.py` et `make history` (`--compare`, `--vacuum`, code 1 si une table n'est pas Delta) ; 9 nouveaux tests (8 + 1 de bout en bout) dont VACUUM forcé qui rend la version 0 illisible et RESTORE qui garde l'historique ; Ruff sans erreur ; 2 tests sans Delta lancés localement et vus en échec sur 2 erreurs provoquées ; **CI n° 57 (141 tests) et n° 58 (142 tests réussis dans le conteneur `lakehouse-docker`) vertes, 6 jobs** ; doc Delta lue (pages `delta-utility` et `delta-batch` de docs.delta.io, docstrings de `delta-spark` 4.5.0) ; README, page de wiki et fiche d'apprentissage. Limites : **Maven Central toujours inaccessible depuis la tâche, code Delta exécuté seulement par la CI** ; lecture `timestampAsOf` hors de l'historique non documentée sur la page lue, à confirmer ; rétention du journal (30 jours) non testée ; coût de `compare_versions` non mesuré ; quarantaine hors de `make history` ; `merge_into` toujours pas branché dans `build_silver` (jour 41) ; vrais fichiers toujours **à télécharger par Francisca** ; dépôt `chicwww/lakehouse-spark-medallion` toujours **à rattacher par Francisca**
- [x] Jour 39 — Data-Science-Project- : amélioration réelle (avancée du jour 42, car le dépôt `chicwww/lakehouse-spark-medallion`, seul lieu du travail lakehouse depuis ce jour, n'était pas rattaché à la tâche planifiée) — fait le 28 déc. 2026 ; limite du jour 35 traitée : en-tête `Content-Security-Policy` sur toutes les réponses (pages, images, API, 404, 400 : `default-src 'self'`, scripts limités à ce serveur et au dossier `chart.js@4.5.1/` de jsDelivr, styles à ce serveur et Google Fonts, `object-src 'none'`, `base-uri`, `form-action`, `frame-ancestors 'none'`), plus `X-Content-Type-Options`, `X-Frame-Options` et `Referrer-Policy`, par un middleware sans dépendance ; les 6 attributs `style=` des pages remplacés par des classes CSS, rendu calculé par Chromium identique avant et après à 1280 et 400 px ; 3 nouveaux tests (23 au total), vus en échec sur l'ancien code (20 réussis, 3 en échec) et sur 3 erreurs provoquées (attribut `style` remis, `'unsafe-inline'`, Chart.js 4.5.2) ; essai Playwright avec chart.js 4.5.1 pris sur npm et servi à l'adresse du CDN : 5 graphiques sur 5 dessinés, script et `onerror` injectés bloqués, aucune autre violation ; README (section « Sécurité des pages ») ; workflow « Tests de l'API » run n° 8 vert (23 sur 23) ; doc MDN lue (CSP et `style-src`) ; doc dans `docs/wiki/2026-12-28-politique-securite-contenu-portfolio.md`. Dans ce dépôt : README du sous-dossier lakehouse et journal des écarts mis à jour (travail repris dans le dépôt dédié). Limites : Firefox, Safari et chargement réel de Google Fonts **à confirmer** ; page Express sur Helmet non lue ; **dépôt `chicwww/lakehouse-spark-medallion` à rattacher par Francisca** (nouvelle tâche planifiée créée depuis une conversation où les quatre dépôts sont ajoutés)
- [ ] Jour 40 — non réalisé (voir journal des écarts)
- [x] Jour 41 — Or : premiers agrégats métier (repris du jour 40) — fait le 30 déc. 2026 dans le dépôt dédié `chicwww/lakehouse-spark-medallion` ; `src/lakehouse/gold.py` (tables Delta `accidents_par_mois` et `accidents_par_departement` ; usagers ramenés à une ligne par accident avant la jointure, totaux contrôlés contre l'argent avant écriture, année sans usagers refusée, accidents sans usager et usagers sans accident comptés), `scripts/build_gold.py` et `make gold` ; 9 nouveaux tests dont un de bout en bout du CSV à l'or ; 4 erreurs provoquées vues en échec ; **CI n° 2 du dépôt dédié verte, 151 tests réussis dans le conteneur** ; page de wiki, fiche d'apprentissage et README. Limites : vrais fichiers BAAC toujours **à télécharger par Francisca**, deux transactions séparées, Delta exécuté seulement par la CI
- [x] Jour 42 — Or : agrégats complémentaires et tests (décalé du jour 41) ; brancher `merge_into` dans `build_silver` — fait le 31 déc. 2026 dans `chicwww/lakehouse-spark-medallion` ; `make silver ARGS=--merge` (lignes insérées, mises à jour, inchangées, et lignes absentes du lot comptées sans être supprimées ; le remplacement des années reste le mode par défaut) ; tables or `accidents_par_heure` (jour de la semaine et heure) et `usagers_par_profil` (catégorie et tranche d'âge ONISR), totaux contrôlés contre l'argent ; 7 nouveaux tests ; 4 erreurs provoquées dans `gold.py` vues en échec ; **CI n° 4 verte, 158 tests réussis dans le conteneur** ; page de wiki, fiche d'apprentissage et README. Limites : vrais fichiers BAAC toujours **à télécharger par Francisca**, gain de temps du mode merge non mesuré, Delta exécuté seulement par la CI
- [x] Jour 43 — Partitionnement et documentation des choix (décalé du jour 42) — fait le 1er janv. 2027 dans `chicwww/lakehouse-spark-medallion` ; ADR 0002 : bronze et argent partitionnés par `annee` (écart à la règle de 1 Go de la doc Delta, expliqué), tables or sans partition dans un seul fichier ; `src/lakehouse/layout.py` et `make layout` (fichiers, taille, partitions lus dans `DESCRIBE DETAIL`) ; 4 nouveaux tests ; **CI n° 6 verte, 162 tests réussis dans le conteneur** ; mesure sur tables synthétiques en Parquet : 7 fichiers réduits à 1 par table or, 2,6 à 3,8 fois moins de place ; page de wiki, fiche d'apprentissage et README. Limites : vrais fichiers BAAC toujours **à télécharger par Francisca**, rien de mesuré sur des tables Delta, script de mesure non versionné (le benchmark du jour 44 le sera)
- [ ] Jour 44 — Benchmark CSV / Parquet / Delta (script, décalé du jour 43)
- [ ] Jour 45 — Benchmark : résultats mesurés et limites (décalé du jour 44)
- [ ] Jour 46 — Tests PySpark avec fixtures partagées (décalé du jour 45) et CI : Ruff, couverture, durée des tests (8 min 18 s au jour 41, 10 min 53 s au jour 43)
- [ ] Jour 47 — Diagramme d'architecture
- [ ] Jour 48 — ADR 0003 : Parquet contre Delta
- [ ] Jour 49 — Data-Science-Project- : amélioration réelle
- [ ] Jour 50 — Commande unique pour tout lancer
- [ ] Jour 51 — Requête de démonstration sur la couche or (DuckDB)
- [ ] Jour 52 — Publication du wiki
- [ ] Jour 53 — README de niveau recruteur
- [ ] Jour 54 — Limites, nettoyage
- [ ] Jour 55 — Fiche d'entretien lakehouse

## Jours 56-90 — `streaming-kafka-pipeline` (Kafka ou Redpanda, Spark Structured Streaming)

- [ ] Jour 56 — Créer le dépôt et ADR Kafka contre Redpanda
- [ ] Jour 57 — docker-compose du broker et test de fumée
- [ ] Jour 58 — Schéma des événements (JSON Schema ou Avro, à décider par ADR)
- [ ] Jour 59 — Producteur d'événements synthétiques, avec test
- [ ] Jour 60 — Producteur : clés de partition et cadence réglable
- [ ] Jour 61 — Consommateur Python simple, avec test
- [ ] Jour 62 — Data-Science-Project- : amélioration réelle
- [ ] Jour 63 — Spark Structured Streaming : lecture du topic
- [ ] Jour 64 — Fenêtres temporelles et agrégats
- [ ] Jour 65 — Watermark et données en retard
- [ ] Jour 66 — Doublons : dédoublonnage par clé
- [ ] Jour 67 — Écriture du résultat (Parquet ou base)
- [ ] Jour 68 — Points de contrôle (checkpoints) et reprise après panne
- [ ] Jour 69 — Data-Science-Project- : amélioration réelle
- [ ] Jour 70 — Sémantique de livraison : ce qui est garanti et ce qui ne l'est pas
- [ ] Jour 71 — File de lettres mortes pour les messages invalides
- [ ] Jour 72 — Tests d'intégration avec le broker en conteneur
- [ ] Jour 73 — Supervision : métriques de retard du consommateur
- [ ] Jour 74 — Supervision : tableau de bord (Grafana ou équivalent, à décider)
- [ ] Jour 75 — Test de charge simple et mesures
- [ ] Jour 76 — Data-Science-Project- : amélioration réelle
- [ ] Jour 77 — Injection de pannes (broker arrêté, message corrompu)
- [ ] Jour 78 — CI GitHub Actions
- [ ] Jour 79 — Diagramme d'architecture
- [ ] Jour 80 — ADR fenêtres et watermark
- [ ] Jour 81 — Commande unique pour tout lancer
- [ ] Jour 82 — Résultats mesurés
- [ ] Jour 83 — Data-Science-Project- : amélioration réelle
- [ ] Jour 84 — Comparaison batch contre streaming, documentation
- [ ] Jour 85 — Publication du wiki
- [ ] Jour 86 — README de niveau recruteur
- [ ] Jour 87 — Limites et pistes
- [ ] Jour 88 — Nettoyage et vérification complète
- [ ] Jour 89 — Fiche d'entretien streaming
- [ ] Jour 90 — Data-Science-Project- : amélioration réelle

## Jours 91-125 — `mlops-pipeline` (MLflow, FastAPI, dérive, CI)

- [ ] Jour 91 — Créer le dépôt, choix du jeu de données public et licence
- [ ] Jour 92 — Préparation des données reproductible
- [ ] Jour 93 — Entraînement de référence, graine fixée, avec test
- [ ] Jour 94 — Suivi des expériences avec MLflow
- [ ] Jour 95 — Registre de modèles MLflow
- [ ] Jour 96 — Évaluation : métriques et seuils d'acceptation
- [ ] Jour 97 — Data-Science-Project- : amélioration réelle
- [ ] Jour 98 — API FastAPI de prédiction
- [ ] Jour 99 — Validation des entrées (Pydantic) et tests de l'API
- [ ] Jour 100 — Conteneur Docker de l'API
- [ ] Jour 101 — docker-compose : MLflow + API
- [ ] Jour 102 — Journalisation des prédictions
- [ ] Jour 103 — Détection de dérive des données
- [ ] Jour 104 — Data-Science-Project- : amélioration réelle
- [ ] Jour 105 — Rapport de dérive et seuil d'alerte
- [ ] Jour 106 — Réentraînement déclenché, documentation
- [ ] Jour 107 — CI : tests, lint, construction de l'image
- [ ] Jour 108 — CI : entraînement court et contrôle de non-régression
- [ ] Jour 109 — Diagramme d'architecture
- [ ] Jour 110 — ADR choix de l'outil de suivi
- [ ] Jour 111 — Data-Science-Project- : amélioration réelle
- [ ] Jour 112 — Test de charge de l'API et mesures
- [ ] Jour 113 — Fiche modèle (model card)
- [ ] Jour 114 — Commande unique pour tout lancer
- [ ] Jour 115 — Résultats mesurés
- [ ] Jour 116 — Sécurité : pas de secret, dépendances épinglées
- [ ] Jour 117 — Publication du wiki
- [ ] Jour 118 — Data-Science-Project- : amélioration réelle
- [ ] Jour 119 — README de niveau recruteur
- [ ] Jour 120 — Limites
- [ ] Jour 121 — Nettoyage et vérification complète
- [ ] Jour 122 — Démo de bout en bout documentée
- [ ] Jour 123 — Fiche d'entretien MLOps
- [ ] Jour 124 — Tampon (reports éventuels)
- [ ] Jour 125 — Data-Science-Project- : amélioration réelle

## Jours 126-160 — `cloud-iac-data-platform` (Terraform, entrepôt, dbt, Airflow, observabilité, coût)

- [ ] Jour 126 — Créer le dépôt et ADR BigQuery contre DuckDB/MotherDuck en local
- [ ] Jour 127 — Terraform : structure, fournisseur, état local
- [ ] Jour 128 — Terraform : ressources de stockage
- [ ] Jour 129 — Terraform : entrepôt et jeux de données
- [ ] Jour 130 — Terraform : comptes de service et droits minimaux
- [ ] Jour 131 — Validation `terraform fmt` / `validate` en CI
- [ ] Jour 132 — Data-Science-Project- : amélioration réelle
- [ ] Jour 133 — Ingestion de données ouvertes vers l'entrepôt
- [ ] Jour 134 — dbt : sources et staging
- [ ] Jour 135 — dbt : modèles intermédiaires
- [ ] Jour 136 — dbt : marts et tests
- [ ] Jour 137 — dbt : modèles incrémentaux
- [ ] Jour 138 — Airflow : DAG d'orchestration
- [ ] Jour 139 — Data-Science-Project- : amélioration réelle
- [ ] Jour 140 — Airflow : alertes en cas d'échec
- [ ] Jour 141 — Observabilité : journaux structurés
- [ ] Jour 142 — Observabilité : métriques de fraîcheur et de volume
- [ ] Jour 143 — Coût : estimation et suivi (requêtes, stockage)
- [ ] Jour 144 — Coût : optimisations (partitions, clustering)
- [ ] Jour 145 — Environnements dev / prod avec Terraform
- [ ] Jour 146 — Data-Science-Project- : amélioration réelle
- [ ] Jour 147 — CI/CD : plan Terraform sur pull request
- [ ] Jour 148 — CI/CD : dbt build en CI
- [ ] Jour 149 — Sécurité : gestion des secrets documentée
- [ ] Jour 150 — Diagramme d'architecture
- [ ] Jour 151 — ADR infrastructure as code
- [ ] Jour 152 — Commande unique pour tout lancer
- [ ] Jour 153 — Data-Science-Project- : amélioration réelle
- [ ] Jour 154 — Résultats mesurés (durées, coûts)
- [ ] Jour 155 — Publication du wiki
- [ ] Jour 156 — README de niveau recruteur
- [ ] Jour 157 — Destruction propre de l'infrastructure documentée
- [ ] Jour 158 — Limites
- [ ] Jour 159 — Fiche d'entretien cloud et IaC
- [ ] Jour 160 — Data-Science-Project- : amélioration réelle

## Jours 161-185 — `rag-data-pipeline` (documents, découpage, embeddings, base vectorielle, évaluation)

- [ ] Jour 161 — Créer le dépôt, choix d'un corpus public et licence
- [ ] Jour 162 — Ingestion des documents, avec test
- [ ] Jour 163 — Nettoyage et métadonnées
- [ ] Jour 164 — Découpage (chunking) : stratégies et tests
- [ ] Jour 165 — Embeddings : choix du modèle (ADR)
- [ ] Jour 166 — Calcul des embeddings en lot
- [ ] Jour 167 — Data-Science-Project- : amélioration réelle
- [ ] Jour 168 — Base vectorielle locale
- [ ] Jour 169 — Recherche par similarité et tests
- [ ] Jour 170 — Recherche hybride (mots-clés + vecteurs)
- [ ] Jour 171 — Génération de la réponse avec citations
- [ ] Jour 172 — Jeu d'évaluation (questions et réponses attendues)
- [ ] Jour 173 — Métriques d'évaluation de la recherche
- [ ] Jour 174 — Data-Science-Project- : amélioration réelle
- [ ] Jour 175 — Évaluation des réponses et limites
- [ ] Jour 176 — Mise à jour incrémentale de l'index
- [ ] Jour 177 — CI GitHub Actions
- [ ] Jour 178 — Diagramme d'architecture
- [ ] Jour 179 — Commande unique pour tout lancer
- [ ] Jour 180 — Résultats mesurés
- [ ] Jour 181 — Data-Science-Project- : amélioration réelle
- [ ] Jour 182 — Publication du wiki
- [ ] Jour 183 — README de niveau recruteur
- [ ] Jour 184 — Limites et risques
- [ ] Jour 185 — Fiche d'entretien RAG

## Jours 186-200 — consolidation

- [ ] Jour 186 — README de profil GitHub
- [ ] Jour 187 — Étude de cas FactoryFlow
- [ ] Jour 188 — Data-Science-Project- : amélioration réelle
- [ ] Jour 189 — Étude de cas lakehouse
- [ ] Jour 190 — Étude de cas streaming
- [ ] Jour 191 — Étude de cas MLOps
- [ ] Jour 192 — Étude de cas cloud et IaC
- [ ] Jour 193 — Étude de cas RAG
- [ ] Jour 194 — Nettoyage des dépôts (liens, badges, CI verte)
- [ ] Jour 195 — Data-Science-Project- : amélioration réelle
- [ ] Jour 196 — Glossaire data engineering
- [ ] Jour 197 — Vérification complète de tous les liens et commandes
- [ ] Jour 198 — Fiches d'entretien : relecture
- [ ] Jour 199 — Bilan des 200 jours
- [ ] Jour 200 — Clôture et mise à jour finale du profil
