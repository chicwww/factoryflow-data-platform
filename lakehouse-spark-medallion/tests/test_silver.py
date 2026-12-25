"""Tests de la couche argent sur de petits fichiers synthétiques.

Les valeurs sont inventées ; seule la forme imite les fichiers BAAC
(point-virgule, guillemets, virgule décimale, « -1 » pour non renseigné).
"""

from datetime import UTC, date, datetime

import pytest
from delta.tables import DeltaTable
from pyspark.sql import functions as F
from pyspark.sql.types import DateType, DoubleType, IntegerType, StringType

from lakehouse.bronze import INGESTED_AT, PARTITION_COLUMN, SOURCE_SHA1, ingest_file, raw_csv_path
from lakehouse.silver import (
    SILVER_COLUMNS,
    build_silver,
    cast_failures,
    missing_columns,
    normalize_name,
    silver_keys,
    to_silver,
    write_years,
    years_predicate,
)
from lakehouse.source import TABLE_KEYS
from lakehouse.spark import build_session

CARAC_HEADER = (
    '"Num_Acc";"jour";"mois";"an";"hrmn";"lum";"dep";"com";"agg";"int";'
    '"atm";"col";"adr";"lat";"long"'
)
CARAC_ROWS = [
    '"201900000001";"30";"11";"2019";"17:45";"1";"39";"39198";"2";"1";"1";"3";'
    '" RUE DES ARÈNES ";"47,0920";"5,4900"',
    '"201900000002";"01";"02";"2019";"08:05";"-1";"2A";"2A004";"1";"1";"-1";"-1";"";'
    '"41,9190";"8,7380"',
    '"201900000003";"30";"02";"2019";"25:10";"x";"01";"01001";"2";"1";"1";"2";"RN 5";"N/A";"5,0"',
]
RUN_AT = datetime(2026, 12, 21, 20, 0, tzinfo=UTC)


def read_delta(spark, path):
    return spark.read.format("delta").load(str(path))


@pytest.fixture(scope="module")
def spark():
    session = build_session("silver-tests", "local[2]")
    yield session
    session.stop()


def make_bronze(spark, tmp_path, rows=CARAC_ROWS, header=CARAC_HEADER, year=2019):
    raw = tmp_path / "raw"
    path = raw_csv_path(raw, year, "caracteristiques")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
    lake = tmp_path / "lake"
    ingest_file(spark, path, lake, "caracteristiques", year, ingested_at=RUN_AT)
    return lake, spark.read.parquet(str(lake / "bronze" / "caracteristiques"))


def by_id(df):
    return {row["num_acc"]: row for row in df.collect()}


def test_every_source_table_has_a_silver_schema_with_its_keys():
    assert set(SILVER_COLUMNS) == set(TABLE_KEYS)
    for table, keys in TABLE_KEYS.items():
        for key in keys:
            assert normalize_name(key) in SILVER_COLUMNS[table], (table, key)


def test_names_are_lowercased_and_the_alias_is_applied():
    assert normalize_name("Num_Acc") == "num_acc"
    assert normalize_name(" An_nais ") == "an_nais"
    assert normalize_name("Accident_Id") == "num_acc"


def test_silver_types(spark, tmp_path):
    _, bronze = make_bronze(spark, tmp_path)
    types = dict((f.name, type(f.dataType)) for f in to_silver(bronze, "caracteristiques").schema)
    assert types["num_acc"] is StringType
    assert types["dep"] is StringType and types["com"] is StringType
    assert types["lum"] is IntegerType and types["an"] is IntegerType
    assert types["lat"] is DoubleType and types["long"] is DoubleType
    assert types["date_accident"] is DateType


def test_codes_keep_leading_zeros_and_corsica(spark, tmp_path):
    _, bronze = make_bronze(spark, tmp_path)
    rows = by_id(to_silver(bronze, "caracteristiques"))
    assert rows["201900000002"]["dep"] == "2A"
    assert rows["201900000003"]["com"] == "01001"


def test_decimal_comma_is_read(spark, tmp_path):
    _, bronze = make_bronze(spark, tmp_path)
    rows = by_id(to_silver(bronze, "caracteristiques"))
    assert rows["201900000001"]["lat"] == pytest.approx(47.092)
    assert rows["201900000001"]["long"] == pytest.approx(5.49)


