"""Tests de la couche bronze sur de petits fichiers synthétiques.

Les lignes imitent la forme des fichiers BAAC (point-virgule, valeurs entre
guillemets, virgule décimale) mais les valeurs sont inventées pour le test.
"""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, TimestampType

from lakehouse.bronze import (
    INGESTED_AT,
    LINEAGE_COLUMNS,
    PARTITION_COLUMN,
    SOURCE_FILE,
    SOURCE_SHA1,
    BronzeIngestError,
    ingest_all,
    ingest_file,
    raw_csv_path,
    read_raw_csv,
)
from lakehouse.download import parse_row, sha1_of
from lakehouse.spark import build_session

HEADER = '"Num_Acc";"jour";"mois";"an";"dep";"com";"lat"'
ROWS_2019 = [
    '"201900000001";"30";"11";"2019";"39";"39198";"47,0920"',
    '"201900000002";"01";"12";"2019";"2A";"2A004";"41,9190"',
    '"201900000003";"05";"12";"2019";"01";"01001";"46,1530"',
]
ROWS_2020 = ['"202000000001";"02";"01";"2020";"39";"39198";"47,0920"']


@pytest.fixture(scope="module")
def spark():
    session = build_session("bronze-tests", "local[2]")
    yield session
    session.stop()


def write_csv(raw_dir, year, table, rows, header=HEADER, encoding="utf-8"):
    path = raw_csv_path(raw_dir, year, table)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join([header, *rows]) + "\n", encoding=encoding)
    return path


def read_bronze(spark, lake, table="caracteristiques"):
    return spark.read.parquet(str(lake / "bronze" / table))


def test_raw_path_matches_the_download_layout(tmp_path):
    row = {"year": "2019", "table": "lieux", "resource_id": "x", "url": "file:///x", "size": "1"}
    source = parse_row({**row, "sha1": ""})
    assert raw_csv_path(tmp_path, 2019, "lieux") == tmp_path / source.relative_path


def test_every_column_stays_a_string_and_keeps_leading_zeros(spark, tmp_path):
    path = write_csv(tmp_path / "raw", 2019, "caracteristiques", ROWS_2019)
    df = read_raw_csv(spark, path)

    assert all(isinstance(f.dataType, StringType) for f in df.schema.fields)
    rows = {r["Num_Acc"]: r for r in df.collect()}
    assert rows["201900000003"]["com"] == "01001"
    assert rows["201900000002"]["dep"] == "2A"
    assert rows["201900000001"]["lat"] == "47,0920"


def test_ingest_file_writes_a_year_partition(spark, tmp_path):
    path = write_csv(tmp_path / "raw", 2019, "caracteristiques", ROWS_2019)
    result = ingest_file(spark, path, tmp_path / "lake", "caracteristiques", 2019)

    assert (result.rows, result.columns) == (3, 7)
    assert (tmp_path / "lake/bronze/caracteristiques/annee=2019").is_dir()
    bronze = read_bronze(spark, tmp_path / "lake")
    source_columns = HEADER.replace('"', "").split(";")
    assert bronze.columns == [*source_columns, *LINEAGE_COLUMNS, PARTITION_COLUMN]
    assert bronze.count() == 3


def test_reingesting_a_year_replaces_it_and_keeps_the_others(spark, tmp_path):
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    write_csv(raw, 2019, "caracteristiques", ROWS_2019)
    write_csv(raw, 2020, "caracteristiques", ROWS_2020)
    ingest_all(spark, raw, lake, [2019, 2020], ["caracteristiques"])

    write_csv(raw, 2019, "caracteristiques", ROWS_2019[:1])
    ingest_all(spark, raw, lake, [2019], ["caracteristiques"])

    counts = {
        r[PARTITION_COLUMN]: r["count"]
        for r in read_bronze(spark, lake).groupBy(PARTITION_COLUMN).count().collect()
    }
    assert counts == {2019: 1, 2020: 1}


def test_rerun_is_idempotent(spark, tmp_path):
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    write_csv(raw, 2019, "caracteristiques", ROWS_2019)
    ingest_all(spark, raw, lake, [2019], ["caracteristiques"])
    ingest_all(spark, raw, lake, [2019], ["caracteristiques"])
    assert read_bronze(spark, lake).count() == 3


def test_encoding_can_be_overridden_for_latin1_files(spark, tmp_path):
    header = '"Num_Acc";"adr"'
    path = write_csv(
        tmp_path, 2019, "lieux", ['"201900000001";"Rue de l\'Église"'], header, "latin-1"
    )
    df = read_raw_csv(spark, path, {"encoding": "ISO-8859-1"})
    assert df.first()["adr"] == "Rue de l'Église"


def test_malformed_line_stops_the_ingestion_and_names_the_file(spark, tmp_path):
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    write_csv(raw, 2019, "caracteristiques", ROWS_2019)
    ingest_all(spark, raw, lake, [2019], ["caracteristiques"])

    bad = [*ROWS_2019, '"201900000004";"30"']
    path = write_csv(raw, 2019, "caracteristiques", bad)
    with pytest.raises(BronzeIngestError, match="caracteristiques.csv") as info:
        ingest_file(spark, path, lake, "caracteristiques", 2019)

    assert "MALFORMED_CSV_RECORD" in str(info.value.__cause__)
    # L'échec ne doit pas laisser une partition à moitié écrite à la place de l'ancienne.
    assert read_bronze(spark, lake).count() == 3


