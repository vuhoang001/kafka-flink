# Kafka & Debezium

## Kafka

### Cấu hình

- **Mode**: KRaft (không cần ZooKeeper)
- **Image**: `confluentinc/cp-kafka:7.4.0`
- **Cluster ID**: `MkU3OEVBNTcwNTJENDM2Qk`
- **Replication factor**: 1 (single broker, dev only)

### Topics

| Topic | Producer | Consumer | Format | Nội dung |
|-------|----------|----------|--------|---------|
| `users_created` | FastAPI | Flink | JSON tự do | JSON user từ HTTP API |
| `postgres.public.users` | Debezium | Flink | **Avro + Schema Registry** | CDC events từ PostgreSQL |

### Lệnh quản lý

```bash
# List topics
docker exec broker kafka-topics \
  --bootstrap-server localhost:9092 --list

# Xem messages trong topic
docker exec broker kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic users_created \
  --from-beginning \
  --max-messages 5

# Xem CDC messages — topic này là Avro binary, PHẢI dùng avro-console-consumer
# (chạy từ container schema-registry vì nó có sẵn tool này)
docker exec schema-registry kafka-avro-console-consumer \
  --bootstrap-server broker:29092 \
  --topic postgres.public.users \
  --property schema.registry.url=http://localhost:8081 \
  --from-beginning \
  --max-messages 5

# Consumer group lag (Flink lag)
docker exec broker kafka-consumer-groups \
  --bootstrap-server localhost:9092 \
  --describe --group flink-api-group

docker exec broker kafka-consumer-groups \
  --bootstrap-server localhost:9092 \
  --describe --group flink-cdc-group
```

## Debezium (Kafka Connect)

### Vai trò

Debezium đọc PostgreSQL **Write-Ahead Log (WAL)** để capture INSERT, UPDATE, DELETE mà không cần thay đổi application code.

Yêu cầu PostgreSQL:
- `wal_level = logical` (đã set trong docker-compose: `command: postgres -c wal_level=logical`)
- `POSTGRES_HOST_AUTH_METHOD: md5` (Debezium cần md5, không phải scram)

### Avro + Schema Registry ("free lunch" của CDC)

Postgres đã có schema cứng ở nguồn, nên Debezium **tự sinh Avro schema từ cấu
trúc bảng** và đăng ký vào Schema Registry — không phải viết schema tay:

- `value.converter = io.confluent.connect.avro.AvroConverter` → message trên
  topic là Avro binary (5 byte đầu: magic byte + schema ID), nhỏ hơn JSON nhiều
- Schema Registry giữ schema theo subject `postgres.public.users-value`,
  kiểm tra tương thích khi schema thay đổi (ALTER TABLE)
- Consumer (Flink) lấy schema từ registry để giải mã — format
  `debezium-avro-confluent`, không cần khai schema trong code

Image chú ý: dùng `cp-kafka-connect` + cài Debezium qua confluent-hub
(xem `cdc/Dockerfile`) — image `debezium/connect` gốc **không có** AvroConverter.

```bash
# Xem schema Debezium đã đăng ký
curl -s http://localhost:8085/subjects
curl -s http://localhost:8085/subjects/postgres.public.users-value/versions/latest \
  | python3 -m json.tool
```

### Connector config

File: `cdc/postgres-connector.json` — chỉ chứa phần config (không bọc `{name, config}`)
vì được đăng ký qua `PUT /connectors/postgres-connector/config`. PUT idempotent:
tạo mới nếu chưa có, **cập nhật nếu đã có** — POST trả 409 khi connector tồn tại
nên sửa config sẽ không bao giờ được áp dụng.

```json
{
  "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
  "database.hostname": "postgres",
  "database.port": "5432",
  "database.user": "postgres",
  "database.password": "postgres",
  "database.dbname": "mydb",
  "topic.prefix": "postgres",
  "table.include.list": "public.users",
  "plugin.name": "pgoutput",
  "slot.name": "debezium_slot",
  "key.converter": "org.apache.kafka.connect.json.JsonConverter",
  "key.converter.schemas.enable": "false",
  "value.converter": "io.confluent.connect.avro.AvroConverter",
  "value.converter.schema.registry.url": "http://schema-registry:8081",
  "tombstones.on.delete": "false"
}
```

### CDC Message format (envelope Debezium, giờ được encode Avro)

```json
{
  "after": {
    "id": 1,
    "name": "Alice Nguyen",
    "email": "alice@example.com",
    "department": "Engineering"
  },
  "op": "c",
  "ts_ms": 1719619200000
}
```

| `op` | Ý nghĩa |
|------|---------|
| `r` | Read/snapshot — initial load khi connector đăng ký lần đầu |
| `c` | Create — INSERT |
| `u` | Update — UPDATE |
| `d` | Delete — DELETE (field `after` = null) |

Flink format `debezium-avro-confluent` tự diễn giải envelope này thành
changelog (INSERT/UPDATE/DELETE) — code Flink chỉ khai cột business.

### Quản lý connector

```bash
# Xem trạng thái connector
curl -s http://localhost:8083/connectors/postgres-connector/status \
  | python3 -m json.tool

# Đăng ký / cập nhật config (idempotent)
curl -X PUT http://localhost:8083/connectors/postgres-connector/config \
  -H "Content-Type: application/json" \
  -d @cdc/postgres-connector.json

# Xóa connector (nếu cần làm lại từ đầu)
curl -X DELETE http://localhost:8083/connectors/postgres-connector

# Xem danh sách connectors
curl -s http://localhost:8083/connectors | python3 -m json.tool

# Pause / Resume
curl -X PUT http://localhost:8083/connectors/postgres-connector/pause
curl -X PUT http://localhost:8083/connectors/postgres-connector/resume
```

### Lưu ý REPLICA IDENTITY FULL

Bảng nguồn **bắt buộc** phải set `REPLICA IDENTITY FULL` (đã có trong `init.sql`):

```sql
ALTER TABLE users REPLICA IDENTITY FULL;
```

Mặc định (`DEFAULT`) WAL chỉ ghi PK của row cũ → Debezium emit UPDATE với
`before = null` → Flink format `debezium-avro-confluent` crash:
`The "before" field of UPDATE message is null`. Tệ hơn: message lỗi đã nằm trên
topic là poison message — Flink restart-loop mãi trên đúng offset đó. Cách xử lý
khi dính: ALTER bảng, rồi reset topic (stack này: `docker compose down && up -d`
vì Kafka không có volume) để snapshot lại từ đầu.

### Lưu ý replication slot

Debezium tạo replication slot `debezium_slot` trong PostgreSQL. Nếu Debezium bị stop mà slot không được xóa, PostgreSQL sẽ giữ WAL và disk có thể đầy theo thời gian.

```bash
# Xem replication slots
docker exec postgres psql -U postgres -c "SELECT slot_name, active FROM pg_replication_slots;"

# Nếu cần xóa slot thủ công (khi Debezium đã được xóa)
docker exec postgres psql -U postgres -c "SELECT pg_drop_replication_slot('debezium_slot');"
```
