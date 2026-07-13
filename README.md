# HDOS Lakehouse — Medallion Architecture (Batch + CDC)

Data platform cho dữ liệu bệnh viện (HIS): Medallion (Bronze → Silver → Gold) trên
**Iceberg + MinIO**, batch bằng **Spark**, CDC realtime bằng **Debezium → Kafka → Flink**,
query bằng **Trino**, test bằng **dbt**, điều phối bằng **Airflow**.

> 📍 Vận hành CDC: [`docs/hdos/cdc-runbook.md`](docs/hdos/cdc-runbook.md)
> 📍 Mô hình chiều: [`docs/hdos/dimensional-model.md`](docs/hdos/dimensional-model.md)

## Kiến trúc

```
  NGUỒN: HIS Postgres (ehchis_0604 @ 192.168.100.67, chỉ đọc)
         │
         ├─── BATCH (Spark, JDBC SELECT) ────┐   ├─── CDC (Debezium → Kafka → Flink) ───┐
         │                                    │   │                                       │
   ┌─────▼──────────────────────────┐        │   │  ┌─────────────────────────────────┐ │
   │  hdos_bronze.*  (20 bảng raw)  │        │   │  │  hdos_bronze.patient_cdc        │ │
   └─────┬──────────────────────────┘        │   │  │  (mirror tb_patient, upsert PK) │ │
         │                                    │   │  └─────────────────────────────────┘ │
   ┌─────▼──────────────────────────┐        │   └───────────────────────────────────────┘
   │  hdos_silver.*  (chuẩn hoá)    │        │
   └─────┬──────────────────────────┘        │      Tất cả nằm trên Iceberg (bucket
         │                                    │      hdos-warehouse trên MinIO)
   ┌─────▼──────────────────────────┐        │
   │  hdos_gold.*   (star schema)   │◄───────┘
   └─────┬──────────────────────────┘
         │
    Trino ── dbt test ── hdos-serving API
```

Hai nhánh chạy độc lập: batch full-reload theo ngày (Airflow), CDC stream liên tục.

## Chạy

```bash
cp .env.example .env        # điền HIS_JDBC_URL / HIS_USER / HIS_PASSWORD

make up                     # MinIO + Postgres(catalog) + Iceberg REST + Spark
make hdos-all               # bronze → silver → gold  (JDBC batch từ HIS)
make trino                  # Trino CLI để soi dữ liệu

make airflow-up             # Airflow (DAG hdos_pipeline, iceberg_maintenance)
make hdos-up                # HDOS Serving API → http://localhost:8000/docs
make maintenance            # dọn snapshot + small-file toàn catalog
```

### CDC (HIS tb_patient → Iceberg, realtime)

Cần chuẩn bị bên HIS trước: `wal_level = logical`, role `cdc_user`, publication,
và `REPLICA IDENTITY FULL` — xem [`cdc/hdos-cdc-setup.sql`](cdc/hdos-cdc-setup.sql).

```bash
make cdc-up                 # Kafka + Schema Registry + Kafka Connect
make flink-up               # Flink cluster
make hdos-cdc-deploy        # Debezium connector
make hdos-cdc-wait          # CHẶN tới khi topic có thật (submit sớm là Flink chết)
make hdos-cdc-flink         # Flink job → Iceberg
make hdos-cdc-count         # kiểm chứng (đợi qua 60s = 1 checkpoint)
```

⚠️ **Tắt CDC phải `make hdos-cdc-down` rồi drop replication slot bên HIS.** Chỉ
`docker compose down` thì slot vẫn sống, WAL phình trên DB nguồn.
Chi tiết + hai cái bẫy đã gặp: [`docs/hdos/cdc-runbook.md`](docs/hdos/cdc-runbook.md).

## Cấu trúc thư mục

```
kafka-flink/
├── docker-compose.yaml
├── Makefile                       # phím tắt toàn bộ pipeline
├── docker/                        # gom Dockerfile theo công nghệ (xem docker/README.md)
│   ├── cdc/ airflow/ flink/ spark/ hdos-serving/
├── cdc/                           # hdos-cdc-setup.sql + Debezium connector config
├── storage/postgres/init.sql      # tạo catalogdb (metadata Iceberg REST) ⚠️ đừng xoá
├── processing/
│   ├── spark/jobs/hdos/           # bronze/silver/gold + hdos_common (helper)
│   └── flink/                     # cdc_common.py + hdos_patient_cdc.py
├── orchestration/dags/            # hdos_pipeline.py, iceberg_maintenance.py
├── query/
│   ├── dbt/                       # test dữ liệu (models/hdos)
│   └── trino/etc/                 # Trino config + Iceberg catalog
├── hdos-serving/                  # FastAPI phục vụ Gold
└── docs/hdos/                     # runbook CDC, mô hình chiều, spec dim/fact
```

## Tài liệu

| Tài liệu | Mô tả |
|---|---|
| [docs/hdos/gold-catalog.md](docs/hdos/gold-catalog.md) | ⭐ **Bắt đầu ở đây** — 35 bảng gold trên Polaris: dim/fact/mart, số dòng, khoá, bẫy + cách test CDC |
| [docs/hdos/api-frontend.md](docs/hdos/api-frontend.md) | ⭐ API cho FE: endpoint, filter, field nào THẬT / field nào mock |
| [docs/hdos/cdc-how-it-works.md](docs/hdos/cdc-how-it-works.md) | ⭐ CDC hoạt động thế nào + hướng dẫn tự test (3 kịch bản) + bảng tra lỗi |
| [docs/hdos/cdc-runbook.md](docs/hdos/cdc-runbook.md) | Vận hành CDC từ lúc SSH vào server (bật/tắt/reset) |
| [docs/hdos/dimensional-model.md](docs/hdos/dimensional-model.md) | Star schema: dim/fact, hạt, quan hệ |
| [docs/hdos/dim-fact-spec.md](docs/hdos/dim-fact-spec.md) | Spec từng bảng + bẫy dữ liệu thật trong HIS |
| [docs/hdos/pipeline.md](docs/hdos/pipeline.md) | Luồng batch bronze → silver → gold |
| [docs/minio-replication.md](docs/minio-replication.md) | Replicate MinIO sang node backup |
| [docker/README.md](docker/README.md) | Bản đồ image: tech → Dockerfile / build context / config |

## Tiến độ

- [x] Bronze / Silver / Gold (star schema) — batch JDBC từ HIS
- [x] dbt tests (63 test) + Iceberg maintenance
- [x] Airflow orchestration
- [x] CDC end-to-end: tb_patient → Debezium → Kafka → Flink → Iceberg (upsert theo PK)
- [ ] Mở rộng CDC sang các bảng lớn khác (servicedata, serviceinvoice)
- [ ] BI dashboard
