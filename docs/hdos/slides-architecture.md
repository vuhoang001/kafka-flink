---
marp: true
theme: default
paginate: true
size: 16:9
---

# HDOS Lakehouse

## Hai luồng ingest từ hệ thống bệnh viện

**Batch** (Spark JDBC) — ảnh chụp toàn bộ, mỗi ngày
**CDC** (Debezium → Kafka → Flink) — thay đổi liên tục, độ trễ ~15 giây

Cùng một nguồn. Cùng một đích. Hai đặc tính rất khác nhau.

---

## Bức tranh tổng thể

```
                     HIS Postgres (ehchis_0604 @ 192.168.100.67)
                     hệ thống vận hành của bệnh viện — KHÔNG được đụng vào
                                    │
              ┌─────────────────────┴─────────────────────┐
              │                                           │
      LUỒNG 1 — BATCH                            LUỒNG 2 — CDC
      Spark đọc JDBC SELECT                      Debezium đọc WAL
      @daily, full-reload                        streaming, ~15 giây
              │                                           │
              │                                    Kafka (KRaft)
              │                                           │
              │                                     Flink (PyFlink)
              │                                           │
              └─────────────────────┬─────────────────────┘
                                    │
                        Apache Iceberg trên MinIO
                       bronze → silver → gold (35 bảng)
                                    │
                          Trino ── FastAPI ── Frontend
```

---

## Vì sao cần cả hai?

Một luồng không giải quyết được cả hai bài toán.

| | Batch | CDC |
|---|---|---|
| **Trả lời câu hỏi** | "Tháng trước doanh thu bao nhiêu?" | "Ngay lúc này có bao nhiêu bệnh nhân?" |
| **Độ trễ** | tới 24 giờ | ~15 giây |
| **Phạm vi** | 20 bảng, toàn bộ lịch sử | 2 bảng, chỉ phần thay đổi |
| **Tải lên HIS** | nặng nhưng có kiểm soát (đêm) | gần như bằng 0 (đọc WAL) |
| **Độ phức tạp vận hành** | thấp — hỏng thì chạy lại | cao — slot, offset, checkpoint |

Batch dựng **chiều sâu lịch sử**. CDC dựng **độ tươi**.
Đưa hết mọi thứ vào CDC là trả giá vận hành cho dữ liệu không ai cần realtime.

---

# Luồng 1 — BATCH

## Spark JDBC → Medallion

---

## Batch: cơ chế

```
HIS Postgres          Spark 3.5.1                    Iceberg / MinIO
─────────────         ────────────────────           ─────────────────
tb_patient      ──┐
tb_servicedata  ──┤   SELECT <cột allowlist>    →    hdos_bronze  (20 bảng)
tb_serviceinvoice─┤   FROM <bảng>                          ↓
... 20 bảng     ──┘   (JDBC, driver 42.7.3)         hdos_silver  (20 bảng)
                                                           ↓
                      bảng lớn: chia 8 partition     hdos_gold    (35 bảng)
                      theo PK, fetchsize 10.000
```

Điều phối: **Airflow** — DAG `hdos_medallion`, `@daily`
`bronze >> silver >> gold >> dbt_test`

Airflow không tự xử lý gì, chỉ `docker exec spark-master spark-submit`.

---

## Batch: ba layer

**Bronze** — 20 bảng, bản sao thô
Thêm đúng 2 cột: `_ingested_at`, `_source_table`. Không biến đổi gì khác.

**Silver** — 20 bảng, đã làm sạch
Tiền: `double` → `decimal(18,2)`. Đổi tên cột về chuẩn. Ngày rác `0001-01-01` → `NULL`.

**Gold** — 35 bảng, star schema
9 dimension · 12 fact · 14 mart · ~6,3 triệu dòng

`fact_service_order` 2.712.729 dòng · `fact_lab_result` 1.421.856 · `fact_service_invoice` 427.416

---

