"""Contrôles statiques du Dockerfile : ils tournent sans Docker.

La construction réelle de l'image est faite par la CI (job lakehouse-docker).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCKERFILE = (ROOT / "Dockerfile").read_text(encoding="utf-8")


def _instructions(name: str) -> list[str]:
    return re.findall(rf"^{name}\s+(.+)$", DOCKERFILE, flags=re.MULTILINE)


def test_base_image_has_explicit_java_17_or_more_tag():
    (image,) = _instructions("FROM")
    match = re.fullmatch(r"eclipse-temurin:(\d+)-jre-[a-z]+", image)
    assert match, f"étiquette non épinglée : {image}"
    assert int(match.group(1)) >= 17  # PySpark 4 demande Java 17 ou plus


def test_dependencies_come_from_the_pinned_requirements_file():
    assert "pip install --no-cache-dir -r requirements.txt" in DOCKERFILE
    assert "pyspark==" in (ROOT / "requirements.txt").read_text(encoding="utf-8")


def test_requirements_are_copied_before_the_code_for_layer_cache():
    copies = _instructions("COPY")
    assert copies.index("requirements.txt .") < copies.index(". .")


def test_container_does_not_run_as_root():
    assert _instructions("USER") == ["lakehouse"]


def test_local_data_and_venv_stay_out_of_the_build_context():
    ignored = (ROOT / ".dockerignore").read_text(encoding="utf-8").split()
    assert {".venv/", "data/"} <= set(ignored)


def test_delta_jars_are_fetched_at_build_time_as_the_runtime_user():
    # Après USER : le cache Ivy est celui de l'utilisateur qui lance Spark.
    runs = _instructions("RUN")
    fetch = [r for r in runs if "fetch_delta_jars.py" in r]
    assert fetch, "les archives Delta doivent être téléchargées pendant la construction"
    assert DOCKERFILE.index("USER lakehouse") < DOCKERFILE.index("fetch_delta_jars.py")
    assert "delta-spark==" in (ROOT / "requirements.txt").read_text(encoding="utf-8")