def test_missing_file_is_reported_with_its_path(spark, tmp_path):
    with pytest.raises(FileNotFoundError, match="2021"):
        ingest_all(spark, tmp_path / "raw", tmp_path / "lake", [2021], ["usagers"])


@pytest.mark.parametrize(("table", "year"), [("accidents", 2019), ("lieux", 2018)])
def test_unknown_table_or_year_is_rejected(spark, tmp_path, table, year):
    path = write_csv(tmp_path, 2019, "lieux", ROWS_2019)
    with pytest.raises(ValueError):
        ingest_file(spark, path, tmp_path / "lake", table, year)


def test_source_column_named_like_the_partition_is_rejected(spark, tmp_path):
    path = write_csv(tmp_path, 2019, "lieux", ['"1";"2019"'], '"Num_Acc";"annee"')
    with pytest.raises(ValueError, match="annee"):
        ingest_file(spark, path, tmp_path / "lake", "lieux", 2019)


RUN_AT = datetime(2026, 12, 20, 20, 15, 0, tzinfo=UTC)


def utc_text(column):
    """Instant formaté par Spark dans le fuseau de la session (UTC).

    On ne compare pas les datetime renvoyés par collect() : PySpark les rend
    sans fuseau, à l'heure locale du processus Python (Europe/Paris sur un
    poste français), ce qui décalerait le test d'une ou deux heures.
    """
    return F.date_format(column, "yyyy-MM-dd'T'HH:mm:ssXXX")


def test_lineage_columns_record_when_and_from_which_file(spark, tmp_path):
    path = write_csv(tmp_path / "raw", 2019, "caracteristiques", ROWS_2019)
    result = ingest_file(
        spark, path, tmp_path / "lake", "caracteristiques", 2019, ingested_at=RUN_AT
    )

    bronze = read_bronze(spark, tmp_path / "lake")
    assert isinstance(bronze.schema[INGESTED_AT].dataType, TimestampType)
    lineage = bronze.select(utc_text(INGESTED_AT), SOURCE_FILE, SOURCE_SHA1).distinct().collect()
    assert len(lineage) == 1
    ingested_at, source_file, sha1 = lineage[0]
    assert ingested_at == "2026-12-20T20:15:00Z"
    assert source_file == "2019/caracteristiques.csv"  # chemin relatif, pas celui de la machine
    assert sha1 == sha1_of(path) == result.sha1
    assert result.ingested_at == RUN_AT


def test_one_batch_shares_one_ingestion_instant(spark, tmp_path):
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    write_csv(raw, 2019, "caracteristiques", ROWS_2019)
    write_csv(raw, 2020, "caracteristiques", ROWS_2020)
    results = ingest_all(spark, raw, lake, [2019, 2020], ["caracteristiques"])

    assert len({r.ingested_at for r in results}) == 1
    instants = read_bronze(spark, lake).select(INGESTED_AT).distinct().count()
    assert instants == 1


def test_reingesting_a_year_updates_only_its_lineage(spark, tmp_path):
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    write_csv(raw, 2019, "caracteristiques", ROWS_2019)
    write_csv(raw, 2020, "caracteristiques", ROWS_2020)
    ingest_all(spark, raw, lake, [2019, 2020], ["caracteristiques"], ingested_at=RUN_AT)

    later = RUN_AT + timedelta(days=1)
    corrected = write_csv(raw, 2019, "caracteristiques", ROWS_2019[:2])
    ingest_all(spark, raw, lake, [2019], ["caracteristiques"], ingested_at=later)

    rows = read_bronze(spark, lake).select(PARTITION_COLUMN, utc_text(INGESTED_AT), SOURCE_SHA1)
    by_year = {r[0]: (r[1], r[2]) for r in rows.distinct().collect()}
    assert by_year[2019] == ("2026-12-21T20:15:00Z", sha1_of(corrected))
    assert by_year[2020][0] == "2026-12-20T20:15:00Z"


def test_ingestion_instant_is_stored_in_utc(spark, tmp_path):
    paris_winter = timezone(timedelta(hours=1))
    path = write_csv(tmp_path / "raw", 2019, "lieux", ROWS_2019)
    run_at = datetime(2026, 12, 20, 21, 15, 0, tzinfo=paris_winter)
    result = ingest_file(spark, path, tmp_path / "lake", "lieux", 2019, ingested_at=run_at)
    assert result.ingested_at == RUN_AT
    assert result.ingested_at.tzinfo == UTC


def test_naive_ingestion_instant_is_rejected(spark, tmp_path):
    path = write_csv(tmp_path / "raw", 2019, "lieux", ROWS_2019)
    with pytest.raises(ValueError, match="fuseau"):
        ingest_file(spark, path, tmp_path / "lake", "lieux", 2019, ingested_at=datetime(2026, 1, 1))


@pytest.mark.parametrize("column", [SOURCE_FILE, INGESTED_AT])
def test_source_column_named_like_a_lineage_column_is_rejected(spark, tmp_path, column):
    path = write_csv(tmp_path, 2019, "lieux", ['"1";"x"'], f'"Num_Acc";"{column}"')
    with pytest.raises(ValueError, match="réservée"):
        ingest_file(spark, path, tmp_path / "lake", "lieux", 2019)
