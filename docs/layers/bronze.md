# Bronze Layer

## Mục đích

Bronze là lớp **đầu vào** của lakehouse. Hai nguồn dùng hai chiến lược schema khác nhau — có chủ đích, để thấy trade-off:

| | API (`api_users_raw`) | CDC (`cdc_users`) |
|---|---|---|
| Chiến lược | Schema-on-read | Schema-on-write (Avro + Schema Registry) |
| Vì sao | JSON tự do, không kiểm soát producer | Postgres đã có schema cứng ở nguồn |
| Kiểu ghi | Append-only, raw payload | Upsert theo PK — mirror của bảng Postgres |
| Ai chịu việc parse | Silver (Spark) | Không ai — schema enforce từ nguồn |

Nguyên tắc chung: **Replay-safe** — Flink crash thì khởi động lại từ checkpoint; API có thể duplicate (Silver dedup), CDC upsert theo PK nên tự idempotent.

## Tables

### `iceberg.bronze.api_users_raw`

Dữ liệu từ FastAPI → Kafka topic `users_created` → Flink (`format = raw`) → Bronze. Không parse gì — mỗi Kafka message là một row.

| Column | Type | Nguồn | Mô tả |
|--------|------|-------|-------|
| payload | STRING | Kafka message | JSON string nguyên xi, Silver mới parse |
| kafka_topic | STRING | Kafka metadata | |
| kafka_partition | INT | Kafka metadata | |
| kafka_offset | BIGINT | Kafka metadata | Trace + dedup |
| kafka_ts | TIMESTAMP(3) | Kafka metadata | Thời điểm message vào Kafka |
| ingested_at | TIMESTAMP(3) | Flink `CURRENT_TIMESTAMP` | Thời điểm Flink nhận được |

### `iceberg.bronze.cdc_users`

Dữ liệu từ PostgreSQL → Debezium (**Avro** + Schema Registry) → Kafka topic `postgres.public.users` → Flink (`debezium-avro-confluent`) → Bronze.

Format `debezium-avro-confluent` lấy schema từ registry để giải mã và tự diễn giải envelope `before/after/op` thành changelog, Flink upsert vào Iceberg theo PK `id`. Bảng này vì thế là **mirror của bảng Postgres** — UPDATE/DELETE ở nguồn được áp thẳng vào đây. Lịch sử thay đổi xem qua Iceberg snapshot/time-travel.

| Column | Type | Nguồn | Mô tả |
|--------|------|-------|-------|
| id | INT | Avro `after.id` | Primary key (upsert key) |
| name | STRING | Avro `after.name` | |
| email | STRING | Avro `after.email` | |
| department | STRING | Avro `after.department` | |
| ingested_at | TIMESTAMP(3) | Kafka record timestamp | Thời điểm Debezium produce message |

## Storage

- **Format**: Apache Iceberg (format-version 2) + Parquet
- **Location**: `s3://warehouse/bronze/` (MinIO)
- **Commit cycle**: sau mỗi Flink checkpoint (30 giây)
- **Visibility**: data visible sau khi Flink commit Parquet file hoàn chỉnh

## Query Bronze (Trino)

```bash
docker exec -it trino trino
```

```sql
-- API users mới nhất
SELECT username, email, gender, ingested_at
FROM iceberg.bronze.api_users_raw
ORDER BY ingested_at DESC
LIMIT 20;

-- CDC mirror — trạng thái hiện tại của bảng Postgres
SELECT id, name, email, department, ingested_at
FROM iceberg.bronze.cdc_users
ORDER BY id;

-- Đếm records
SELECT COUNT(*) FROM iceberg.bronze.api_users_raw;
SELECT COUNT(*) FROM iceberg.bronze.cdc_users;
-- cdc_users phải BẰNG số row trong bảng Postgres (mirror)

-- Lịch sử thay đổi của CDC mirror qua Iceberg time-travel
SELECT snapshot_id, committed_at, operation
FROM iceberg.bronze."cdc_users$snapshots"
ORDER BY committed_at DESC;

-- Xem metadata Iceberg
SELECT snapshot_id, committed_at, operation
FROM iceberg.bronze."api_users_raw$snapshots"
ORDER BY committed_at DESC;
```

## Latency

Thời gian từ lúc POST API đến lúc Bronze có thể query được:

```
POST request → Kafka (< 100ms) → Flink nhận (< 1s) → checkpoint (0-30s) → commit → visible
```

Tổng: **10–60 giây** (trung bình ~30s tùy thời điểm checkpoint).

Đây là đặc tính của Iceberg file-based format, không phải hạn chế của Flink hay Kafka.
