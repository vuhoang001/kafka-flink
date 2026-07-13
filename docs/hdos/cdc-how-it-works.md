# CDC HDOS — Cơ chế hoạt động & Hướng dẫn tự test

Tài liệu này giải thích **CDC chạy thế nào** và **bạn tự kiểm chứng nó ra sao**.
Vận hành hằng ngày (bật/tắt/reset) xem [`cdc-runbook.md`](cdc-runbook.md).

---

## 1. Toàn cảnh: một thay đổi đi từ HIS đến Iceberg như thế nào

```
  ① BS sửa hồ sơ BN trên HIS
     UPDATE tb_patient SET ... WHERE patientid = 307331
              │
              ▼
  ② Postgres ghi vào WAL (Write-Ahead Log)
     wal_level = logical  → WAL chứa đủ thông tin logic để dựng lại row
     REPLICA IDENTITY FULL → ghi CẢ row cũ (before) lẫn row mới (after)
              │
              ▼
  ③ Replication slot `hdos_patient_slot` (plugin pgoutput)
     Postgres GIỮ WAL lại cho tới khi consumer xác nhận đã đọc xong.
     Publication `hdos_pub` lọc: chỉ tb_patient được phát ra.
              │
              ▼
  ④ Debezium (chạy trong Kafka Connect, connector `hdos-patient-src`)
     Đọc slot → dựng message {op, before, after, source}
     column.include.list → CHỈ 20 cột an toàn, PII bị chặn tại đây
     Serialize Avro, đăng ký schema vào Schema Registry
              │
              ▼
  ⑤ Kafka topic `hdos.public.tb_patient`
     Key = patientid, Value = Avro envelope
              │
              ▼
  ⑥ Flink job `hdos-patient-cdc-bronze`
     Format debezium-avro-confluent đọc envelope → dựng CHANGELOG:
        op=c (insert) → +I
        op=u (update) → -U (dùng `before`) rồi +U (dùng `after`)
        op=d (delete) → -D
     Checkpoint mỗi 60s (EXACTLY_ONCE)
              │
              ▼
  ⑦ Iceberg `hdos_bronze.patient_cdc` (bucket hdos-warehouse)
     write.upsert.enabled = true, PRIMARY KEY (patientid)
     → MERGE theo patientid, KHÔNG append dòng trùng
              │
              ▼
  ⑧ Trino đọc ra
```

**Độ trễ thực đo: ~15 giây** từ lúc UPDATE trên HIS tới lúc thấy trong Trino.

---

## 2. Vì sao từng mảnh phải có

### `wal_level = logical` (trên HIS, cần restart Postgres)

`replica` (mặc định) chỉ đủ cho streaming replication vật lý — WAL chứa "sửa byte ở
block X", không đủ để dựng lại "row nào, cột nào đổi". `logical` mới cho phép logical
decoding. **Không có nó, Debezium không chạy được**, không có đường lách.

### `REPLICA IDENTITY FULL` (trên `tb_patient`)

Đây là mảnh đã làm chúng ta vỡ trận lần đầu. Mặc định (`DEFAULT`), Postgres chỉ ghi
**primary key** của row cũ vào WAL → Debezium phát `before = null`.

Flink cần `before` để dựng bản ghi `-U` (retract giá trị cũ) trong changelog. Không có
nó, Flink ném:

```
IllegalStateException: The "before" field of UPDATE message is null
```

Triệu chứng đặc trưng: **snapshot chạy ngon** (toàn INSERT, không cần `before`), rồi
**UPDATE ĐẦU TIÊN giết job**. Đừng nhầm là "CDC chạy được" chỉ vì thấy đủ dòng snapshot.

Cái giá của `FULL`: mỗi UPDATE bắt Postgres ghi before-image đủ **129 cột** vào WAL.
Chấp nhận được vì `ehchis_0604` là **bản copy cho DW**. **Đừng làm thế trên HIS
production thật** mà chưa cân nhắc lượng WAL.

### `heartbeat.interval.ms = 10000`

`tb_patient` ít thay đổi, nhưng HIS là DB bận. Nếu Debezium không gửi gì, `restart_lsn`
của slot **đứng yên** trong khi WAL toàn cục vẫn phình → Postgres phải giữ lại lượng WAL
ngày càng lớn dù bảng ta theo dõi chẳng đổi gì. Heartbeat ép slot tiến đều.

