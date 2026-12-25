# Image d'exécution du lakehouse : Java 21 (JRE Temurin) + Python 3 d'Ubuntu 24.04 + PySpark épinglé.
# Sources vérifiées le 2026-12-18 :
# - schéma des étiquettes eclipse-temurin:<java>-<jre|jdk>-<os> : https://adoptium.net/installation/containers/
# - PySpark demande Java 17 ou plus : https://spark.apache.org/docs/4.2.0/api/python/getting_started/install.html
# - pyspark 4.3.0 (30 oct. 2026), Python >= 3.11 : https://pypi.org/project/pyspark/
# - configuration de Delta Lake avec pip : https://docs.delta.io/quick-start/ (vérifié le 2026-12-25)
FROM eclipse-temurin:21-jre-noble

# Python d'Ubuntu 24.04 (3.12) dans un environnement virtuel : pip n'écrit pas dans le Python du système.
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv make \
    && rm -rf /var/lib/apt/lists/*

ENV VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYSPARK_PYTHON=python3

RUN python3 -m venv "$VIRTUAL_ENV"

WORKDIR /app

# Dépendances d'abord : cette couche reste en cache tant que requirements.txt ne change pas.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Tout le sous-projet (les tests relisent README, ADR et manifeste), sauf ce que .dockerignore exclut.
COPY . .

# Utilisateur sans droits d'administration pour exécuter Spark.
RUN useradd --create-home lakehouse && chown -R lakehouse /app
USER lakehouse

# Archives Java de Delta Lake téléchargées depuis Maven Central pendant la construction
# (cache Ivy de l'utilisateur) : au lancement, le conteneur n'a plus besoin du réseau.
RUN PYTHONPATH=src python scripts/fetch_delta_jars.py

CMD ["python", "scripts/smoke_spark.py"]
