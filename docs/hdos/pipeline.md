# HDOS Pipeline — Runbook (HIS → Medallion, batch JDBC)

> Full luồng **Bronze → Silver → Gold** cho HDOS, tái dùng stack Olist (Spark/
> Iceberg/MinIO/Trino/Airflow). Ingest hiện tại = **JDBC SELECT** (batch) từ HIS
> Postgres; **CDC thay sau** (chỉ đổi Bronze). Mô hình dim/fact: `dim-fact-spec.md`;
> marts + 21 module: `dimensional-model.md`.

## 1. Kiến trúc

```
HIS Postgres (14.224.138.121:16386, external)
   │  Spark JDBC SELECT (partitioned theo pk cho bảng lớn)
   ▼
iceberg.hdos_bronze.*   ← raw landing, +_ingested_at +_source_table   (hdos_bronze.py)
   │  cast tiền→decimal, đổi tên, giữ khóa
   ▼
iceberg.hdos_silver.*   ← sạch, đúng kiểu                              (hdos_silver.py)
   │  star schema (dim/fact) + mart
   ▼
iceberg.hdos_gold.*     ← dim_/fact_/mart_                             (hdos_gold.py)
   │
   ▼  Trino query  /  Airflow orchestrate (DAG hdos_medallion)
```

**Bucket RIÊNG cho HDOS.** HDOS dùng namespace `hdos_bronze/hdos_silver/hdos_gold`, và
**mỗi bảng được tạo với `LOCATION s3://${MINIO_BUCKET_HDOS}/<layer>/<table>`** →
data HDOS nằm ở bucket riêng (mặc định `hdos-warehouse`), TÁCH khỏi Olist (`${MINIO_BUCKET}`).

> **Vì sao per-table LOCATION, không phải namespace LOCATION?** Catalog này
> (tabulario/iceberg-rest + JdbcCatalog) **lưu** location của namespace nhưng **bỏ qua**
> nó khi đặt bảng — luôn dùng `CATALOG_WAREHOUSE` gốc (`s3://warehouse`) + tên namespace.
> Đã kiểm chứng: namespace `hdos_bronze` có `location=s3://hdos-warehouse/...` nhưng bảng
> vẫn rơi vào `s3://warehouse/hdos_bronze/...`. Nên phải ép LOCATION cho TỪNG bảng
> (`hdos_common.create_table` + `table_location`). `create_table` cũng `DROP ... PURGE`
> trước khi tạo → dọn sạch data cũ nếu từng nằm nhầm bucket. Đổi tên bucket: sửa
> `MINIO_BUCKET_HDOS` trong `.env` (minio-init tự tạo bucket).

**Vì sao Spark JDBC, không phải psycopg2 (`get_data.py`)?** `get_data.py` chỉ `print` —
Bronze phải **ghi Iceberg**, mà thứ ghi Iceberg trong stack này là Spark. JDBC là cách
Spark đọc SQL thẳng vào DataFrame rồi ghi luôn — 1 mạch, đọc **song song** (bảng 2.7M
dòng chia partition theo pk). psycopg2 = 1 tiến trình/1 core, kéo hết về RAM rồi vẫn phải
giao cho Spark. `get_data.py` giữ lại cho **thăm dò nhanh**, không phải để nạp kho.

## 2. Phạm vi bản này (lát cắt Tài chính + lõi)

Full mô hình = 15 dim + 13 fact (spec). Bản pipeline này build **chạy được end-to-end**
cho lát cắt giá trị nhất, **config-driven** để mở rộng:

| Tầng (namespace) | Đã có |
|---|---|
| `hdos_bronze` | 8 bảng: dm_serviceobject, dm_billaccount_group, department, dm_service, nhanvien (PII-stripped), patientrecord, **servicedata (2.7M)**, serviceinvoice |
| `hdos_silver` | 8 bảng tương ứng — cast tiền→decimal, đổi tên |
| `hdos_gold` | 6 dim (service, service_object, department, staff, patient, date) · 3 fact (**service_order**, service_invoice, patient_visit) · 3 mart (revenue_daily, by_department, by_service_object) |

## 3. File

```
processing/spark/jobs/hdos/
  hdos_common.py   # JDBC reader (partitioned) + BRONZE_TABLES config + silver helpers
  hdos_bronze.py   # HIS → hdos_bronze.*
  hdos_silver.py   # hdos_bronze → hdos_silver.* (SILVER = dict SQL)
  hdos_gold.py     # hdos_silver → hdos_gold.* (DIMS/FACTS/MARTS = dict SQL)
orchestration/dags/hdos_pipeline.py   # DAG hdos_medallion (@daily)
docker/spark/Dockerfile               # +postgresql-42.7.3.jar (JDBC driver)
```

## 4. Chuẩn bị (làm 1 lần)

1. **Điền creds HIS vào `.env`** (KHÔNG commit — `.env` đã gitignore):
   ```
   HIS_JDBC_URL=jdbc:postgresql://14.224.138.121:16386/cloud_testsnbn_0604
   HIS_USER=foxai_01
   HIS_PASSWORD=<mật khẩu thật>
   ```
2. **Rebuild image Spark** để có JDBC driver (Dockerfile đã thêm postgresql jar):
   ```
   docker compose build spark-master spark-worker
   make up        # bật lại minio/iceberg/spark
   ```
3. **Kiểm mạng**: container Spark trên server phải ra được `14.224.138.121:16386`.
   Test: `docker exec spark-master bash -lc "getent hosts 14.224.138.121 || true"` và
   thử 1 câu nhỏ (chạy `make hdos-bronze`, nếu treo ở connect → firewall/outbound).

## 5. Chạy

