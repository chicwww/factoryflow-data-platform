-- Output of scripts/score_anomalies.py, one row per scored machine-day.
-- These are signals from a statistical model, not verified facts: the marts
-- built on top keep them in their own table, never blended into the
-- production figures.
with source as (
    select * from {{ source('raw', 'anomaly_scores') }}
)

select
    machine_day_key as production_day_id,
    machine_id,
    production_date,
    total_quantity,
    baseline_mean,
    baseline_stddev,
    baseline_z_score,
    is_baseline_anomaly,
    isolation_forest_score,
    is_isolation_forest_anomaly,
    scored_at
from source
