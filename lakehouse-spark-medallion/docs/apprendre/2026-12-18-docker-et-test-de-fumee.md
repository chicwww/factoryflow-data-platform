# Fiche : Spark dans Docker et test de fumée

## Le concept en deux phrases

Un **conteneur Docker** emballe un programme avec tout ce dont il a besoin
(ici Java, Python et PySpark) pour qu'il tourne pareil partout. Un **test de
fumée** est un test court qui vérifie seulement que « ça démarre et ça fait
l'essentiel », comme on regarde si un appareil fume quand on le branche.

## Pourquoi Spark a besoin de Java

PySpark est une façade Python : le vrai moteur de Spark tourne dans une
machine virtuelle Java (JVM). Si Java manque ou est trop ancien (Spark 4
demande Java 17 ou plus), rien ne démarre. D'où l'image de base
`eclipse-temurin:21-jre-noble` : Java 21, version « JRE » (de quoi exécuter,
sans les outils de compilation), sur Ubuntu 24.04 « Noble ».

## Ce que fait chaque partie

| Fichier | Rôle |
|---|---|
| `src/lakehouse/spark.py` | `build_session` : une seule façon de créer la session, avec les mêmes réglages partout. `smoke_check` : crée 3 lignes, fait une somme par année, écrit en Parquet, relit. |
| `scripts/smoke_spark.py` | Lance `smoke_check` et renvoie le code 0 (réussi) ou 1 (échec) : utilisable par `make` et par la CI. |
| `tests/test_spark_smoke.py` | Les mêmes vérifications sous forme de tests pytest. |
| `Dockerfile` | La recette de l'image, ligne par ligne (voir ci-dessous). |
| `tests/test_dockerfile.py` | Relit le Dockerfile comme du texte pour vérifier des règles, sans avoir besoin de Docker. |
| Job `lakehouse-docker` (CI) | Construit vraiment l'image sur GitHub et lance les tests dedans. |

Le Dockerfile, dans l'ordre :

1. `FROM` : on part d'une image qui contient déjà Java 21.
2. `apt-get install python3 python3-venv make` : on ajoute Python.
3. `python3 -m venv /opt/venv` : un environnement virtuel, pour ne pas
   mélanger nos paquets avec ceux du système.
4. `COPY requirements.txt` puis `pip install` **avant** de copier le code :
   Docker garde chaque étape en cache. Si on modifie seulement le code, il
   ne réinstalle pas PySpark (plusieurs centaines de Mo).
5. `COPY . .` : le reste du projet (sauf ce que `.dockerignore` exclut :
   `.venv/`, `data/`).
6. `USER lakehouse` : on n'exécute pas en administrateur (root), bonne
   pratique de sécurité.

## Deux réglages Spark à savoir expliquer

- `spark.sql.shuffle.partitions = 4` : après un `groupBy`, Spark redistribue
  les données en 200 morceaux par défaut. Sur un seul ordinateur et peu de
  données, 200 petites tâches font perdre du temps.
- `spark.sql.session.timeZone = UTC` : les dates sont interprétées dans le
  même fuseau partout, quel que soit le réglage de la machine.

## Pourquoi c'est dans un portfolio de data engineer

Un data analyst lance un notebook ; un data engineer livre un environnement
que n'importe qui peut relancer en une commande (`make docker-smoke`), et
une CI qui le prouve à chaque modification.

## Question d'entretien et réponse type

**« Pourquoi mettre Spark dans Docker, et qu'est-ce qu'un test de fumée
apporte ? »**

> Spark dépend de Java en plus de Python, et les versions comptent : Spark 4
> demande Java 17 ou plus. L'image fixe Java 21, Python et la version exacte
> de PySpark, donc le projet tourne pareil sur mon poste, sur celui d'un
> correcteur et dans GitHub Actions. Le test de fumée est volontairement
> petit : il démarre Spark, fait un agrégat, écrit et relit du Parquet. S'il
> échoue, inutile de lancer le reste ; s'il passe, je sais que la chaîne
> Java, Python, Spark et disque fonctionne. Dans mon projet, la CI construit
> l'image et lance le test de fumée puis toute la suite dans le conteneur.

**Question piège : « Votre image est-elle parfaitement reproductible ? »**

> Pas à l'octet près : l'image de base est désignée par une étiquette
> (`21-jre-noble`), qui reçoit des correctifs. Pour figer complètement, on
> l'épingle par son empreinte `@sha256:...`, au prix de mises à jour de
> sécurité à faire à la main.
