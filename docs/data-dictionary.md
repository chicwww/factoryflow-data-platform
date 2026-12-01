# Dictionnaire de données

Fichier généré par `make data-dictionary` à partir des artefacts dbt (`manifest.json` pour les descriptions, `catalog.json` pour les types réels dans PostgreSQL). Ne pas le modifier à la main : modifier les fichiers YAML de `dbt/models/` puis relancer la commande.

## Sources (schéma raw)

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

## Staging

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
