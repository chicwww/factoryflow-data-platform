-- One row per raw table: how many rows were loaded, how many were rejected,
-- and when each happened last. Feeds the freshness, volume and rejection
-- views of the dashboard.
with loaded as (
    select 'machines' as table_name, count(*) as loaded_row_count, max(ingested_at) as last_loaded_at
    from {{ ref('stg_machines') }}
    union all
    select 'production_events', count(*), max(ingested_at)
    from {{ ref('stg_production_events') }}
    union all
    select 'quality_checks', count(*), max(ingested_at)
    from {{ ref('stg_quality_checks') }}
    union all
    select 'maintenance_events', count(*), max(ingested_at)
    from {{ ref('stg_maintenance_events') }}
),

rejected as (
    select
        table_name,
        count(*) as quarantined_row_count,
        max(quarantined_at) as last_quarantined_at
    from {{ ref('stg_quarantine') }}
    group by table_name
)

select
    loaded.table_name,
    loaded.loaded_row_count,
    coalesce(rejected.quarantined_row_count, 0) as quarantined_row_count,
    case
        when loaded.loaded_row_count + coalesce(rejected.quarantined_row_count, 0) = 0 then null
        else round(
            coalesce(rejected.quarantined_row_count, 0)::numeric
            / (loaded.loaded_row_count + coalesce(rejected.quarantined_row_count, 0)),
            4
        )
    end as rejection_rate,
    loaded.last_loaded_at,
    rejected.last_quarantined_at
from loaded
left join rejected
    on loaded.table_name = rejected.table_name
