# Olist Pipeline — Roadmap & Context

> Tài liệu này giữ context để tiếp tục build pipeline medallion trên dataset
> **Olist Brazilian E-Commerce**, tái dùng hạ tầng có sẵn (Kafka/Flink/Spark/
> Iceberg/MinIO/Trino) của project. Cập nhật phần **Trạng thái** mỗi khi xong việc.

## 0. Cách làm việc (đọc trước)

- **Người dùng tự viết code và tự deploy.** Trợ lý chỉ **hướng dẫn + review**,
  KHÔNG viết hộ code nghiệp vụ. Được phép dọn hạ tầng (compose, thư mục, .gitignore).
- Quy trình mỗi phase: trợ lý giải thích *cần làm gì + tại sao + cái bẫy* →
  người dùng gõ code → gửi review / dán output → sửa → sang phase sau.
- Ngôn ngữ: tiếng Việt.

## 1. Mục tiêu

Dựng lại luồng Medallion **Bronze → Silver → Gold** trên dữ liệu e-commerce thật
(9 bảng, star-schema), rồi query bằng Trino. Học bằng cách làm batch trước,
nâng cấp streaming sau.

## 2. Kiến trúc: Olist → stack hiện có

| Nhóm dữ liệu | Bảng Olist | Chảy qua đâu |
|---|---|---|
| **Fact** | orders, order_items, order_payments, order_reviews | Batch (Spark CSV → Bronze) |
| **Dimension** | customers, products, sellers, geolocation, category_translation | Batch. Riêng `sellers` làm thêm đường **CDC** để học (Phase 4). |

> **Kafka trong project này CHỈ dùng cho CDC** (Postgres → Debezium → Kafka → Flink).
> Không dùng producer/streaming replay. Batch đi thẳng Spark, không qua Kafka.

Trục join chính: **`order_id`**. `orders.customer_id → customers`,
`order_items.product_id → products`, `order_items.seller_id → sellers`,
`products.product_category_name → category_translation` (dịch PT→EN).

Tái dùng gần như 100%: `spark_session.py`, catalog Iceberg, Trino, pattern
`bronze_profile.py` / MERGE + watermark / `maintenance.py`.

## 3. Các Phase

- [x] **Phase 0 — Explore**: xong. Đọc được 9 CSV, bẫy CSV đã qua (`order_reviews`=99.224 ✓). Bảng quyết định ở mục 9.
- [x] **Phase 1 — Bronze (batch)**: xong. `olist_bronze.py` load 9 CSV → `iceberg.bronze.olist_*` (raw string + `_ingested_at` + `_source_file`), ghi thật lên MinIO, query được qua Trino. Có `olist_comon.py` (helper chung) + `Makefile` (`make up/explore/bronze`).
- [x] **Phase 2 — Silver**: `olist_silver.py` — 8 bảng `iceberg.silver.olist_*`, cast kiểu, đổi tên `lenght`→`length`, giữ zip string, dedup PK cặp (order_items/payments) + review_id, join dịch category. Full-rebuild `createOrReplace`.
- [x] **Phase 3 — Gold (star schema) + Trino**: `olist_gold.py` — refactor sang **Kimball star schema**: 4 dim (`dim_customers/products/sellers/date`) + 4 fact (`fact_orders/order_items/payments/reviews`) + 5 mart mỏng bên trên. `make gold` / `make trino`.

### Các phase học tiếp theo (mở rộng)

- [x] **Phase 4 — CDC ingest (đường Kafka DUY NHẤT)**: XONG end-to-end. `sellers` →
  Postgres `olist.sellers` (schema riêng, role `cdc_user` least-privilege, `REPLICA IDENTITY FULL`,
  publication `olist_pub`) → Debezium → Kafka `cdc.olist.sellers` (Avro) → Flink upsert →
  `bronze.olist_sellers_cdc`. Demo live UPDATE đã chạy (city đổi tự động). Sellers **bỏ khỏi CSV batch**
  (`FILES` trong `olist_comon.py`), Silver `transform_sellers` đọc từ CDC bronze; bảng batch cũ
  `bronze.olist_sellers` đã `DROP TABLE`.
  - Files: `processing/flink/cdc_common.py` (chung, production: checkpoint EXACTLY_ONCE + restart) +
    `olist_sellers_cdc.py` (config-driven `CDC_TABLES`). Deploy: `cdc/olist-sellers-connector.json`.
  - `make cdc-up / flink-up / cdc-deploy / cdc-flink / cdc-count / cdc-status`.
  - Chạy Flink job: `flink run -pyfs cdc_common.py -py olist_sellers_cdc.py` (nhớ `-pyfs` file chung).
  - Yêu cầu database cho CDC: `docs/olist/cdc-source-setup.md`.