Đây là lý do `wal_lag` đo được luôn nhỏ (~144 kB) thay vì phình vô hạn.

### `max_slot_wal_keep_size = 10GB` (van an toàn)

Mặc định `-1` = giữ WAL **vô hạn** cho slot. Slot kẹt (Kafka Connect chết, hoặc bạn
`docker compose down` mà quên drop slot) → WAL chất đống → **đầy disk → sập DB**.

Đặt 10GB nghĩa là: nếu slot tụt lại quá 10GB, Postgres **bỏ slot** thay vì tự sát. Mất
CDC (phải snapshot lại) còn hơn mất DB bệnh viện.

### `write.upsert.enabled = true` + `PRIMARY KEY (patientid)`

Bronze là **mirror trạng thái hiện tại**, không phải log thay đổi. Upsert theo PK nên
UPDATE cùng một bệnh nhân 10 lần vẫn chỉ có 1 dòng. Đây là lý do `count` phải **đứng yên
ở 16141** sau khi UPDATE — nếu nó tăng lên 16142, sink đang append sai.

### `column.include.list` (20/129 cột)

`tb_patient` chứa PII (họ tên, CMND, CCCD, điện thoại, email, địa chỉ, ảnh) và dữ liệu
sức khoẻ (tiền sử bệnh, dị ứng, bệnh mãn tính), thậm chí cột `oliupass`. Chỉ 20 cột an
toàn được stream. **PII bị chặn tại Debezium, không bao giờ chạm Kafka hay Iceberg.**

Lưu ý thật thà: Postgres 14 **không hỗ trợ column list trong publication** (cần PG15+),
nên PII vẫn đi qua WAL vào tiến trình Debezium (trong RAM) rồi mới bị loại. Nếu chuẩn bảo
mật đòi PII không rời DB, cần giải pháp khác.

### Checkpoint 60s = biên giới commit

Iceberg **chỉ commit khi Flink checkpoint xong**. Trước checkpoint đầu tiên, dữ liệu nằm
trong bộ nhớ Flink và Trino **không thấy gì** → `count` ra `0`.

**Đây KHÔNG phải lỗi.** Đếm ngay sau khi submit job thì luôn ra 0. Phải đợi qua 60 giây.

---

## 3. Tự test — 3 kịch bản

### Chuẩn bị: mở 2 cửa sổ

```bash
# Cửa sổ A — HIS (nguồn)
psql "postgresql://lh_serving:345357@192.168.100.67:5432/ehchis_0604"

# Cửa sổ B — Trino (đích), trên server .60
make trino
```

Kiểm tra sức khoẻ trước khi test — cả 4 dòng phải xanh:

```bash
make hdos-cdc-status    # connector RUNNING + task RUNNING
docker exec flink-jobmanager flink list          # job RUNNING
make hdos-cdc-count                              # 16141
```

```sql
-- trên HIS: slot phải active, wal_lag phải nhỏ
SELECT slot_name, active,
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS wal_lag
FROM pg_replication_slots;
```

---

### Test 1 — UPDATE (quan trọng nhất)

Đây là kịch bản đã từng giết job. Nó kiểm chứng `REPLICA IDENTITY FULL`.

**Cửa sổ A (HIS):**
```sql
SELECT patientid, patientcode, version FROM tb_patient WHERE patientid = 307331;
UPDATE tb_patient SET version = now() WHERE patientid = 307331;
SELECT version FROM tb_patient WHERE patientid = 307331;   -- ghi lại giá trị này
```

**Đợi 60-90 giây** (một chu kỳ checkpoint).

**Cửa sổ B (Trino):**
```sql
SELECT patientid, version FROM iceberg.hdos_bronze.patient_cdc WHERE patientid = 307331;
SELECT count(*) FROM iceberg.hdos_bronze.patient_cdc;
```

| Kỳ vọng | Ý nghĩa |
|---|---|
| `version` khớp giá trị bên HIS | ✅ streaming chạy |
| `count` vẫn **16141** (không phải 16142) | ✅ upsert theo PK đúng |
| Flink job vẫn RUNNING | ✅ nuốt được UPDATE, `before` có mặt |

**Nếu job chết** → gần như chắc chắn `REPLICA IDENTITY` bị đổi về `DEFAULT`. Kiểm tra:
```sql
SELECT relreplident FROM pg_class WHERE relname = 'tb_patient';   -- phải là 'f'
```

