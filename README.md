# Olist Lakehouse — Medallion Architecture (Batch + CDC)

Data platform trên dataset **Olist Brazilian E-Commerce**: Medallion (Bronze → Silver → Gold)
trên **Spark + Iceberg + Trino**, CDC realtime qua **Debezium + Kafka + Flink**, orchestrate
bằng **Airflow**. Lakehouse lưu trên **MinIO** (S3), catalog qua **Iceberg REST**.

> 📍 Lộ trình + trạng thái từng phase: [`docs/olist/roadmap.md`](docs/olist/roadmap.md)

## Kiến trúc

```
  ┌─ BATCH (8 bảng CSV) ──────────┐     ┌─ CDC (sellers) ───────────────────────┐
  │  data/olist/*.csv             │     │  Postgres olist.sellers               │
  │        │ Spark (make bronze)  │     │        │ WAL → Debezium                │
  │        ▼                      │     │        ▼ Kafka (Avro + Schema Registry)│
  │  bronze.olist_*  (raw string) │     │  cdc.olist.sellers                    │
  └────────┬──────────────────────┘     │        │ Flink (debezium-avro, upsert)│
           │                            │        ▼                              │
           │                            │  bronze.olist_sellers_cdc  (mirror)   │
           └──────────────┬─────────────┴────────┬──────────────────────────────┘
                          ▼                       ▼
              ┌───────────────────────────────────────────┐
              │  SILVER  (incremental: watermark + MERGE)  │   iceberg.silver.olist_*
              └───────────────────┬───────────────────────┘
                                  ▼
              ┌───────────────────────────────────────────┐
              │  GOLD  (Kimball star schema)               │   dim_* / fact_* / mart_*
              └───────────────────┬───────────────────────┘
                                  ▼  SQL
                        Trino  ──  MinIO (Iceberg/Parquet)

        Airflow orchestrate: DAG  bronze → silver → gold  (theo lịch)
```

## Stack công nghệ

| Thành phần | Version | Vai trò |
|---|---|---|
| Apache Spark | 3.5.1 | Batch transform Bronze→Silver→Gold |
| Apache Flink | 1.17.2 | CDC stream: Kafka → Bronze mirror (upsert) |
| Apache Kafka | 7.4.0 (Confluent) | Message broker (KRaft) — chỉ dùng cho CDC |
| Debezium | 2.4.2 | PostgreSQL CDC → Kafka (Avro) |
| Schema Registry | 7.4.0 | Enforce Avro schema cho topic CDC |
| Apache Iceberg | 1.5.2 | Table format (ACID, time-travel) |
| tabulario/iceberg-rest | latest | Iceberg REST catalog (metadata) |
| MinIO | latest | Object storage S3-compatible |
| Trino | 435 | SQL query engine |
| Apache Airflow | 2.9.3 | Orchestration (medallion DAG) |
| PostgreSQL | 15 | Source DB cho CDC |
| FastAPI | — | HTTP ingestion (demo `users` cũ) |

## Ports

| Service | Port | URL / login |
|---|---|---|
| Trino | 8080 | http://localhost:8080 |
| Airflow | 8081 | http://localhost:8081 (`make airflow-pass` lấy mật khẩu) |
| Kafka Connect | 8083 | http://localhost:8083/connectors |
| Schema Registry | 8085 | http://localhost:8085/subjects |
| Spark UI | 8090 | http://localhost:8090 |
| MinIO Console | 9001 | http://localhost:9001 (minio / minio123) |
| Iceberg REST | 8181 | http://localhost:8181/v1/config |
| Flink UI | 18081 | http://localhost:18081 |
| PostgreSQL | 5555 | localhost:5555 (postgres/postgres) |
| Kafka | 9092 | localhost:9092 |

## Cách chạy (Makefile)

```bash
# Batch medallion
make up            # MinIO + Iceberg REST + Spark
make bronze        # 8 CSV → bronze.olist_*
make silver        # → silver.olist_* (incremental MERGE)
make gold          # → gold star schema (dim/fact/mart)
make trino         # mở Trino CLI

# CDC (sellers): Postgres → Debezium → Kafka → Flink → Bronze mirror
make cdc-up        # Postgres + Kafka + Schema Registry + Debezium
make flink-up      # Flink + sink
make cdc-deploy    # deploy Debezium connector
make cdc-flink     # submit Flink CDC job
make cdc-count     # kiểm chứng bronze.olist_sellers_cdc

# Orchestration
make airflow-up    # Airflow standalone (DAG olist_medallion)
```

> Seed data: tải dataset Kaggle `olistbr/brazilian-ecommerce` vào `data/olist/` (xem roadmap).

## Cấu trúc thư mục

```
kafka-flink/
├── docker-compose.yaml
├── Makefile                       # phím tắt toàn bộ pipeline
├── docker/                        # gom Dockerfile theo công nghệ (xem docker/README.md)
│   ├── cdc/ api/ airflow/ flink/ spark/
├── data/olist/                    # 9 CSV Olist (không commit)
├── cdc/                           # Debezium connector configs (*.json)
├── storage/postgres/init.sql      # DB init (catalogdb + demo users)
├── processing/
│   ├── spark/jobs/olist/          # explore/bronze/silver/gold + olist_comon (helper)
│   └── flink/                     # cdc_common.py + olist_sellers_cdc.py (CDC job)
├── orchestration/
│   └── dags/olist_pipeline.py     # Airflow DAG: bronze → silver → gold
├── query/trino/etc/               # Trino config + Iceberg catalog
└── docs/
    ├── olist/roadmap.md           # ⭐ lộ trình + trạng thái từng phase
    └── olist/cdc-source-setup.md  # yêu cầu database cho CDC
```

## Tài liệu

| Tài liệu | Mô tả |
|---|---|
| [docs/olist/roadmap.md](docs/olist/roadmap.md) | ⭐ Lộ trình 9 phase, trạng thái, quyết định thiết kế, bài học |
| [docs/olist/cdc-source-setup.md](docs/olist/cdc-source-setup.md) | Database cần chuẩn bị gì để CDC (WAL, role, publication, replica identity) |
| [docker/README.md](docker/README.md) | Bản đồ image: tech → Dockerfile / build context / config |

## Tiến độ

- [x] Bronze / Silver / Gold (star schema) — batch
- [x] CDC end-to-end (Debezium → Kafka → Flink → Bronze mirror)
- [x] Silver incremental (watermark + MERGE)
- [x] Airflow orchestration
- [ ] dbt tests · Iceberg maintenance · BI dashboard

> Repo còn giữ demo `users` cũ (`processing/spark/jobs/silver_transform.py`, `gold_transform.py`,
> `ingestion/api/`) làm mẫu tham khảo — pipeline chính là **Olist**.
