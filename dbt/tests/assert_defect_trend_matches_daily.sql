-- Returns a row when the trend mart loses or invents checks or failures
-- compared with mart_production_daily, or when a rate leaves [0, 1].
select 'totals differ' as problem
from (
    select sum(checked_count) as checked, sum(fail_count) as failed
    from {{ ref('mart_defect_trend') }}
) as trend
cross join (
    select sum(checked_count) as checked, sum(fail_count) as failed
    from {{ ref('mart_production_daily') }}
) as daily
where coalesce(trend.checked, 0) <> coalesce(daily.checked, 0)
    or coalesce(trend.failed, 0) <> coalesce(daily.failed, 0)

union all

select 'rate out of bounds'
from {{ ref('mart_defect_trend') }}
where defect_rate not between 0 and 1 or defect_rate_7d not between 0 and 1
