# Dictionnaire de données

Fichier généré par `make data-dictionary` à partir des artefacts dbt (`manifest.json` pour les descriptions, `catalog.json` pour les types réels dans PostgreSQL). Ne pas le modifier à la main : modifier les fichiers YAML de `dbt/models/` puis relancer la commande.

## Sources (schéma raw)

### `raw.anomaly_scores` (base table)

Written by scripts/score_anomalies.py after dbt has built mart_production_daily: one row per scored machine-day. Model output, not a business fact — exposed to dbt only so that the dashboard reads it through a mart, kept apart from the production figures.

| Colonne | Type | Description |
| --- | --- | --- |
| `machine_day_key` | text | Machine-day key, equal to production_day_id in mart_production_daily. |
| `machine_id` | text | Machine the scored day belongs to. |
| `production_date` | date | Scored calendar day. |
| `total_quantity` | integer | total_quantity of the machine-day at scoring time. |
| `baseline_mean` | double precision | Leave-one-out mean of total_quantity over the machine's other days; null with fewer than 2 other days. |
| `baseline_stddev` | double precision | Leave-one-out population standard deviation over the same days. |
| `baseline_z_score` | double precision | (total_quantity - baseline_mean) / baseline_stddev; null when the stddev is null or 0. |
| `is_baseline_anomaly` | boolean | True when the absolute z-score exceeds 2.5. |
| `isolation_forest_score` | double precision | IsolationForest decision function (lower is more unusual); null when fewer than 20 machine-days were available. |
| `is_isolation_forest_anomaly` | boolean | True when IsolationForest labels the machine-day an outlier. |
| `scored_at` | timestamp with time zone | Timestamp (with time zone) of the latest scoring of this machine-day. |

### `raw.machines` (base table)

One row per factory machine.

| Colonne | Type | Description |
| --- | --- | --- |
| `machine_id` | text | Natural key for a machine (for example M001). |
| `machine_name` | text | Human-readable machine name. |
| `machine_type` | text | Machine family: stamping_press, cnc_mill, welding_robot, assembly_line or packaging_unit. |
| `install_date` | date | Date the machine was installed. |
| `ingested_at` | timestamp with time zone | Timestamp (with time zone) at which the row was loaded. |
| `source_file` | text | Name of the CSV file the row came from (lineage). |
| `batch_id` | text | Identifier of the ingestion batch that loaded the row (lineage). |

### `raw.maintenance_events` (base table)

One row per maintenance intervention on a machine.

| Colonne | Type | Description |
| --- | --- | --- |
| `maintenance_id` | text | Natural key for a maintenance intervention. |
| `machine_id` | text | Machine that was serviced. |
| `start_time` | timestamp without time zone | Local start time of the intervention, without time zone. |
| `end_time` | timestamp without time zone | Local end time of the intervention, without time zone. |
| `maintenance_type` | text | Kind of intervention (preventive, corrective or inspection). |
| `technician_id` | text | Technician who carried out the intervention. |
| `ingested_at` | timestamp with time zone | Timestamp (with time zone) at which the row was loaded. |
| `source_file` | text | Name of the CSV file the row came from (lineage). |
| `batch_id` | text | Identifier of the ingestion batch that loaded the row (lineage). |

### `raw.production_events` (base table)

One row per production event reported by a machine.

| Colonne | Type | Description |
| --- | --- | --- |
| `event_id` | text | Natural key for a production event. |
| `machine_id` | text | Machine that reported the event. |
| `event_timestamp` | timestamp without time zone | Local timestamp of the event, without time zone. |
| `product_code` | text | Code of the product made (PRD-A100, PRD-B200, PRD-C300, PRD-D400). |
| `quantity_produced` | integer | Quantity produced, strictly positive (checked by the table constraint). |
| `unit` | text | Unit of measurement for quantity_produced. Sometimes logged inconsistently (units vs kg) — a known data quality issue handled downstream. |
| `shift` | text | Work shift (morning, afternoon or night). |
| `ingested_at` | timestamp with time zone | Timestamp (with time zone) at which the row was loaded. |
| `source_file` | text | Name of the CSV file the row came from (lineage). |
| `batch_id` | text | Identifier of the ingestion batch that loaded the row (lineage). |

### `raw.quality_checks` (base table)

One row per quality control check performed on a production event.

| Colonne | Type | Description |
| --- | --- | --- |
| `check_id` | text | Natural key for a quality check. |
| `production_event_id` | text | Production event that was checked. |
| `check_timestamp` | timestamp without time zone | Local timestamp of the check, without time zone. |
| `result` | text | Outcome of the check (pass or fail). |
| `defect_type` | text | Defect category when result is fail (dimension, surface_finish, assembly, material); may be null even for a failed check. |
| `inspector_id` | text | Inspector who ran the check; null when not recorded (a known data quality issue). |
| `ingested_at` | timestamp with time zone | Timestamp (with time zone) at which the row was loaded. |
| `source_file` | text | Name of the CSV file the row came from (lineage). |
| `batch_id` | text | Identifier of the ingestion batch that loaded the row (lineage). |