- [x] **Phase 5 — Incremental Silver (MERGE + watermark)**: XONG. Helper chung ở `olist_comon.py`
  (`get_watermark`/`load_new`/`upsert`/`dedup_latest`/`write_silver`); `olist_silver.py` mỗi transform
  = `load_new` (lọc watermark `>`) → cast → `dedup_latest` → `upsert` (MERGE). geolocation giữ full-rebuild
  (aggregation). sellers watermark = `updated_at` (CDC).
  - **Bài học:** dùng `>` không phải `>=` — batch `createOrReplace` đóng dấu `_ingested_at` đồng loạt,
    `>=` sẽ bắt lại cả bảng. Incremental thật sự có ích cho **CDC** (per-row timestamp), ít cho batch full-replace.
  - Đã chứng minh: đổi 1 seller trong Postgres → chỉ `sellers` `merge 1 dòng`, 6 bảng kia "không có data mới".
- [x] **Phase 6 — Orchestration (Airflow)**: XONG, chạy xanh end-to-end **trên server** (192.168.100.60).
  Airflow standalone trong compose (`docker/airflow/Dockerfile` = base + docker CLI, mount docker.sock),
  DAG `orchestration/dags/olist_pipeline.py` (`olist_medallion`): BashOperator gọi `docker exec spark-master
  spark-submit`, `bronze >> silver >> gold`, `@hourly`, `catchup=False`, retry 1 lần/2 phút.
  Đã chứng kiến dependency thật: bronze fail → silver/gold `upstream_failed`; sửa xong → cả 3 xanh
  (bronze 24s, silver 46s, gold 32s). `make airflow-up / airflow-pass`. UI port 8081.
- [x] **Phase 7 — Data quality (dbt tests)**: XONG (2026-07-07). Project `query/dbt` (dbt-trino, profile `data_quality`): 62 test — olist 8 bảng silver (not_null/unique/accepted_values theo mục 9; PK cặp cột `order_items`/`order_payments` bằng singular test), hdos 11 bảng silver + 7 gold (PK verify trên data thật), 2 test `relationships` fact→dim. Task `dbt_test` đã nối vào cả 2 DAG Airflow sau `gold` (dbt cài venv riêng `/opt/dbt-venv` trong image airflow, project mount `/opt/dbt`). Học: generic vs singular test, severity warn/error, `dbt show`/`--store-failures` để soi bản ghi lỗi. **Phát hiện nhờ test**: `servicedata/serviceinvoice.serviceid` KHÔNG trỏ tới `dm_service` (orphan 425K/427K ở fact) → `dim_service` chưa đúng nguồn, để severity=warn chờ tìm danh mục service thật trong HIS. **Đã verify trên server (2026-07-08)**: rebuild image airflow (`docker compose build airflow`), dbt chạy từ `/opt/dbt-venv` — 62 test (bỏ singular `nhanviencode_min_length`: 10 mã ngắn là tài khoản dummy đã biết, không đáng chặn pipeline), PASS=61 WARN=1 (serviceid orphan) ERROR=0, task `dbt_test` xanh.
- [x] **Phase 8 — Iceberg maintenance + time-travel**: code XONG (2026-07-08). Job `processing/spark/jobs/iceberg_maintenance.py` — khác `maintenance.py` demo cũ: **tự khám phá mọi namespace/bảng từ catalog** (không hardcode), mỗi bảng chạy `rewrite_data_files` → `rewrite_manifests` → `expire_snapshots` (retention 7 ngày, giữ tối thiểu 5 snapshot — config qua env `MAINT_*`), exclude `silver_dbt_test__audit`. DAG `iceberg_maintenance` riêng `0 2 * * *` (né mốc :00 của DAG hourly), `make maintenance` chạy tay. Hiện trạng trước dọn: `bronze.olist_sellers_cdc` 268 snapshot (Flink commit ~10ph/lần), `bronze.olist_orders` 52, `gold.fact_orders` 48 (mỗi snapshot gold = nguyên 1 bản copy bảng).
  - **Time-travel đã demo qua Trino**: `SELECT ... FOR VERSION AS OF <snapshot_id>` đọc lại bảng 2 ngày trước OK; metadata table `"<bảng>$snapshots"` / `$history` / `$files` để soi.
  - **Bẫy học được**: bảng full-replace (`createOrReplace`) — mỗi REPLACE cắt dòng dõi snapshot (`$history.is_current_ancestor=false` với mọi bản cũ) → `FOR TIMESTAMP AS OF` KHÔNG xuyên qua mốc replace được, chỉ `FOR VERSION AS OF` đọc được snapshot mồ côi. Và sau `expire_snapshots` thì time-travel chỉ còn trong cửa sổ retention — trade-off có chủ đích.
  - *Còn nợ: pull trên server + chạy `make maintenance` lần đầu + xác nhận DAG xanh.*
