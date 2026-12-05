-- One row per calendar day, all machines together. The daily defect rate is
-- weighted by the number of checks (sum of failures / sum of checks), and
-- the rolling rate covers the 7 calendar days ending on that day: the RANGE
-- frame counts days, so a day with no production is not replaced by an
-- older one.
with daily as (
    select
        production_date,
        count(distinct machine_id) as machine_count,
        sum(checked_count) as checked_count,
        sum(fail_count) as fail_count
    from {{ ref('mart_production_daily') }}
    group by production_date
),

rolling as (
    select
        *,
        sum(checked_count) over last_7_days as checked_count_7d,
        sum(fail_count) over last_7_days as fail_count_7d
    from daily
    window last_7_days as (
        order by production_date
        range between interval '6 days' preceding and current row
    )
)

select
    production_date,
    machine_count,
    checked_count,
    fail_count,
    case when checked_count > 0 then round(fail_count::numeric / checked_count, 4) end
        as defect_rate,
    checked_count_7d,
    fail_count_7d,
    case when checked_count_7d > 0 then round(fail_count_7d::numeric / checked_count_7d, 4) end
        as defect_rate_7d
from rolling