### `raw.quarantine` (base table)

Rows rejected at ingestion time, with the reason. Exposed to dbt so that the rejection counts reach the dashboard through a mart, like every other figure it shows.

| Colonne | Type | Description |
| --- | --- | --- |
| `id` | bigint | Surrogate key generated by PostgreSQL (BIGSERIAL). |
| `table_name` | text | Raw table the rejected row was meant for. |
| `row_reference` | text | Natural key of the rejected row as read in the CSV (for example PE000002). |
| `reason` | text | Human-readable reason for the rejection (invalid timestamp, unknown foreign key, impossible quantity). |
| `raw_data` | jsonb | Rejected row exactly as read, stored as JSONB for later inspection. |
| `source_file` | text | Name of the CSV file the row came from (lineage). |
| `batch_id` | text | Identifier of the ingestion batch that rejected the row (lineage). |
| `quarantined_at` | timestamp with time zone | Timestamp (with time zone) at which the row was quarantined. |

## Staging

### `public_staging.stg_anomaly_scores` (view)

One row per scored machine-day, with machine_day_key renamed to production_day_id to match mart_production_daily.

| Colonne | Type | Description |
| --- | --- | --- |
| `production_day_id` | text | Machine-day key (machine_id + production_date). |
| `machine_id` | text | Machine the scored day belongs to. |
| `production_date` | date | Scored calendar day. |
| `total_quantity` | integer | total_quantity of the machine-day at scoring time. |
| `baseline_mean` | double precision | Leave-one-out mean of total_quantity over the machine's other days. |
| `baseline_stddev` | double precision | Leave-one-out population standard deviation over the same days. |
| `baseline_z_score` | double precision | Distance to the baseline in standard deviations. |
| `is_baseline_anomaly` | boolean | True when the absolute z-score exceeds 2.5. |
| `isolation_forest_score` | double precision | IsolationForest decision function; null when the model was skipped. |
| `is_isolation_forest_anomaly` | boolean | True when IsolationForest labels the machine-day an outlier. |
| `scored_at` | timestamp with time zone | Timestamp of the latest scoring of this machine-day. |

### `public_staging.stg_machines` (view)

One row per machine, lightly renamed from the raw source.

| Colonne | Type | Description |
| --- | --- | --- |
| `machine_id` | text | Natural key for a machine. |
| `machine_name` | text | Human-readable machine name. |
| `machine_type` | text | Machine family (stamping_press, cnc_mill, welding_robot, assembly_line, packaging_unit). |
| `install_date` | date | Date the machine was installed. |
| `ingested_at` | timestamp with time zone | Timestamp at which the raw row was loaded. |

### `public_staging.stg_maintenance_events` (view)

One row per maintenance event, with duration_hours computed from start/end time.

| Colonne | Type | Description |
| --- | --- | --- |
| `maintenance_id` | text | Natural key for a maintenance intervention. |
| `machine_id` | text | Machine that was serviced. |
| `start_time` | timestamp without time zone | Local start time of the intervention. |
| `end_time` | timestamp without time zone | Local end time of the intervention. |
| `duration_hours` | numeric | Length of the intervention in hours, (end_time - start_time) / 3600 seconds. |
| `maintenance_type` | text | Kind of intervention (preventive, corrective or inspection). |
| `technician_id` | text | Technician who carried out the intervention. |
| `ingested_at` | timestamp with time zone | Timestamp at which the raw row was loaded. |

### `public_staging.stg_production_events` (view)

One row per production event, with production_date derived from the timestamp and has_unit_inconsistency flagging rows logged in kg instead of units (a known upstream data issue, not corrected here).

| Colonne | Type | Description |
| --- | --- | --- |
| `event_id` | text | Natural key for a production event. |
| `machine_id` | text | Machine that reported the event. |
| `event_timestamp` | timestamp without time zone | Local timestamp of the event. |
| `production_date` | date | Calendar day of event_timestamp (date_trunc to the day). |
| `product_code` | text | Code of the product made. |
| `quantity_produced` | integer | Quantity produced, in the unit given by the unit column. |
| `unit` | text | Unit as logged upstream (units or kg). |
| `has_unit_inconsistency` | boolean | True when unit is not 'units' — the quantity is not comparable with the others. |
| `shift` | text | Work shift (morning, afternoon or night). |
| `ingested_at` | timestamp with time zone | Timestamp at which the raw row was loaded. |

### `public_staging.stg_quality_checks` (view)