## Batch: hai quyết định kỹ thuật đáng nói

**1. Full-reload, không incremental**
Mỗi lần chạy: `DROP TABLE ... PURGE` rồi `CREATE TABLE AS SELECT`.
Đánh đổi có chủ đích — đơn giản tuyệt đối, không có state để hỏng, chạy lại luôn ra đúng.
Ở quy mô 2,7 triệu dòng điều này còn rẻ. Nó sẽ không rẻ mãi.

**2. Không bao giờ `SELECT *`**
PII bị chặn **tại nguồn**, ở tầng projection cột. `tb_nhanvien` không lấy password, CMND, số tài khoản.
Dữ liệu nhạy cảm không rời khỏi HIS thì không cần bảo vệ nó ở lakehouse.

---

# Luồng 2 — CDC

## Debezium → Kafka → Flink → Iceberg

---

## CDC: chuỗi 8 bước

```
1. HIS         UPDATE tb_patient SET ...
2. WAL         ghi cả before-image lẫn after-image
                  (nhờ REPLICA IDENTITY FULL)
3. Slot        replication slot pgoutput giữ WAL cho tới khi consumer đọc xong
   Publication hdos_pub — chỉ lộ đúng 1 bảng
4. Debezium    lọc còn 20/129 cột, mã hoá Avro, đăng ký schema
5. Kafka       topic hdos.public.tb_patient, key = patientid
6. Flink       op=c → +I    op=u → -U/+U    op=d → -D   (changelog)
7. Iceberg     upsert theo PK, format-version 2
8. Trino       đọc ra ngay
```

**Độ trễ end-to-end đo thật: ~15 giây.**

---

## CDC: 2 connector đang chạy

| | `hdos-patient-src` | `hdos-invoice-src` |
|---|---|---|
| Bảng nguồn | `tb_patient` | `tb_serviceinvoice` |
| Slot | `hdos_patient_slot` | `hdos_invoice_slot` |
| Publication | `hdos_pub` | `hdos_invoice_pub` |
| Topic | `hdos.public.tb_patient` | `hdos.public.tb_serviceinvoice` |
| Cột stream | **20 / 129** | **25** |
| Bảng đích | `hdos_bronze.patient_cdc` | `hdos_bronze.serviceinvoice_cdc` |

Publication tách riêng **có chủ đích** — để thêm connector thứ 2 không phải đụng vào slot của connector thứ 1 đang chạy.

---

## CDC: Flink job

PyFlink **Table API / SQL** — không phải DataStream, không phải Java.

```sql
CREATE TABLE patient_source (...) WITH (
  'connector'    = 'kafka',
  'value.format' = 'debezium-avro-confluent',
  'scan.startup.mode' = 'earliest-offset'
);

CREATE TABLE iceberg.hdos_bronze.patient_cdc (
  ..., PRIMARY KEY (patientid) NOT ENFORCED
) WITH (
  'format-version'       = '2',
  'write.upsert.enabled' = 'true'
);
```

Checkpoint **60 giây**, `EXACTLY_ONCE`, restart 3×10s.

**Iceberg chỉ commit khi checkpoint xong** → đếm ngay sau khi submit sẽ ra 0 dòng. Đó không phải bug.

---

## CDC: ba cái bẫy đã trả giá

**1. `REPLICA IDENTITY FULL` là bắt buộc**
Để `DEFAULT` thì snapshot chạy ngon lành — rồi **UPDATE đầu tiên giết job Flink**:
`IllegalStateException: The "before" field of UPDATE message is null`.
→ Snapshot chạy được **không** chứng minh CDC chạy được.

**2. Replication slot có thể giết DB bệnh viện**
Mặc định `max_slot_wal_keep_size = -1` = giữ WAL **vô hạn**. Consumer chết → WAL phình → đầy disk → sập HIS.
→ Đã đặt van an toàn **10GB**. Tắt CDC phải **drop slot**, không chỉ `docker compose down`.

