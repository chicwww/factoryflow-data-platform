-- One row per raw table and rejection reason.
select
    table_name,
    reason,
    count(*) as quarantined_row_count,
    max(quarantined_at) as last_quarantined_at
from {{ ref('stg_quarantine') }}
group by table_name, reason