```bash
make hdos-bronze   # HIS → hdos_bronze.*
make hdos-silver   # hdos_bronze → hdos_silver.*
make hdos-gold     # silver → gold star schema + mart
make hdos-all      # cả 3 theo thứ tự

make trino         # query kiểm chứng
```

Hoặc để Airflow chạy: bật DAG `hdos_medallion` trong UI (đã `@daily`).

### Query kiểm chứng (Trino)
```sql
SELECT * FROM iceberg.hdos_gold.mart_revenue_daily ORDER BY date_key DESC LIMIT 10;
SELECT * FROM iceberg.hdos_gold.mart_revenue_by_service_object ORDER BY doanh_thu DESC;
SELECT count(*) FROM iceberg.hdos_gold.fact_service_order;   -- ~2.7M
```

## 6. Mở rộng thêm domain (lab / mổ / dược / giường...)

Đúng 3 bước, không đụng code khung:

1. **Bronze**: thêm 1 entry vào `BRONZE_TABLES` trong `hdos_common.py` (src, short,
   columns, pk, big). Ví dụ lab:
   `{"src":"tb_instrumentresultdata","short":"lab_result","pk":"instrumentresultdataid","big":True,"columns":[...]}`
2. **Silver**: thêm 1 SQL vào `SILVER` dict (`hdos_silver.py`) — cast/đổi tên.
3. **Gold**: thêm dim/fact/mart vào `DIMS`/`FACTS`/`MARTS` (`hdos_gold.py`).

Cột thật của từng bảng: xem `dim-fact-spec.md`. Bảng > 500k dòng nhớ đặt `big=True` + `pk`.

## 7. Lộ trình lên CDC (sau)

Batch JDBC hiện tại đọc lại **toàn bộ** mỗi lần — ổn cho demo, nhưng `tb_servicedata`
2.7M dòng/lần là nặng. Chuyển CDC như `sellers` của Olist:

1. Bên HIS: bật `wal_level=logical`, tạo publication cho bảng cần (script hóa như
   `cdc/olist-cdc-setup.sql`). **Cần quyền DBA trên HIS** — đây là chặn thực tế.
2. Debezium connector → Kafka topic `cdc.his.<table>`.
3. Flink upsert → `hdos_bronze.<table>` (thay đường JDBC).
4. Silver nâng lên **MERGE + watermark** (tái dùng ý tưởng `olist_comon`:
   `load_new`/`upsert`/`dedup_latest`) thay cho `CREATE OR REPLACE`.

Gold/mart **không đổi** — đó là lợi ích của việc tách tầng.

## 7b. Serving — hdos-serving đọc gold thật (qua Trino)

`hdos-serving` (FastAPI, 21 module) giờ đọc **gold marts thật** thay mock cho phần
Tài chính. Cơ chế: cùng network `confluent` → client Trino tại `trino:8080`, catalog
`iceberg`, schema `hdos_gold`.

- Helper: `app/shared/trino_client.py` — `query(sql)` trả `list[dict]` (Decimal→float,
  date→ISO); `query_or(sql, fallback)` nuốt lỗi → trả mock nếu Trino/bảng chưa sẵn
  (**demo không bao giờ chết**).
- Đã nối data thật:
  - `GET /api/v1/m06/revenue/breakdown` ← `mart_revenue_by_service_object` (BHYT/viện phí/dịch vụ)
  - `GET /api/v1/m06/revenue/daily`     ← `mart_revenue_daily` (mới)
  - `GET /api/v1/m06/profitability`     ← `mart_revenue_by_department`
  - `GET /api/v1/dashboard/revenue`     ← `mart_revenue_by_service_object` (breakdown)
- Còn lại vẫn mock (chưa có gold domain tương ứng) — nối thêm khi build fact/mart mới.

Deploy: cần **rebuild image** (thêm dep `trino`): `make hdos-up` (đã `--build`).
Muốn thấy số thật thì gold phải có trước → chạy `make hdos-all`. Chưa có gold → API tự
rơi về mock. Config qua env (mặc định đã đúng cho compose): `TRINO_HOST=trino`,
`HDOS_GOLD_SCHEMA=hdos_gold`.

## 8. Cạm bẫy (đã xử trong code, nhắc để nhớ)

1. **Tiền là float** → Silver cast `decimal(18,2)`. Đã làm cho mọi cột `dongia/tong*/gia*`.
2. **PII trong `tb_nhanvien`** (password/cmnd/bank/token) → Bronze CHỈ lấy cột an toàn
   (projection trong `BRONZE_TABLES`). Không bao giờ SELECT `*` bảng này.
3. **`patientrecordid` (lượt) ≠ `patientid` (người)** → `dim_patient` dedup theo
   `patientid` (giữ lượt mới nhất). Đếm người dùng `patientid`.
4. **Bẫy grain `tongchiphi`**: có ở cả `fact_patient_visit` (header) lẫn tổng
   `fact_service_order` (line). Mart doanh thu dùng **service_order**. Đừng cộng 2 cái.
5. **Tách khỏi Olist bằng namespace RIÊNG**: Olist ở `iceberg.bronze/silver/gold`
   (bucket `${MINIO_BUCKET}`); HDOS ở `iceberg.hdos_bronze/hdos_silver/hdos_gold`
   (bucket `${MINIO_BUCKET_HDOS}` qua namespace LOCATION). Không đè tên, không chung bucket.
6. **JDBC bảng lớn phải partition** theo pk numeric (`big=True`+`pk`), kẻo 1 luồng/OOM.
7. **Bronze projection ≠ Olist** (Olist bronze giữ mọi cột string). HIS 200 cột + PII →
   chọn cột ngay ở nguồn là cố ý. CDC sau cũng lọc cột qua publication.
