# CDC — Database nguồn cần chuẩn bị những gì

> Muốn Debezium bắt CDC từ Postgres, **database phải được cấu hình sẵn 3 tầng**:
> (1) tham số server, (2) quyền & role, (3) khai báo per-table. Thiếu bất kỳ tầng
> nào là CDC không chạy hoặc chạy sai. Doc này liệt kê đủ + giải thích *tại sao*.

## Tầng 1 — Tham số server (postgresql.conf)

Đây là cấu hình toàn server, thường do DBA/hạ tầng set, không set per-table được.

| Tham số | Giá trị | Tại sao |
|---|---|---|
| `wal_level` | `logical` | **Quan trọng nhất.** Mặc định `replica` chỉ đủ để phục hồi crash — WAL không chứa thông tin *cột nào đổi thành gì*. `logical` mới ghi đủ để dựng lại từng thay đổi ở mức dòng/cột. Không có nó → CDC bất khả thi. |
| `max_replication_slots` | ≥ số connector | Mỗi Debezium connector chiếm 1 replication slot. Hết slot → connector không khởi động. |
| `max_wal_senders` | ≥ số connector | Mỗi slot cần 1 tiến trình "wal sender" stream WAL ra ngoài. |

> Trong project này đã set sẵn qua compose: `command: postgres -c wal_level=logical`.
> Kiểm: `SHOW wal_level;` → phải ra `logical`.

## Tầng 2 — Role & quyền (least privilege)

Debezium **không** nên dùng superuser. Cần một role tối thiểu:

```sql
CREATE ROLE cdc_user WITH LOGIN PASSWORD '***' REPLICATION;
GRANT USAGE ON SCHEMA <schema> TO cdc_user;
GRANT SELECT ON ALL TABLES IN SCHEMA <schema> TO cdc_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA <schema> GRANT SELECT ON TABLES TO cdc_user;
```

| Quyền | Để làm gì |
|---|---|
| `REPLICATION` | Đọc WAL qua replication slot (đây là quyền cốt lõi, không cần superuser). |
| `SELECT` trên bảng | Làm **snapshot ban đầu** (Debezium `SELECT *` toàn bảng lần đầu). |
| `USAGE` trên schema | Truy cập được vào schema chứa bảng. |
| `ALTER DEFAULT PRIVILEGES` | Bảng tạo *sau này* cũng tự có SELECT — khỏi cấp lại tay. |

## Tầng 3 — Khai báo per-table

### 3a. Primary key
Bảng nên có PRIMARY KEY. Downstream (Flink upsert) dùng nó làm khoá mirror; DELETE cũng
định danh dòng qua PK.

### 3b. REPLICA IDENTITY — quyết định before-image
Điều khiển: khi UPDATE/DELETE, WAL ghi *bao nhiêu* thông tin về dòng **cũ**.

| Mode | before-image chứa | Cost | Dùng khi |
|---|---|---|---|
| `DEFAULT` | chỉ PK | rẻ nhất | downstream chỉ cần after + key |
| `USING INDEX idx` | cột trong 1 unique index | trung bình | cần vài cột cũ |
| `FULL` | **toàn bộ cột cũ** | **đắt** (UPDATE ghi cả row cũ vào WAL) | cần before đầy đủ / connector yêu cầu |

```sql
ALTER TABLE <schema>.<table> REPLICA IDENTITY FULL;
```
> Flink `debezium-avro-confluent` cần before đầy đủ cho UPDATE → phải `FULL`. Nhưng
> `FULL` làm phình WAL → production chỉ dùng cho bảng **churn thấp** (dimension). Bảng
> ghi dày (fact) nên cân nhắc `DEFAULT` + thiết kế downstream không cần before.
> Kiểm: `SELECT relreplident FROM pg_class WHERE relname='<table>';` → `f`=full, `d`=default.

### 3c. PUBLICATION — khai báo bảng nào được stream
Publication = danh sách bảng "được phép ra khỏi DB". Đây là **lọc phạm vi/bảo mật ở mức sớm nhất**.

```sql
CREATE PUBLICATION <pub> FOR TABLE <schema>.<table>;
-- thêm bảng sau này:
ALTER PUBLICATION <pub> ADD TABLE <schema>.<other>;
```
Production tạo publication **tường minh** (không để Debezium autocreate) để kiểm soát chính
xác cái gì bị capture — tránh vô tình stream bảng chứa PII.

### 3d. Replication slot
Debezium tự tạo slot (đặt tên qua `slot.name` trong connector). Slot = con trỏ "đã đọc
WAL tới đâu". **Rủi ro production quan trọng:** slot mà không ai đọc (connector chết/tắt)
sẽ **giữ WAL lại vô thời hạn** → ổ đĩa Postgres đầy → DB sập.
- Giám sát: `SELECT slot_name, active, pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS lag FROM pg_replication_slots;`
- Phòng: bật `heartbeat.interval.ms` ở connector (đẩy slot tiến kể cả bảng ít thay đổi);
  xoá slot mồ côi khi gỡ connector.

## Checklist "database sẵn sàng CDC"

- [ ] `wal_level = logical` (server)
- [ ] `max_replication_slots`, `max_wal_senders` đủ (server)
- [ ] Role có `REPLICATION` + `SELECT` (không superuser)
- [ ] Bảng có PRIMARY KEY
- [ ] `REPLICA IDENTITY` set đúng (FULL nếu cần before đầy đủ)
- [ ] `PUBLICATION` khai tường minh các bảng cần capture
- [ ] (Vận hành) Giám sát replication slot lag/disk

## Đã setup gì cho Olist (Phase 4)

| Lệnh đã chạy | Thuộc tầng | Vai trò |
|---|---|---|
| `wal_level=logical` (compose) | 1 | WAL ghi đủ thông tin logic |
| `CREATE SCHEMA olist` | — | namespace riêng cho source |
| `CREATE ROLE cdc_user ... REPLICATION` | 2 | user least-privilege cho Debezium |
| `GRANT USAGE/SELECT ...` | 2 | đủ quyền snapshot + đọc |
| `CREATE TABLE olist.sellers (... PRIMARY KEY)` | 3a | bảng nguồn có PK |
| `ALTER TABLE ... REPLICA IDENTITY FULL` | 3b | before-image đầy đủ cho UPDATE |
| `CREATE PUBLICATION olist_pub FOR TABLE olist.sellers` | 3c | chỉ `sellers` được stream |
| (Bước 2) `slot.name` trong connector | 3d | slot đặt tên để giám sát |

## Lệnh kiểm chứng nhanh

```sql
SHOW wal_level;                                             -- logical
\du cdc_user                                                -- có Replication
SELECT relreplident FROM pg_class WHERE relname='sellers';  -- f
SELECT * FROM pg_publication;                               -- olist_pub
SELECT * FROM pg_publication_tables WHERE pubname='olist_pub';
SELECT * FROM pg_replication_slots;                         -- sau khi connector chạy
```