- [ ] **Phase 9 — BI dashboard**: cắm Metabase/Superset vào Trino, dựng dashboard trên star schema (doanh thu theo bang, review vs giao trễ...). Học: tầng phục vụ, trực quan hoá.

## 4. Trạng thái hiện tại

**Phase 0–8 ĐÃ XONG về code** (batch medallion + CDC + incremental Silver + Airflow + dbt tests + Iceberg maintenance); Phase 8 còn nợ lần chạy đầu trên server. Tiếp theo: Phase 9 (BI).

**Dọn dẹp treo**: schema `bronze/silver/gold` còn sót các bảng `hdos_*` cũ (layout trước khi tách bucket — bản sống giờ ở `hdos_bronze/silver/gold`) → nên `DROP TABLE` các xác cũ này khi tiện.

**Môi trường:** pipeline giờ deploy trên **server** `192.168.100.60` (repo `~/kafka-flink`, pull từ GitLab).
Port từ máy dev: Airflow 8081 (admin, pass: `make airflow-pass`), Trino 8080, Flink UI 18081,
kafka-connect 8083, schema-registry 8085, Postgres 5555, MinIO console (xem compose).

Đã xong:
- Phase 0–3: explore → bronze → silver → gold (star schema). Xem mục 3.
- Phase 4: CDC `sellers` (Postgres→Debezium→Kafka→Flink→bronze mirror), demo live OK.
  Setup DB nguồn đã **script hóa**: `cdc/olist-cdc-setup.sql` (idempotent) + seed bằng
  `\copy olist.sellers(...) FROM 'data/olist/olist_sellers_dataset.csv' CSV HEADER`.
- Files Spark: `processing/spark/jobs/olist/` (`olist_comon.py`, `olist_explore/bronze/silver/gold.py`).
- Files Flink: `processing/flink/cdc_common.py` + `olist_sellers_cdc.py`.
- `Makefile`: `make up/down/explore/bronze/silver/gold/trino` + `cdc-up/flink-up/cdc-deploy/cdc-flink/cdc-count/cdc-status`.
- Log Spark hạ `WARN` trong `spark_session.py`.
- **Sellers = nguồn CDC** (không còn CSV batch). Rebuild: cần Flink CDC job chạy trước khi `make silver`.

Bài học vận hành đã gặp:
- **`spark-submit` KHÔNG báo lỗi khi file trong `--py-files` không tồn tại** — nó lặng lẽ bỏ qua,
  job chết bằng `ModuleNotFoundError` khó hiểu. Gặp thật khi commit "a" (d91d220) xóa nhầm
  `spark_session.py` → DAG fail 5 run liền trên server. Đã restore (218a4f0).
- **Silver "xanh giả"**: `transform_sellers` thấy nguồn CDC rỗng → in "không có data mới" → bỏ qua
  → bảng `silver.olist_sellers` không được tạo → lỗi chỉ nổ ở **gold** (TABLE_OR_VIEW_NOT_FOUND).
  Task success ≠ đủ data. (Phase 7 dbt test `not_null`/row-count sẽ bắt đúng loại lỗi này.)
- **Setup tay không tái lập được**: Phase 4 setup Postgres bằng tay trên máy local → deploy server
  thiếu sạch (không schema, không connector, không Flink job). Từ giờ mọi setup phải thành file
  trong repo (đã làm: `cdc/olist-cdc-setup.sql`).
- Commit lớn nên tách: "a" (d91d220) gộp thêm `hdos-serving` + lỡ xóa 5 file Spark + commit cả
  `.venv/` (đã thêm `.gitignore`; còn nợ `git rm -r --cached hdos-serving/.venv`).
- **Đừng xóa file Iceberg trực tiếp trên MinIO** → catalog (Postgres `catalogdb`,
  bảng `iceberg_tables`) lệch với storage → `CREATE OR REPLACE` báo "Location does not exist".
  Sửa: `DELETE FROM iceberg_tables WHERE table_namespace='gold'` rồi chạy lại. Muốn xóa
  bảng đúng cách: `DROP TABLE` (lúc bảng còn lành) để catalog + file xóa đồng bộ.
- `MINIO_BUCKET` thực tế của môi trường này = `hoanggggf` (không phải `warehouse`).

**Tiếp theo: Phase 8 (Iceberg maintenance + time-travel).** Kafka trong project CHỈ dùng cho CDC.
Thứ tự học còn lại: **8 (maintenance) → 9 (BI).**

## 5. Lệnh hay dùng