One row per quality check, with is_missing_inspector flagging null inspector_id.

| Colonne | Type | Description |
| --- | --- | --- |
| `check_id` | text | Natural key for a quality check. |
| `production_event_id` | text | Production event that was checked. |
| `check_timestamp` | timestamp without time zone | Local timestamp of the check. |
| `result` | text | Outcome of the check (pass or fail). |
| `defect_type` | text | Defect category when the check failed; may be null. |
| `inspector_id` | text | Inspector who ran the check; may be null. |
| `is_missing_inspector` | boolean | True when inspector_id is null. |
| `ingested_at` | timestamp with time zone | Timestamp at which the raw row was loaded. |

### `public_staging.stg_quarantine` (view)

One row per row rejected at ingestion, without the raw JSONB payload.

| Colonne | Type | Description |
| --- | --- | --- |
| `quarantine_id` | bigint | Surrogate key of the quarantined row. |
| `table_name` | text | Raw table the rejected row was meant for. |
| `row_reference` | text | Natural key of the rejected row as read in the CSV. |
| `reason` | text | Reason for the rejection. |
| `source_file` | text | Name of the CSV file the row came from. |
| `batch_id` | text | Ingestion batch that rejected the row. |
| `quarantined_at` | timestamp with time zone | Timestamp at which the row was quarantined. |

## Intermediate

### `public_intermediate.int_daily_machine_summary` (view)

One row per machine per day, aggregating volume, quality checks, and unit inconsistencies.

| Colonne | Type | Description |
| --- | --- | --- |
| `machine_day_key` | text | Surrogate key (machine_id + production_date). |
| `machine_id` | text | Machine the day belongs to. |
| `machine_type` | text | Machine family. |
| `production_date` | date | Calendar day. |
| `event_count` | bigint | Number of production events that day. |
| `total_quantity` | bigint | Sum of quantity_produced, mixing units and kg when unit_inconsistency_count > 0. |
| `checked_count` | bigint | Number of events that have a quality check. |
| `fail_count` | bigint | Number of events whose quality check failed. |
| `unit_inconsistency_count` | bigint | Number of events logged in kg instead of units. |

### `public_intermediate.int_production_enriched` (view)

One row per production event, enriched with machine type and its quality check result. A small number of events have more than one quality check (duplicate resends can trigger a duplicate downstream check); this model keeps the most recent one and sets has_duplicate_quality_checks so the fact isn't silently lost.

| Colonne | Type | Description |
| --- | --- | --- |
| `event_id` | text | Natural key for a production event. |
| `machine_id` | text | Machine that reported the event. |
| `machine_type` | text | Machine family, joined from stg_machines. |
| `production_date` | date | Calendar day of the event. |
| `product_code` | text | Code of the product made. |
| `quantity_produced` | integer | Quantity produced, in the unit given by the unit column. |
| `unit` | text | Unit as logged upstream (units or kg). |
| `has_unit_inconsistency` | boolean | True when unit is not 'units'. |
| `shift` | text | Work shift (morning, afternoon or night). |
| `check_id` | text | Most recent quality check for the event; null when the event was never checked. |
| `quality_result` | text | Result of that check (pass or fail); null when the event was never checked. |
| `defect_type` | text | Defect category of that check; null when no defect was recorded. |
| `has_duplicate_quality_checks` | boolean | True when the event had more than one quality check upstream. |

## Marts

### `public_marts.mart_anomaly_review` (base table)

One row per scored machine-day, joined to the production figures of that day so that a person can review each flag. The flags are candidates from a statistical model, not confirmed incidents. Empty until scripts/score_anomalies.py has run and this model is rebuilt.

| Colonne | Type | Description |
| --- | --- | --- |
| `production_day_id` | text | Machine-day key (machine_id + production_date). |
| `machine_id` | text | Machine the scored day belongs to. |
| `machine_type` | text | Machine family; null when the machine-day is no longer in mart_production_daily (stale score). |
| `production_date` | date | Scored calendar day. |
| `total_quantity` | integer | total_quantity of the machine-day at scoring time. |
| `baseline_mean` | numeric | Leave-one-out mean of the machine's other days, rounded to 1 decimal. |
| `baseline_z_score` | numeric | Distance to the baseline in standard deviations, rounded to 2 decimals. |
| `isolation_forest_score` | numeric | IsolationForest decision function rounded to 4 decimals; null when the model was skipped. |
| `defect_rate` | numeric | Defect rate of the machine-day, from mart_production_daily. |
| `unit_inconsistency_count` | bigint | Events of the machine-day logged in kg instead of units. |
| `flagged_by` | text | Method that flagged the machine-day (baseline, isolation_forest or both); null when none did. |
| `scored_at` | timestamp with time zone | Timestamp of the latest scoring of this machine-day. |