def test_minus_one_and_blanks_become_null_and_text_is_trimmed(spark, tmp_path):
    _, bronze = make_bronze(spark, tmp_path)
    rows = by_id(to_silver(bronze, "caracteristiques"))
    second = rows["201900000002"]
    assert second["lum"] is None and second["atm"] is None and second["col"] is None
    assert second["adr"] is None
    assert rows["201900000001"]["adr"] == "RUE DES ARÈNES"


def test_date_and_time_are_built_and_impossible_values_become_null(spark, tmp_path):
    _, bronze = make_bronze(spark, tmp_path)
    rows = by_id(to_silver(bronze, "caracteristiques"))
    first = rows["201900000001"]
    assert (first["date_accident"], first["heure"], first["minute"]) == (date(2019, 11, 30), 17, 45)
    assert rows["201900000002"]["heure"] == 8 and rows["201900000002"]["minute"] == 5
    third = rows["201900000003"]  # 30 février et 25:10
    assert third["date_accident"] is None
    assert third["heure"] is None and third["minute"] is None


def test_unreadable_values_do_not_stop_the_job_and_are_counted(spark, tmp_path):
    _, bronze = make_bronze(spark, tmp_path)
    rows = by_id(to_silver(bronze, "caracteristiques"))
    assert rows["201900000003"]["lum"] is None and rows["201900000003"]["lat"] is None
    # « -1 » volontaire n'est pas un échec ; « x » et « N/A » le sont.
    assert cast_failures(bronze, "caracteristiques") == {"lum": 1, "lat": 1}


def test_lineage_and_partition_are_kept(spark, tmp_path):
    _, bronze = make_bronze(spark, tmp_path)
    silver = to_silver(bronze, "caracteristiques")
    assert {INGESTED_AT, SOURCE_SHA1, PARTITION_COLUMN} <= set(silver.columns)
    assert silver.select(F.date_format(INGESTED_AT, "yyyy-MM-dd HH:mm")).first()[0] == (
        "2026-12-21 20:00"
    )


def test_missing_source_column_is_reported(spark, tmp_path):
    header = CARAC_HEADER.replace(';"atm"', "")
    rows = [r.replace(';"1";"3";', ';"3";', 1) for r in CARAC_ROWS[:1]]
    _, bronze = make_bronze(spark, tmp_path, rows=rows, header=header)
    assert missing_columns(bronze, "caracteristiques") == ["atm"]
    with pytest.raises(ValueError, match="atm"):
        to_silver(bronze, "caracteristiques")


def test_build_silver_writes_a_partitioned_table_and_reports(spark, tmp_path):
    lake, _ = make_bronze(spark, tmp_path)
    result = build_silver(spark, lake, "caracteristiques")
    # La 3e ligne (30 février, 25:10) part en quarantaine : 2 lignes en argent.
    assert result.rows == 2 and result.failures == {"lum": 1, "lat": 1}
    assert result.quarantined == 1
    assert result.rule_counts == {"date_invalide": 1, "heure_illisible": 1}
    assert (lake / "silver" / "caracteristiques" / "annee=2019").is_dir()
    reread = read_delta(spark, lake / "silver" / "caracteristiques")
    assert reread.count() == 2
    rejected = read_delta(spark, lake / "quarantine" / "caracteristiques").first()
    assert rejected["num_acc"] == "201900000003"
    assert sorted(rejected["_motifs"]) == ["date_invalide", "heure_illisible"]


def test_build_silver_for_one_year_leaves_other_years_untouched(spark, tmp_path):
    lake, _ = make_bronze(spark, tmp_path)
    build_silver(spark, lake, "caracteristiques")
    row_2020 = CARAC_ROWS[0].replace("2019", "2020")
    make_bronze(spark, tmp_path, rows=[row_2020], year=2020)
    result = build_silver(spark, lake, "caracteristiques", years=[2020])
    assert result.rows == 1 and result.failures == {}
    reread = read_delta(spark, lake / "silver" / "caracteristiques")
    counts = {
        r[PARTITION_COLUMN]: r["count"] for r in reread.groupBy(PARTITION_COLUMN).count().collect()
    }
    assert counts == {2019: 2, 2020: 1}