**3. Kafka Connect 7.4 không reset được offset**
Offset gắn theo **tên connector**. Xoá connector không xoá offset → deploy lại cùng tên = Debezium tưởng đã snapshot xong → không tạo topic → Flink chết.
→ Cách duy nhất: **đổi tên connector**.

---

## Hai luồng gặp nhau ở đâu

Cả hai cùng đổ vào **`hdos_bronze`**, cùng nằm trên Iceberg / MinIO, cùng đọc qua Trino.

```
hdos_bronze
├── patient            ← Batch,  ảnh chụp @daily,     đầy đủ cột
├── patient_cdc        ← CDC,    ~15 giây,            20/129 cột   ★ realtime
├── serviceinvoice     ← Batch
├── serviceinvoice_cdc ← CDC                                       ★ realtime
└── ... 18 bảng batch khác
```

Bảng batch và bảng CDC **sống song song**, không ghi đè nhau.

Dashboard tận dụng đúng đặc tính từng bên: card "Tổng bệnh nhân" đọc `patient_cdc` để có số realtime; báo cáo doanh thu đọc gold để có chiều sâu lịch sử.

---

## Hạ tầng

| Thành phần | Vai trò |
|---|---|
| **Kafka 7.4** (KRaft) | message bus cho CDC — không dùng ZooKeeper |
| **Schema Registry** | hợp đồng Avro giữa Debezium và Flink |
| **Flink 1.17** | streaming upsert, checkpoint 60s |
| **Spark 3.5.1** | batch medallion |
| **Iceberg 1.5.2** | table format — ACID, time travel, schema evolution |
| **MinIO** | object store, replicate 1 chiều sang máy đối tác |
| **Trino 435** | query engine — 2 catalog song song |
| **Airflow 2.9.3** | điều phối batch + bảo trì Iceberg (02:00 hằng ngày) |
| **FastAPI** | serving layer, 21 module nghiệp vụ |

---

## Một chi tiết dễ bị bỏ qua: Trino chạy 2 catalog

| Catalog | Control plane | Chứa gì |
|---|---|---|
| `iceberg` | REST catalog local (`:8181`) | bronze (**gồm cả CDC**), silver, gold — bản local |
| `polaris` | **Apache Polaris của đối tác** (`192.168.100.66`) | `hdos_dw` — 35 bảng gold |

API đọc gold từ **Polaris của đối tác**. Nhưng đối tác **chỉ có gold, không có bronze** → dữ liệu realtime từ CDC vẫn phải đọc từ catalog local.

Hệ quả phải nói thẳng: **gold local và gold đối tác là hai bản độc lập, có thể lệch nhau.** API đọc bản đối tác, dbt test chạy trên bản local.

---

## Trạng thái thật

**Đang chạy đúng**
20 bảng bronze · 20 silver · 35 gold · ~6,3 triệu dòng · dữ liệu 9 tháng (2025-09 → 2026-06)
CDC: `patient_cdc` 16.147 dòng, độ trễ ~15 giây

**Bug đã tìm ra nguyên nhân, chưa sửa**
`mart_drug_consumption` và `mart_inventory_status` **rỗng 0 dòng**.
JOIN `fact.medicineid` (6.929–56.151) với `dim_medicine.medicineid` (165–3.852) — **hai miền khoá rời nhau hoàn toàn**.
Kéo theo module M04 và M07 của API rơi về mock.

---

## Tóm lại

**Batch** cho chiều sâu — 20 bảng, toàn bộ lịch sử, đơn giản đến mức hỏng thì chạy lại là xong.

**CDC** cho độ tươi — 2 bảng, ~15 giây, đổi lấy độ phức tạp vận hành thật sự (slot, offset, checkpoint, before-image).

Chọn đúng luồng cho đúng bảng là toàn bộ vấn đề. Không phải mọi thứ đều xứng đáng với cái giá của realtime.