### `public_marts.mart_defect_trend` (base table)

One row per calendar day, all machines together: checks, failures, the day's defect rate and the rate over the 7 calendar days ending that day. Both rates are weighted by the number of checks and are null when there is no check, never 0.

| Colonne | Type | Description |
| --- | --- | --- |
| `production_date` | date | Calendar day. |
| `machine_count` | bigint | Number of machines that produced that day. |
| `checked_count` | numeric | Number of checked production events that day. |
| `fail_count` | numeric | Number of failed checks that day. |
| `defect_rate` | numeric | fail_count / checked_count rounded to 4 decimals; null when checked_count is 0. |
| `checked_count_7d` | numeric | Checked events over the 7 calendar days ending on production_date. |
| `fail_count_7d` | numeric | Failed checks over the same 7 calendar days. |
| `defect_rate_7d` | numeric | fail_count_7d / checked_count_7d rounded to 4 decimals; null when checked_count_7d is 0. |

### `public_marts.mart_ingestion_health` (base table)

One row per raw table. Loaded and quarantined row counts, rejection rate and the time of the latest load and rejection. Rows skipped as duplicates are not stored anywhere, so they are not counted here.

| Colonne | Type | Description |
| --- | --- | --- |
| `table_name` | text | Raw table (machines, production_events, quality_checks, maintenance_events). |
| `loaded_row_count` | bigint | Rows present in the raw table. |
| `quarantined_row_count` | bigint | Rows rejected for this table; 0 when none was rejected. |
| `rejection_rate` | numeric | quarantined / (loaded + quarantined), rounded to 4 decimals; null when the table received no row at all. |
| `last_loaded_at` | timestamp with time zone | Latest ingested_at in the raw table; null when it is empty. |
| `last_quarantined_at` | timestamp with time zone | Latest quarantined_at for this table; null when nothing was rejected. |

### `public_marts.mart_machine_downtime` (base table)

One row per machine, aggregating maintenance event count and total downtime hours.

| Colonne | Type | Description |
| --- | --- | --- |
| `machine_id` | text | Natural key for a machine. |
| `machine_name` | text | Human-readable machine name. |
| `machine_type` | text | Machine family. |
| `maintenance_event_count` | bigint | Number of maintenance interventions; 0 for a machine never serviced. |
| `total_downtime_hours` | numeric | Sum of duration_hours over all interventions; 0 for a machine never serviced. |
| `last_maintenance_end` | timestamp without time zone | End time of the latest intervention; null for a machine never serviced. |

### `public_marts.mart_production_daily` (base table)

One row per machine per day. Feeds the freshness/volume/defect-rate views of the Streamlit dashboard (Phase 6). defect_rate is null when no quality checks exist for that machine-day, not 0 — the two are not the same thing.

| Colonne | Type | Description |
| --- | --- | --- |
| `production_day_id` | text | Surrogate key (machine_id + production_date). |
| `machine_id` | text | Machine the day belongs to. |
| `machine_type` | text | Machine family. |
| `production_date` | date | Calendar day. |
| `event_count` | bigint | Number of production events that day. |
| `total_quantity` | bigint | Sum of quantity_produced; mixes units and kg when unit_inconsistency_count > 0. |
| `checked_count` | bigint | Number of events that have a quality check. |
| `fail_count` | bigint | Number of events whose quality check failed. |
| `defect_rate` | numeric | fail_count / checked_count rounded to 4 decimals; null when checked_count is 0. |
| `unit_inconsistency_count` | bigint | Number of events logged in kg instead of units. |

### `public_marts.mart_quality_summary` (base table)

One row per product code, aggregating pass/fail counts and defect rate.

| Colonne | Type | Description |
| --- | --- | --- |
| `product_code` | text | Code of the product. |
| `total_checks` | bigint | Number of production events of this product that have a quality check. |
| `pass_count` | bigint | Number of passed checks. |
| `fail_count` | bigint | Number of failed checks. |
| `defect_rate` | numeric | Null when total_checks is 0 — never silently treated as 0. |
| `defect_dimension_count` | bigint | Failed checks with defect_type dimension. |
| `defect_surface_finish_count` | bigint | Failed checks with defect_type surface_finish. |
| `defect_assembly_count` | bigint | Failed checks with defect_type assembly. |
| `defect_material_count` | bigint | Failed checks with defect_type material. |

### `public_marts.mart_quarantine_reasons` (base table)

One row per raw table and rejection reason, with the number of rejected rows.

| Colonne | Type | Description |
| --- | --- | --- |
| `table_name` | text | Raw table the rejected rows were meant for. |
| `reason` | text | Reason for the rejection. |
| `quarantined_row_count` | bigint | Number of rows rejected for this reason. |
| `last_quarantined_at` | timestamp with time zone | Latest rejection for this reason. |
