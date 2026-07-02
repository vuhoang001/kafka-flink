{{
  config(
    materialized        = 'incremental',
    incremental_strategy = 'merge',
    unique_key          = 'id',
    file_format         = 'iceberg',
    on_schema_change    = 'sync_all_columns'
  )
}}

-- Silver: trạng thái mới nhất của mỗi user trong PostgreSQL.
-- Bronze cdc_users đã là mirror có schema cứng (Avro + Schema Registry,
-- Flink upsert theo id) — không còn envelope op/ts_ms để xử lý,
-- chỉ cần làm sạch + incremental merge.
SELECT
    id,
    TRIM(name)                 AS name,
    LOWER(TRIM(email))         AS email,
    TRIM(department)           AS department,
    ingested_at
FROM {{ source('bronze', 'cdc_users') }}
WHERE id   IS NOT NULL
  AND name IS NOT NULL

{% if is_incremental() %}
  AND ingested_at > (
    SELECT COALESCE(MAX(ingested_at), TIMESTAMP '1970-01-01 00:00:00')
    FROM {{ this }}
  )
{% endif %}
