# Runbook — CDC HDOS tb_patient (từ lúc SSH vào server)

Nguồn: HIS `192.168.100.67:5432/ehchis_0604` → Debezium → Kafka → Flink → Iceberg
`hdos_bronze.patient_cdc` (bucket `hdos-warehouse`).

Server chạy stack: `192.168.100.60`, repo `~/kafka-flink`.

---

## Bước 0 — ĐIỀU KIỆN TIÊN QUYẾT (làm 1 lần, cần DBA)

**Chưa xong bước này thì mọi bước CDC bên dưới sẽ fail.** Đo ngày 2026-07-13:
`wal_level = replica`, cần `logical` → **phải restart Postgres HIS**.

Đưa `cdc/hdos-cdc-setup.sql` cho DBA. Tóm tắt họ cần làm:

```sql
ALTER SYSTEM SET wal_level = 'logical';
ALTER SYSTEM SET max_slot_wal_keep_size = '10GB';   -- van an toàn, BẮT BUỘC
-- restart postgres
```

rồi chạy script (tạo `cdc_user` + publication `hdos_pub`).

Xác nhận từ máy bất kỳ trước khi đi tiếp:

```bash
psql "postgresql://lh_serving:345357@192.168.100.67:5432/ehchis_0604" \
     -c "SHOW wal_level;" -c "SELECT pubname FROM pg_publication;"
# kỳ vọng: logical  +  hdos_pub
```

Nếu ra `replica` → DỪNG. Chưa restart thì Debezium không chạy.

---

## Bước 1 — Vào server, lấy code mới

```bash
ssh ubuntu@192.168.100.60
cd ~/kafka-flink
git pull
```

## Bước 2 — Sửa `.env` (KHÔNG đi theo git pull)

`.env` bị gitignore nên code mới về nhưng config thì không. Phải sửa tay:

```bash
sed -i 's|^HIS_JDBC_URL=.*|HIS_JDBC_URL=jdbc:postgresql://192.168.100.67:5432/ehchis_0604|' .env
sed -i 's|^HIS_USER=.*|HIS_USER=lh_serving|' .env
sed -i 's|^HIS_PASSWORD=.*|HIS_PASSWORD=345357|' .env
grep '^HIS_' .env
```

Mật khẩu `cdc_user` trong `cdc/hdos-patient-connector.json` đang để `cdc_pass` —
sửa cho khớp cái DBA thực sự đặt.

## Bước 3 — Bật hạ tầng

```bash
make up          # minio, minio-init, iceberg-rest, spark-master, spark-worker
make cdc-up      # postgres, broker, schema-registry, kafka-connect
make flink-up    # flink-jobmanager, flink-taskmanager
docker compose up -d trino     # 'make up' KHÔNG bật trino, mà bước kiểm chứng cần
```

Đợi kafka-connect sẵn sàng (mất ~30-60s), đừng deploy connector sớm:

```bash
until curl -sf http://localhost:8083/connectors >/dev/null; do sleep 3; echo waiting; done
echo "kafka-connect OK"
```

Kiểm tra container tới được HIS:

```bash
docker exec kafka-connect bash -c \
  'timeout 5 bash -c "</dev/tcp/192.168.100.67/5432" && echo REACHABLE || echo BLOCKED'
```

`BLOCKED` = `pg_hba.conf` của HIS chưa cho IP server `.60` vào → xin DBA whitelist.

## Bước 4 — Deploy Debezium connector

```bash
make hdos-cdc-deploy
make hdos-cdc-status      # phải thấy state: RUNNING (cả connector lẫn task)
```

Nếu `FAILED`, đọc lỗi ngay trong output đó. Lỗi hay gặp:
- `wal_level` chưa logical → quay lại Bước 0.
- auth fail → sai password `cdc_user`.
- publication không tồn tại → DBA chưa chạy script.

Snapshot 16,141 dòng `tb_patient` sẽ chảy vào topic `hdos.public.tb_patient`:

```bash
docker exec broker kafka-topics --bootstrap-server localhost:9092 --list | grep hdos
```

## Bước 5 — ĐỢI topic rồi mới submit Flink

**Thứ tự này bắt buộc.** Submit Flink khi topic chưa tồn tại → job chết ngay với
`UnknownTopicOrPartitionException: This server does not host this topic-partition`.

