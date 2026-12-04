-- Returns the failing rows: a rejection rate outside [0, 1], or a mart whose
-- total of rejected rows differs from the per-reason breakdown.
select table_name, 'rate out of bounds' as problem
from {{ ref('mart_ingestion_health') }}
where rejection_rate < 0 or rejection_rate > 1

union all

select 'all tables', 'totals differ'
from (select sum(quarantined_row_count) as n from {{ ref('mart_ingestion_health') }}) as health
cross join (select sum(quarantined_row_count) as n from {{ ref('mart_quarantine_reasons') }}) as reasons
where coalesce(health.n, 0) <> coalesce(reasons.n, 0)
