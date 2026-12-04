-- raw_data (JSONB) is left out on purpose: the dashboard only needs counts
-- and reasons, and the full rejected row stays available in raw.quarantine.
with source as (
    select * from {{ source('raw', 'quarantine') }}
)

select
    id as quarantine_id,
    table_name,
    row_reference,
    reason,
    source_file,
    batch_id,
    quarantined_at
from source
