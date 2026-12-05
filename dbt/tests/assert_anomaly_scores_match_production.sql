-- Returns the failing rows: a score for a machine-day that no longer exists
-- in mart_production_daily (stale score), or a score whose total_quantity
-- differs from the production figure it was computed from (scoring ran on
-- older data and was not refreshed).
select production_day_id, 'no matching production day' as problem
from {{ ref('mart_anomaly_review') }}
where machine_type is null

union all

select review.production_day_id, 'quantity changed since scoring'
from {{ ref('mart_anomaly_review') }} as review
inner join {{ ref('mart_production_daily') }} as daily
    on review.production_day_id = daily.production_day_id
where review.total_quantity <> daily.total_quantity
