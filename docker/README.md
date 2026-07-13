# docker/ — Dockerfile gom theo công nghệ

Toàn bộ Dockerfile của project nằm đây, mỗi công nghệ một thư mục. Config (connector
JSON, trino properties, postgres init, DAG) **KHÔNG** để ở đây — chúng ở cạnh domain
của chúng (xem cột "Config"). `docker/` chỉ chứa **cách dựng image**.

## Image tự build (có Dockerfile)

| Thư mục | Base image | Thêm gì | Build context | Config (nơi khác) | Service compose |
|---|---|---|---|---|---|
| `docker/cdc` | `cp-kafka-connect:7.4.0` | Debezium PG connector 2.4.2 | `./docker/cdc` | `cdc/*.json` | kafka-connect |
| `docker/airflow` | `apache/airflow:2.9.3` | docker CLI (để `docker exec`) | `./docker/airflow` | `orchestration/dags/` | airflow |
| `docker/flink` | `flink:1.17-scala_2.12-java11` | PyFlink + Kafka/Iceberg/Avro/Hadoop jars | `./processing/flink` | `processing/flink/*.py` | flink-jobmanager, flink-taskmanager |
| `docker/spark` | `apache/spark:3.5.1` | Iceberg + AWS bundle jars | `./processing/spark` | `processing/spark/jobs/` | spark-master, spark-worker |
| `docker/hdos-serving` | `python:3.11-slim` | FastAPI + deps | `./hdos-serving` | `hdos-serving/app/` | hdos-serving |

## Image dùng sẵn (không Dockerfile)

Kafka `cp-kafka:7.4.0` · Postgres `postgres:15` · Schema Registry `cp-schema-registry:7.4.0`
· MinIO `minio/minio` + `minio/mc` · Iceberg REST `tabulario/iceberg-rest` · Trino `trinodb/trino:435`

## Vì sao build context khác nhau (điểm quan trọng)

Dockerfile dời vào `docker/` nhưng **context ở đâu tuỳ vào việc Dockerfile có `COPY` file local không**:

- **flink / spark / hdos-serving** — có `COPY` (requirements, jar, jobs) → context **phải giữ ở thư mục code**.
  Compose tách:
  ```yaml
  build:
    context: ./processing/spark          # nơi có file để COPY
    dockerfile: ../../docker/spark/Dockerfile   # Dockerfile ở docker/
  ```
- **cdc / airflow** — không `COPY` gì → context để luôn ở `docker/<tech>` cho gọn:
  ```yaml
  build: ./docker/cdc
  ```

## Build

```bash
docker compose build            # build hết
docker compose build spark-master   # build 1 service
make up / cdc-up / flink-up / airflow-up   # build (nếu chưa có) + chạy
```

Đổi jar/version của công nghệ nào → sửa đúng `docker/<tech>/Dockerfile`, không phải lục khắp repo.