```bash
make hdos-cdc-wait      # chặn tới khi topic hdos.public.tb_patient xuất hiện
make hdos-cdc-flink
```

Xem job sống không: Flink UI `http://192.168.100.60:18081` (hoặc
`docker exec flink-jobmanager flink list`).

## Bước 6 — Kiểm chứng

```bash
make hdos-cdc-count      # kỳ vọng 16141 sau khi snapshot xong
```

Test CDC chảy thật (update 1 dòng vô hại trên HIS — hỏi DBA trước nếu ngại):

```sql
UPDATE public.tb_patient SET version = now() WHERE patientid = <một id có thật>;
```

rồi `make hdos-cdc-count` / query lại qua Trino xem `version` đã đổi chưa.

---

## CANH SLOT — việc quan trọng nhất sau khi chạy

`max_slot_wal_keep_size = -1` nghĩa là WAL giữ **vô hạn**. Slot kẹt = disk HIS đầy
= **sập DB bệnh viện**. Kiểm tra định kỳ:

```sql
SELECT slot_name, active,
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS wal_lag
FROM pg_replication_slots;
```

`wal_lag` tăng đều mà không tụt → slot đang kẹt, xử lý NGAY.

### TẮT CDC ĐÚNG CÁCH

**Không bao giờ** chỉ `docker compose down` rồi bỏ đó — slot vẫn sống bên HIS và
WAL vẫn phình. Phải xoá slot:

```bash
make hdos-cdc-status                              # xem còn chạy không
curl -X DELETE http://localhost:8083/connectors/hdos-patient-connector
```

```sql
-- trên HIS
SELECT pg_drop_replication_slot('hdos_patient_slot');
```

---

## HAI CÁI BẪY đã đốt chúng ta (2026-07-13) — đọc trước khi reset

### 1. REPLICA IDENTITY phải là FULL

Để DEFAULT thì snapshot chạy ngon nhưng **UPDATE đầu tiên giết job Flink**:

```
IllegalStateException: The "before" field of UPDATE message is null
```

Flink `debezium-avro-confluent` cần before-image. Đã fix bằng
`ALTER TABLE public.tb_patient REPLICA IDENTITY FULL` (xem `cdc/hdos-cdc-setup.sql`).

### 2. Xoá connector KHÔNG xoá offset của Kafka Connect

Connect 7.4 (Kafka 3.4) chưa có API `DELETE /connectors/{name}/offsets` (chỉ có từ
Kafka 3.5+). Offset lưu trong topic nội bộ `debezium_connect_offsets`, **keyed theo
TÊN connector**, và sống sót qua `DELETE /connectors/{name}`.

Hệ quả: deploy lại **cùng tên** → Debezium đọc offset cũ → tưởng "snapshot xong rồi"
→ **bỏ qua snapshot** → không có message nào → **topic không được tạo** → Flink chết
vì `UnknownTopicOrPartition`.

### Reset đúng cách (snapshot lại từ đầu)

Muốn snapshot lại thì phải **đổi tên connector** (biến `CDC_CONN` trong Makefile):

```bash
make hdos-cdc-down                      # xoá connector
# trên HIS: SELECT pg_drop_replication_slot('hdos_patient_slot');
docker exec broker kafka-topics --bootstrap-server localhost:9092 \
  --delete --topic hdos.public.tb_patient
# trên Trino: DROP TABLE iceberg.hdos_bronze.patient_cdc;

# sửa CDC_CONN trong Makefile sang tên MỚI (vd hdos-patient-src2), rồi:
make hdos-cdc-deploy && make hdos-cdc-wait && make hdos-cdc-flink
```

---

## Nhánh batch (không liên quan CDC)

Pipeline JDBC batch vẫn chạy độc lập. Đổi `.env` xong phải recreate spark thì nó
mới nạp env mới:

```bash
docker compose up -d --force-recreate spark-master spark-worker
docker exec spark-master printenv HIS_JDBC_URL     # xác nhận
make hdos-all                                      # bronze → silver → gold
```

Bronze là `DROP ... PURGE` + `CREATE TABLE AS SELECT` nên chạy lại vô hại, không
nhân đôi dữ liệu.