---

### Test 2 — INSERT (bệnh nhân mới)

⚠️ Test này **ghi một dòng mới vào HIS**. Dùng `patientcode` dễ nhận biết để còn dọn.

**Cửa sổ A (HIS):**
```sql
INSERT INTO tb_patient (patientid, patientcode, birthdayyear, dm_gioitinhid, version)
VALUES (999999001, 'TEST-CDC-001', 1990, 1, now());
```

**Đợi 60-90s. Cửa sổ B (Trino):**
```sql
SELECT patientid, patientcode, birthdayyear FROM iceberg.hdos_bronze.patient_cdc
WHERE patientid = 999999001;
SELECT count(*) FROM iceberg.hdos_bronze.patient_cdc;   -- phải là 16142
```

| Kỳ vọng | Ý nghĩa |
|---|---|
| Thấy dòng `TEST-CDC-001` | ✅ INSERT chảy về |
| `count` = **16142** (tăng 1) | ✅ dòng mới thật, không phải upsert nhầm |

---

### Test 3 — DELETE

**CHƯA ĐƯỢC KIỂM CHỨNG** — chỉ xoá dòng test bạn vừa tạo ở Test 2, **tuyệt đối không
xoá bệnh nhân thật**.

**Cửa sổ A (HIS):**
```sql
DELETE FROM tb_patient WHERE patientid = 999999001;
```

**Đợi 60-90s. Cửa sổ B (Trino):**
```sql
SELECT count(*) FROM iceberg.hdos_bronze.patient_cdc WHERE patientid = 999999001;  -- 0?
SELECT count(*) FROM iceberg.hdos_bronze.patient_cdc;                              -- 16141?
```

Về lý thuyết Debezium phát `op=d`, Flink dựng `-D`, Iceberg upsert xoá dòng. Nhưng
connector đang đặt `tombstones.on.delete = false`, nên **hành vi thật cần kiểm chứng**.
Nếu dòng KHÔNG bị xoá khỏi Iceberg, đó là phát hiện thật cần xử lý — báo lại.

---

## 4. Bảng tra lỗi (những lỗi đã thực sự gặp)

| Triệu chứng | Nguyên nhân | Xử lý |
|---|---|---|
| `count` = 0 ngay sau submit Flink | Chưa qua checkpoint đầu (60s) | **Đợi.** Không phải lỗi. |
| Job chết: `The "before" field of UPDATE message is null` | `REPLICA IDENTITY` = default | `ALTER TABLE tb_patient REPLICA IDENTITY FULL` + reset pipeline |
| Job chết: `UnknownTopicOrPartitionException` | Submit Flink khi topic chưa tồn tại | Dùng `make hdos-cdc-wait` trước `make hdos-cdc-flink` |
| Deploy lại connector nhưng topic không được tạo | Kafka Connect giữ offset cũ theo TÊN connector (Connect 7.4 chưa có API reset) | Đổi `CDC_CONN` trong Makefile sang tên mới |
| Connector fail: `wal_level must be 'logical' but is 'replica'` | Chưa restart Postgres sau `ALTER SYSTEM` | `sudo pg_ctlcluster 14 main restart` trên `.67` |
| Connector fail: `password authentication failed for user "cdc_user"` | Chưa chạy `cdc/hdos-cdc-setup.sql` | Chạy script bằng superuser trên HIS |
| `"tasks": []` ngay sau PUT config | Task chưa kịp đăng ký | Đợi vài giây, gọi lại `make hdos-cdc-status` |

---

## 5. Theo dõi & tắt an toàn

**Chỉ số duy nhất phải canh — `wal_lag`:**

```sql
SELECT slot_name, active,
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS wal_lag
FROM pg_replication_slots;
```

Bình thường: vài chục tới vài trăm kB, lên xuống. Nguy hiểm: **tăng đều, không bao giờ
tụt** → slot kẹt. Xử lý ngay, đừng đợi chạm 10GB.

**Tắt CDC — làm đủ 2 bước:**

```bash
make hdos-cdc-down       # xoá connector
```
```sql
-- trên HIS — BƯỚC NÀY KHÔNG ĐƯỢC QUÊN
SELECT pg_drop_replication_slot('hdos_patient_slot');
```

Chỉ `docker compose down` mà bỏ bước 2 = slot vẫn sống, WAL phình trên HIS.
