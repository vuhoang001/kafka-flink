# docker/ — Dockerfile gom theo công nghệ

Toàn bộ Dockerfile của project nằm đây, mỗi công nghệ một thư mục. Config (trino
properties, postgres init) **KHÔNG** để ở đây — chúng ở cạnh domain của chúng
(xem cột "Config"). `docker/` chỉ chứa **cách dựng image**.

## Image tự build (có Dockerfile)

| Thư mục | Base image | Thêm gì | Build context | Config (nơi khác) | Service compose |
|---|---|---|---|---|---|
| `docker/hdos-serving` | `python:3.12-slim` | FastAPI + deps | `./hdos-serving` | `hdos-serving/app/` | hdos-serving |

Build context để ở `./hdos-serving` chứ không phải `./docker/hdos-serving`, vì
Dockerfile có `COPY requirements.txt` và `COPY app` — context phải là nơi có file
để copy. Compose vì thế tách 2 đường dẫn:

```yaml
build:
  context: ./hdos-serving                        # nơi có file để COPY
  dockerfile: ../docker/hdos-serving/Dockerfile  # Dockerfile ở docker/
```

## Image dùng sẵn (không Dockerfile)

Postgres `postgres:15` · MinIO `minio/minio` + `minio/mc` · Iceberg REST
`tabulario/iceberg-rest` · Trino `trinodb/trino:435`

## Build

```bash
docker compose build hdos-serving   # build lại image API
make hdos-up                        # build (nếu chưa có) + chạy
```
