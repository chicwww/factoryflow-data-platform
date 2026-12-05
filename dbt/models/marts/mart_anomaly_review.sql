-- One row per scored machine-day, next to the production figures of that
-- day, so that a person can check a flag against the facts. flagged_by says
-- which method raised the flag; null means neither did.
with scores as (
    select * from {{ ref('stg_anomaly_scores') }}
),

daily as (
    select * from {{ ref('mart_production_daily') }}
)

select
    scores.production_day_id,
    scores.machine_id,
    daily.machine_type,
    scores.production_date,
    scores.total_quantity,
    round(scores.baseline_mean::numeric, 1) as baseline_mean,
    round(scores.baseline_z_score::numeric, 2) as baseline_z_score,
    round(scores.isolation_forest_score::numeric, 4) as isolation_forest_score,
    daily.defect_rate,
    daily.unit_inconsistency_count,
    case
        when scores.is_baseline_anomaly and scores.is_isolation_forest_anomaly then 'both'
        when scores.is_baseline_anomaly then 'baseline'
        when scores.is_isolation_forest_anomaly then 'isolation_forest'
    end as flagged_by,
    scores.scored_at
from scores
left join daily
    on scores.production_day_id = daily.production_day_id