def test_build_silver_removes_duplicates_and_reports_them(spark, tmp_path):
    conflict = CARAC_ROWS[1].replace('"08:05";"-1"', '"08:05";"3"')
    # Même accident sans les espaces autour de l'adresse : doublon une fois le texte nettoyé.
    trimmed = CARAC_ROWS[0].replace('" RUE DES ARÈNES "', '"RUE DES ARÈNES"')
    rows = [*CARAC_ROWS, CARAC_ROWS[0], trimmed, conflict]
    lake, _ = make_bronze(spark, tmp_path, rows=rows)
    result = build_silver(spark, lake, "caracteristiques")
    dup = result.duplicates
    assert (dup.rows_in, dup.exact_duplicates, dup.key_conflicts, dup.null_keys) == (5, 2, 1, 0)
    assert result.rows == dup.rows_out == 2
    reread = read_delta(spark, lake / "silver" / "caracteristiques")
    assert reread.select("num_acc").distinct().count() == reread.count() == 2


def test_conflict_loser_is_kept_in_quarantine(spark, tmp_path):
    other = CARAC_ROWS[1].replace('"08:05";"-1"', '"08:05";"3"')
    lake, _ = make_bronze(spark, tmp_path, rows=[other, CARAC_ROWS[1], other])
    result = build_silver(spark, lake, "caracteristiques")
    assert (result.duplicates.exact_duplicates, result.duplicates.key_conflicts) == (1, 1)
    assert result.rows == 1 and result.quarantined == 1
    assert result.rule_counts == {"conflit_de_cle": 1}
    kept = read_delta(spark, lake / "silver" / "caracteristiques").first()
    rejected = read_delta(spark, lake / "quarantine" / "caracteristiques").first()
    assert rejected["_motifs"] == ["conflit_de_cle"]
    assert {kept["lum"], rejected["lum"]} == {None, 3}


def test_rebuilding_a_year_replaces_its_old_quarantine(spark, tmp_path):
    lake, _ = make_bronze(spark, tmp_path)
    assert build_silver(spark, lake, "caracteristiques").quarantined == 1
    make_bronze(spark, tmp_path, rows=CARAC_ROWS[:2])
    result = build_silver(spark, lake, "caracteristiques")
    assert result.quarantined == 0
    assert read_delta(spark, lake / "quarantine" / "caracteristiques").count() == 0
    # Le jour 34 supprimait le dossier ; en Delta, l'ancienne version reste lisible.
    old = spark.read.format("delta").option("versionAsOf", 0)
    assert old.load(str(lake / "quarantine" / "caracteristiques")).count() == 1


def test_build_silver_writes_delta_tables_one_version_per_build(spark, tmp_path):
    lake, _ = make_bronze(spark, tmp_path)
    build_silver(spark, lake, "caracteristiques")
    build_silver(spark, lake, "caracteristiques")
    silver = str(lake / "silver" / "caracteristiques")
    assert DeltaTable.isDeltaTable(spark, silver)
    history = DeltaTable.forPath(spark, silver).history().orderBy("version").collect()
    assert [h["version"] for h in history] == [0, 1]
    # Une reconstruction remplace les lignes au lieu de les ajouter.
    assert read_delta(spark, lake / "silver" / "caracteristiques").count() == 2
    assert DeltaTable.forPath(spark, silver).detail().first()["partitionColumns"] == ["annee"]


def test_years_predicate_lists_each_year_once_in_order():
    assert years_predicate([2020, 2019, 2020]) == "annee IN (2019, 2020)"
    with pytest.raises(ValueError, match="aucune année"):
        years_predicate([])


def test_write_years_refuses_rows_outside_the_replaced_years(spark, tmp_path):
    path = tmp_path / "t"
    rows = spark.createDataFrame([(1, 2019), (2, 2020)], "id int, annee int")
    write_years(spark, rows, path, [2019, 2020])
    with pytest.raises(Exception, match="(?i)replaceWhere|does not conform|match"):
        write_years(spark, spark.createDataFrame([(3, 2020)], "id int, annee int"), path, [2019])
    # L'écriture refusée n'a rien changé : toujours les deux lignes de départ.
    assert sorted(r["id"] for r in read_delta(spark, path).collect()) == [1, 2]


def test_silver_keys_use_silver_names():
    assert silver_keys("usagers") == ["num_acc", "id_vehicule", "id_usager"]


def test_unknown_table_is_refused(spark, tmp_path):
    with pytest.raises(ValueError, match="table inconnue"):
        build_silver(spark, tmp_path, "meteo")
