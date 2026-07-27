# HDOS Serving — Ingest API + Lakehouse phục vụ dashboard

Backend phục vụ dashboard HDOS. Bên thứ ba POST dữ liệu qua **ingest API**, dữ liệu
vào **raw zone (NDJSON) trên MinIO** rồi lên ngay **Iceberg `hdos_silver` (Parquet)**;
**Trino** query, **FastAPI (`hdos-serving`)** trả về cho front-end.

> ⚠️ **Repo đã được thu gọn (27/07/2026).** Trước đây đây là data platform đầy đủ
> Medallion với **Spark** (batch JDBC từ HIS), **Debezium → Kafka → Flink** (CDC
> realtime), **dbt** (test) và **Airflow** (điều phối). Toàn bộ phần đó đã được gỡ
> để repo chỉ còn đúng luồng `hdos-serving`. Lịch sử git vẫn giữ nguyên — cần lấy
> lại thì xem commit trước lần thu gọn.

> 📍 Tích hợp ingest: [`docs/hdos/ingest-dimension-api.md`](docs/hdos/ingest-dimension-api.md)
> 📍 Từ điển dữ liệu: [`hdos-serving/docs/BANG-DU-LIEU-INGEST.md`](hdos-serving/docs/BANG-DU-LIEU-INGEST.md)

## Kiến trúc

```
  Bên thứ ba  ──POST /api/v1/ingest/<table>──►  hdos-serving (FastAPI)
                                                      │
                          ┌───────────────────────────┴──────────────────────┐
                          │ 1. boto3                      2. PyIceberg       │
                          ▼                                       ▼
              s3://hdos-warehouse/hdos-raw/          iceberg.hdos_silver.<table>
              (NDJSON, append-only, để audit)        (Parquet, upsert theo khoá)
                          │                                       │
                          └───────────────► MinIO ◄───────────────┘
                                              │
                          iceberg-rest (metadata → Postgres/catalogdb)
                                              │
                                            Trino ──► hdos-serving API ──► front-end
```

Tầng **gold** không dựng tại chỗ mà đọc từ **Polaris của partner**
(`192.168.100.66`) qua catalog Trino `polaris` — nguồn của module M02 và dashboard.

## Chạy

```bash
cp .env.example .env        # điền POLARIS_* (catalog gold của partner)

make up                     # MinIO + Postgres(catalog) + Iceberg REST + Trino
make hdos-up                # HDOS Serving API → http://localhost:8000/docs
make trino                  # Trino CLI để soi dữ liệu
make hdos-logs              # theo dõi log API
```

Kiểm chứng nhanh sau khi ingest:

```sql
SELECT * FROM iceberg.hdos_silver.fact_kham_chua_benh LIMIT 10;
```

## Cấu trúc thư mục

```
kafka-flink/
├── docker-compose.yaml            # 6 service: postgres, minio, minio-init,
│                                  #            iceberg-rest, trino, hdos-serving
├── Makefile                       # up / down / hdos-up / hdos-logs / trino / ps
├── docker/hdos-serving/           # Dockerfile của API (xem docker/README.md)
├── storage/postgres/init.sql      # tạo catalogdb (metadata Iceberg REST) ⚠️ đừng xoá
├── query/trino/etc/               # Trino config + 3 catalog:
│                                  #   iceberg (local) · polaris · polaris_silver
├── data/                          # file Excel seed cho tools/ingest_excel.py
├── hdos-serving/                  # FastAPI: ingest + các module nghiệp vụ
│   ├── app/modules/ingest/        # nhận payload → raw zone → hdos_silver
│   ├── app/modules/m01…m02…/      # endpoint nghiệp vụ đọc silver/gold
│   └── tools/                     # mock data, seed, simulator, ingest Excel
└── docs/hdos/                     # spec dim/fact, mô hình chiều, API cho FE
```

## Bốn thành phần bắt buộc phải có

| Thành phần | Vai trò |
|---|---|
| **MinIO** | chứa raw zone `hdos-raw` + bảng `hdos_silver` |
| **iceberg-rest** | catalog để PyIceberg tạo/ghi bảng silver |
| **Postgres** | ⚠️ **metadata store của iceberg-rest** (`catalogdb`) — xoá là mất hết bảng |
| **Trino** | mọi endpoint nghiệp vụ query qua đây |

## Tài liệu

| Tài liệu | Mô tả |
|---|---|
| [docs/hdos/QUY-TRINH-END-TO-END.md](docs/hdos/QUY-TRINH-END-TO-END.md) | ⭐ **Xương sống** — cả vòng dữ liệu: ingest → raw/silver → Trino → API → front-end (mẫu M01), kèm công thức viết tiếp |
| [docs/hdos/ingest-dimension-api.md](docs/hdos/ingest-dimension-api.md) | ⭐ **Bắt đầu ở đây** — cách bên thứ ba bắn dữ liệu sang |
| [hdos-serving/docs/BANG-DU-LIEU-INGEST.md](hdos-serving/docs/BANG-DU-LIEU-INGEST.md) | Từ điển dữ liệu các bảng ingest + lệnh `curl` mẫu |
| [docs/hdos/api-frontend.md](docs/hdos/api-frontend.md) | ⭐ API cho FE: endpoint, filter, field nào THẬT / field nào mock |
| [docs/hdos/gold-catalog.md](docs/hdos/gold-catalog.md) | 35 bảng gold trên Polaris: dim/fact/mart, số dòng, khoá, bẫy |
| [docs/hdos/dimensional-model.md](docs/hdos/dimensional-model.md) | Star schema: dim/fact, hạt, quan hệ |
| [docs/hdos/dim-fact-spec.md](docs/hdos/dim-fact-spec.md) | Spec từng bảng + bẫy dữ liệu thật trong HIS |
| [docker/README.md](docker/README.md) | Bản đồ image: Dockerfile / build context / config |

Tài liệu về CDC, pipeline Spark và Polaris migration vẫn còn trong `docs/` để tra
cứu lịch sử, nhưng **không còn code tương ứng trong repo**.

## Việc còn nợ

- [ ] `dim_time` — `fact_pacs_storage.time_key` FK sang bảng này nhưng chưa có spec
- [ ] Thay thế `make maintenance` (dọn snapshot + small-file Iceberg) — target cũ
      chạy bằng Spark, đã gỡ cùng Spark. Mỗi POST ingest tạo một snapshot mới nên
      lâu dài bảng silver sẽ phình file nhỏ, cần phương án thay thế.
- [ ] Chốt 4 điểm chưa khớp trong spec CLS của partner (xem chú thích trong
      `hdos-serving/app/modules/ingest/schemas.py`)