```bash
make up        # bật minio + minio-init + iceberg-rest + spark master/worker
make explore   # chạy job explore
make bronze    # Bronze
make silver    # Silver
make gold      # Gold (star schema)
make trino     # mở Trino CLI tương tác (bảng đẹp có header; thoát: quit)
make down      # tắt hết
```

- Submit thủ công (nếu cần): `docker exec spark-master /opt/spark/bin/spark-submit
  --master spark://spark-master:7077 --py-files /opt/spark/jobs/spark_session.py,/opt/spark/jobs/olist/olist_comon.py <job>`
- Kiểm data mount: `docker exec spark-master ls /opt/spark/data/olist` (phải thấy 9 .csv)
- Query 1 câu không vào CLI: `docker exec trino trino --output-format ALIGNED --execute "<SQL>"`
  (mặc định `--execute` xuất CSV xấu → thêm `--output-format ALIGNED`).

## 6. Câu hỏi business cho Gold (Phase 3)

- Doanh thu theo ngày / theo bang (state)
- Thời gian giao thực tế vs ước tính → tỉ lệ giao trễ
- Điểm review tương quan với độ trễ giao hàng
- Top category (đã dịch EN) theo doanh thu

## 7. Bài học / cái bẫy đã gặp

- **CSV có comment nhiều dòng** (`order_reviews`): phải bật `multiLine=true` +
  `escape='"'` (Olist escape dấu nháy kiểu nhân đôi `""`, không phải `\`). Sai →
  lệch cột, sai số dòng.
- **Bronze giữ raw**: đọc CSV để mọi cột là `string` (không `inferSchema`), ép
  kiểu để dành Silver — nhất quán với triết lý schema-on-read của project.
- **`.collect()` luôn trả `list[Row]`** dù chỉ 1 dòng → nhớ `[0]`.
- **`F.count(F.when(cond, 1))`** = đếm số dòng thoả `cond` (count bỏ qua null).
- **Đường dẫn local trong Spark** cần tiền tố `file://` kẻo bị hiểu là S3.

## 8. Quy ước file

- Job Olist: `processing/spark/jobs/olist/*.py` (mount tới `/opt/spark/jobs/olist/`).
- Data (không commit): `data/olist/*.csv` → trong container `/opt/spark/data/olist/`.
- Bảng Iceberg: `iceberg.<layer>.olist_<tên>` (vd `iceberg.bronze.olist_orders`).
- **Dockerfile: gom hết ở `docker/<tech>/Dockerfile`** (cdc/api/airflow/flink/spark).
  Context giữ ở thư mục code với service có `COPY` (api/flink/spark). Xem `docker/README.md`.

## 9. Bảng quyết định schema (rút từ Phase 0 — dùng cho Silver)

Bronze giữ mọi thứ string. Các biến đổi dưới đây là **việc của Silver**:

| Bảng | Dòng | PK | Cast / biến đổi ở Silver |
|---|---|---|---|
| orders | 99.441 | `order_id` | 5 cột `*_timestamp`/`*_date`/`*_at` → `to_timestamp("yyyy-MM-dd HH:mm:ss")`. Null `delivered_*` = chưa giao, giữ null. |
| order_items | 112.650 | **(order_id, order_item_id)** | `order_item_id`→int; `price`,`freight_value`→double; `shipping_limit_date`→timestamp. Dedup theo CẶP khoá. |
| order_payments | 103.886 | **(order_id, payment_sequential)** | `payment_sequential`,`payment_installments`→int; `payment_value`→double; `payment_type` lower/trim. |
| order_reviews | 99.224 | `review_id` | `review_score`→int; 2 cột date→timestamp. Comment null 58–88% = bình thường. |
| customers | 99.441 | `customer_id` | `customer_unique_id` = người thật (đếm khách dùng cái này). `zip_code_prefix` GIỮ string. |
| products | 32.951 | `product_id` | **Đổi tên** `product_name_lenght`→`..._length`, `product_description_lenght`→`..._length`. Các cột số→int. category null→giữ/`unknown`. |
| sellers | 3.095 | `seller_id` | `zip_code_prefix` GIỮ string. |
| geolocation | 1.000.163 | (zip không unique) | `lat`,`lng`→double. Muốn dùng phải gom avg lat/lng theo zip. |
| category_translation | 71 | `product_category_name` | map PT→EN; join vào `products` để dịch category. |

**5 cái bẫy ẩn:**
1. `order_items`/`order_payments`: PK là **cặp cột**, `order_id` một mình KHÔNG unique.
2. `zip_code_prefix` có **số 0 đầu** (`01037`) → cast int là mất → GIỮ string.
3. `products` sai chính tả cột `lenght` → đổi thành `length` ở Silver.
4. `customer_id` (theo đơn) ≠ `customer_unique_id` (con người).
5. `geolocation` zip trùng nhiều → phải aggregate trước khi join.
</content>
</invoke>
